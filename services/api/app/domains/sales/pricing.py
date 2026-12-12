"""Server-side Sales pricing, discount approval threshold, and quote expiry helpers.

All monetary arithmetic uses Decimal rounded with ROUND_HALF_UP to 4 decimal places.
Never trusts client-computed discounts, totals, or expiry bypasses.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal

from app.policy.tiers import RiskTier

QUANT = Decimal("0.0001")
MAX_AUTONOMOUS_DISCOUNT_PCT = Decimal("10.0000")


def compute_line_pricing(
    *,
    quantity: Decimal,
    unit_price: Decimal,
    discount_pct: Decimal = Decimal("0.0000"),
    tax_rate: Decimal = Decimal("0.2000"),
) -> dict[str, Decimal]:
    if quantity <= 0:
        raise ValueError("Quantity must be greater than zero.")
    if unit_price < 0:
        raise ValueError("Unit price cannot be negative.")
    if discount_pct < 0 or discount_pct > 100:
        raise ValueError("Discount percentage must be between 0 and 100.")
    if tax_rate < 0 or tax_rate > 1:
        raise ValueError("Tax rate must be between 0 and 1.")

    gross = (quantity * unit_price).quantize(QUANT, rounding=ROUND_HALF_UP)
    discount_amount = (gross * discount_pct / Decimal("100")).quantize(QUANT, rounding=ROUND_HALF_UP)
    subtotal = (gross - discount_amount).quantize(QUANT, rounding=ROUND_HALF_UP)
    tax = (subtotal * tax_rate).quantize(QUANT, rounding=ROUND_HALF_UP)
    total = (subtotal + tax).quantize(QUANT, rounding=ROUND_HALF_UP)
    return {
        "gross": gross,
        "discount_amount": discount_amount,
        "subtotal": subtotal,
        "tax": tax,
        "total": total,
    }


def required_approval_tier_for_discount(discount_pct: Decimal) -> RiskTier:
    """Discounts above 10% require R2 human approval; above 25% require R3 dual control."""
    if discount_pct > Decimal("25.0000"):
        return RiskTier.R3_HIGH_RISK
    if discount_pct > MAX_AUTONOMOUS_DISCOUNT_PCT:
        return RiskTier.R2_CONSEQUENTIAL
    return RiskTier.R1_REVERSIBLE_DRAFT


def is_quote_expired(expires_at: datetime | None, *, now: datetime | None = None) -> bool:
    if expires_at is None:
        return False
    ref = now or datetime.now(timezone.utc)
    exp = expires_at if expires_at.tzinfo is not None else expires_at.replace(tzinfo=timezone.utc)
    return ref > exp
