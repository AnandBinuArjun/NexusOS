# NexusOS AWS Staging / Production Reference Configuration (NOT APPLIED)
# DO NOT RUN `terraform apply` without explicit owner authorisation, cost review,
# WAF/ALB TLS certificate wiring, remote state backend locking, and security sign-off.

terraform {
  required_version = ">= 1.7.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.70"
    }
  }
}

variable "environment" {
  type        = string
  description = "Target environment (staging or prod)."
  validation {
    condition     = contains(["staging", "prod"], var.environment)
    error_message = "environment must be 'staging' or 'prod'."
  }
}

variable "aws_region" {
  type    = string
  default = "eu-west-2"
}

variable "vpc_cidr" {
  type    = string
  default = "10.40.0.0/16"
}

variable "db_master_username" {
  type    = string
  default = "nexusos_migrator"
}

provider "aws" {
  region = var.aws_region
  default_tags {
    tags = {
      Project     = "NexusOS"
      Environment = var.environment
      ManagedBy   = "terraform-reference"
    }
  }
}

# ── Encryption Key (rotation enabled) ────────────────────────────────────────
resource "aws_kms_key" "nexusos" {
  description             = "NexusOS ${var.environment} encryption key (RDS, Redis, S3, Secrets, Logs)"
  enable_key_rotation     = true
  deletion_window_in_days = 30
}

# ── Isolated VPC (No public database / Redis exposure) ───────────────────────
resource "aws_vpc" "main" {
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true
}

resource "aws_subnet" "public" {
  count                   = 2
  vpc_id                  = aws_vpc.main.id
  cidr_block              = cidrsubnet(var.vpc_cidr, 8, count.index)
  availability_zone       = "${var.aws_region}${count.index == 0 ? "a" : "b"}"
  map_public_ip_on_launch = false
}

resource "aws_subnet" "private" {
  count                   = 2
  vpc_id                  = aws_vpc.main.id
  cidr_block              = cidrsubnet(var.vpc_cidr, 8, count.index + 10)
  availability_zone       = "${var.aws_region}${count.index == 0 ? "a" : "b"}"
  map_public_ip_on_launch = false
}

# ── Security Groups (least privilege) ────────────────────────────────────────
resource "aws_security_group" "api" {
  name        = "nexusos-${var.environment}-api"
  description = "Private FastAPI runtime — ingress from ALB only"
  vpc_id      = aws_vpc.main.id

  egress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_security_group" "data" {
  name        = "nexusos-${var.environment}-data"
  description = "Private RDS PostgreSQL & ElastiCache Redis — ingress from API SG only"
  vpc_id      = aws_vpc.main.id

  ingress {
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [aws_security_group.api.id]
  }

  ingress {
    from_port       = 6379
    to_port         = 6379
    protocol        = "tcp"
    security_groups = [aws_security_group.api.id]
  }
}

# ── Encrypted Versioned Document Bucket (No public access) ───────────────────
resource "aws_s3_bucket" "documents" {
  bucket = "nexusos-${var.environment}-documents-placeholder"
}

resource "aws_s3_bucket_versioning" "documents" {
  bucket = aws_s3_bucket.documents.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "documents" {
  bucket = aws_s3_bucket.documents.id
  rule {
    apply_server_side_encryption_by_default {
      kms_master_key_id = aws_kms_key.nexusos.arn
      sse_algorithm     = "aws:kms"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "documents" {
  bucket                  = aws_s3_bucket.documents.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# ── Private PostgreSQL 16 (PITR backups, KMS encrypted, no public IP) ────────
resource "aws_db_subnet_group" "postgres" {
  name       = "nexusos-${var.environment}-pg"
  subnet_ids = aws_subnet.private[*].id
}

resource "aws_db_instance" "postgres" {
  identifier                      = "nexusos-${var.environment}-pg"
  engine                          = "postgres"
  engine_version                  = "16"
  instance_class                  = var.environment == "prod" ? "db.r6g.large" : "db.t4g.small"
  allocated_storage               = var.environment == "prod" ? 100 : 20
  storage_encrypted               = true
  kms_key_id                      = aws_kms_key.nexusos.arn
  publicly_accessible             = false
  multi_az                        = var.environment == "prod"
  db_subnet_group_name            = aws_db_subnet_group.postgres.name
  vpc_security_group_ids          = [aws_security_group.data.id]
  db_name                         = "nexusos"
  username                        = var.db_master_username
  manage_master_user_password     = true
  backup_retention_period         = var.environment == "prod" ? 30 : 7
  deletion_protection             = var.environment == "prod"
  skip_final_snapshot             = var.environment != "prod"
  enabled_cloudwatch_logs_exports = ["postgresql"]
}

# ── Private Redis (at-rest & in-transit encryption) ──────────────────────────
resource "aws_elasticache_subnet_group" "redis" {
  name       = "nexusos-${var.environment}-redis"
  subnet_ids = aws_subnet.private[*].id
}

resource "aws_elasticache_replication_group" "redis" {
  replication_group_id       = "nexusos-${var.environment}-redis"
  description                = "NexusOS distributed rate limiting & ephemeral state"
  node_type                  = var.environment == "prod" ? "cache.r7g.large" : "cache.t4g.micro"
  num_cache_clusters         = var.environment == "prod" ? 2 : 1
  engine_version             = "7.1"
  subnet_group_name          = aws_elasticache_subnet_group.redis.name
  security_group_ids         = [aws_security_group.data.id]
  at_rest_encryption_enabled = true
  transit_encryption_enabled = true
  kms_key_id                 = aws_kms_key.nexusos.arn
}

# ── Secrets Manager Container & Centralised Logs ─────────────────────────────
resource "aws_secretsmanager_secret" "runtime" {
  name       = "nexusos/${var.environment}/runtime"
  kms_key_id = aws_kms_key.nexusos.arn
}

resource "aws_cloudwatch_log_group" "api" {
  name              = "/nexusos/${var.environment}/api"
  retention_in_days = var.environment == "prod" ? 90 : 14
  kms_key_id        = aws_kms_key.nexusos.arn
}
