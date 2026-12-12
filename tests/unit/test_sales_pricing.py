"""Unit tests for server-side Decimal sales pricing, discount approval tiers and quote expiry."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.domains.sales.pricing import (
    compute_line_pricing,
    is_quote_expired,
    required_approval_tier_for_discount,
)
from app.policy.tiers import RiskTier


def test_compute_line_pricing_decimal_accuracy():
    p = compute_line_pricing(
        quantity=Decimal("10"),
        unit_price=Decimal("100.00"),
        discount_pct=Decimal("15.00"),
        tax_rate=Decimal("0.20"),
    )
    assert p["gross"] == Decimal("1000.0000")
    assert p["discount_amount"] == Decimal("150.0000")
    assert p["subtotal"] == Decimal("850.0000")
    assert p["tax"] == Decimal("170.0000")
    assert p["total"] == Decimal("1020.0000")


def test_discount_approval_tiers_and_expiry():
    assert required_approval_tier_for_discount(Decimal("5")) == RiskTier.R1_REVERSIBLE_DRAFT
    assert required_approval_tier_for_discount(Decimal("15")) == RiskTier.R2_CONSEQUENTIAL
    assert required_approval_tier_for_discount(Decimal("30")) == RiskTier.R3_HIGH_RISK

    now = datetime(2026, 12, 12, 12, 0, tzinfo=timezone.utc)
    assert is_quote_expired(now - timedelta(minutes=1), now=now) is True
    assert is_quote_expired(now + timedelta(days=7), now=now) is False
    assert is_quote_expired(None, now=now) is False

    with pytest.raises(ValueError):
        compute_line_pricing(quantity=Decimal("1"), unit_price=Decimal("10"), discount_pct=Decimal("150"))
