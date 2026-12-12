"""Multi-provider AI Gateway abstraction (Bedrock, OpenAI-compatible, Anthropic-compatible, Ollama, Local).

Preserves `local-extractive-grounded-v1` as the default zero-credential adapter for tests and
local development. External providers are independently optional — never require all providers
to be configured, and never expose API keys in responses or logs.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from typing import Literal

ProviderId = Literal["local", "bedrock", "openai_compatible", "anthropic_compatible", "ollama"]


@dataclass(frozen=True)
class ProviderCapability:
    provider_id: ProviderId
    display_name: str
    configured: bool
    default_model: str
    supports_streaming: bool
    supports_embeddings: bool
    mode: Literal["local_fallback", "configured", "not_configured"]
    input_cost_per_1k_tokens_usd: float
    output_cost_per_1k_tokens_usd: float


@dataclass
class CircuitBreaker:
    failure_threshold: int = 3
    reset_timeout_seconds: int = 60
    failure_count: int = 0
    opened_at: float | None = None

    def is_open(self) -> bool:
        if self.opened_at is None:
            return False
        if (time.monotonic() - self.opened_at) >= self.reset_timeout_seconds:
            self.opened_at = None
            self.failure_count = 0
            return False
        return True

    def record_failure(self) -> None:
        self.failure_count += 1
        if self.failure_count >= self.failure_threshold:
            self.opened_at = time.monotonic()

    def record_success(self) -> None:
        self.failure_count = 0
        self.opened_at = None


@dataclass
class ProviderRegistry:
    breakers: dict[str, CircuitBreaker] = field(default_factory=dict)

    def get_breaker(self, provider_id: str) -> CircuitBreaker:
        if provider_id not in self.breakers:
            self.breakers[provider_id] = CircuitBreaker()
        return self.breakers[provider_id]

    def discover_capabilities(self) -> list[ProviderCapability]:
        bedrock_ok = bool(os.environ.get("AWS_BEDROCK_REGION") or os.environ.get("BEDROCK_MODEL_ID"))
        openai_ok = bool(os.environ.get("OPENAI_API_KEY") and os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1"))
        anthropic_ok = bool(os.environ.get("ANTHROPIC_API_KEY"))
        ollama_ok = bool(os.environ.get("OLLAMA_BASE_URL"))

        return [
            ProviderCapability(
                provider_id="local",
                display_name="Local Extractive Grounded Adapter",
                configured=True,
                default_model="local-extractive-grounded-v1",
                supports_streaming=False,
                supports_embeddings=False,
                mode="local_fallback",
                input_cost_per_1k_tokens_usd=0.0,
                output_cost_per_1k_tokens_usd=0.0,
            ),
            ProviderCapability(
                provider_id="bedrock",
                display_name="Amazon Bedrock",
                configured=bedrock_ok,
                default_model=os.environ.get("BEDROCK_MODEL_ID", "anthropic.claude-3-5-sonnet-20241022-v2:0"),
                supports_streaming=True,
                supports_embeddings=True,
                mode="configured" if bedrock_ok else "not_configured",
                input_cost_per_1k_tokens_usd=0.003,
                output_cost_per_1k_tokens_usd=0.015,
            ),
            ProviderCapability(
                provider_id="openai_compatible",
                display_name="OpenAI-Compatible API",
                configured=openai_ok,
                default_model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
                supports_streaming=True,
                supports_embeddings=True,
                mode="configured" if openai_ok else "not_configured",
                input_cost_per_1k_tokens_usd=0.00015,
                output_cost_per_1k_tokens_usd=0.0006,
            ),
            ProviderCapability(
                provider_id="anthropic_compatible",
                display_name="Anthropic-Compatible API",
                configured=anthropic_ok,
                default_model=os.environ.get("ANTHROPIC_MODEL", "claude-3-5-sonnet-latest"),
                supports_streaming=True,
                supports_embeddings=False,
                mode="configured" if anthropic_ok else "not_configured",
                input_cost_per_1k_tokens_usd=0.003,
                output_cost_per_1k_tokens_usd=0.015,
            ),
            ProviderCapability(
                provider_id="ollama",
                display_name="Ollama Local Models",
                configured=ollama_ok,
                default_model=os.environ.get("OLLAMA_MODEL", "llama3.1:8b"),
                supports_streaming=True,
                supports_embeddings=True,
                mode="configured" if ollama_ok else "not_configured",
                input_cost_per_1k_tokens_usd=0.0,
                output_cost_per_1k_tokens_usd=0.0,
            ),
        ]

    def estimate_cost_usd(self, provider_id: ProviderId, *, input_tokens: int, output_tokens: int) -> float:
        for cap in self.discover_capabilities():
            if cap.provider_id == provider_id:
                cost = (
                    (input_tokens / 1000.0) * cap.input_cost_per_1k_tokens_usd
                    + (output_tokens / 1000.0) * cap.output_cost_per_1k_tokens_usd
                )
                return round(cost, 6)
        return 0.0

    def select_provider(self, preferred: str | None = None) -> ProviderCapability:
        caps = {c.provider_id: c for c in self.discover_capabilities()}
        if preferred and preferred in caps:
            cap = caps[preferred]
            if cap.configured and not self.get_breaker(preferred).is_open():
                return cap
        return caps["local"]


registry = ProviderRegistry()
