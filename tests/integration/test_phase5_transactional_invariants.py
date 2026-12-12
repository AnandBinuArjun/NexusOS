"""Phase 5 Gate: Balanced Double-Entry Journal Posting, Reversal & Atomic Stock Reservation."""

from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.core.auth import create_local_dev_token, get_current_user, get_principal
from app.core.errors import ProblemError
from app.domains.finance.ledger_router import (
    JournalEntryCreate,
    JournalLineInput,
    get_journal_entry,
    post_journal_entry,
    reverse_journal_entry,
)
from app.domains.inventory.router import (
    InventoryItemCreate,
    ReserveStockRequest,
    create_inventory_item,
    reserve_stock,
)


def _req(corr_id: str = "p5-corr-1"):
    return SimpleNamespace(state=SimpleNamespace(correlation_id=corr_id))


def _principal(db, subject: str, email: str, tenant_slug: str):
    token = create_local_dev_token(oidc_subject=subject, email=email)
    user = get_current_user(request=_req(), authorization=f"Bearer {token}", session_cookie=None, x_csrf_token=None, db=db)
    return get_principal(request=_req(), x_tenant_id=tenant_slug, user=user, db=db)


def test_unbalanced_journal_rejected_and_immutable_reversal(test_db_session):
    TestingSession, _ids = test_db_session
    with TestingSession() as db:
        finance = _principal(db, "dev|frank-acme-finance", "frank@acme.demo.invalid", "acme-demo")
        globex = _principal(db, "dev|dave-globex", "dave@globex.demo.invalid", "globex-demo")

        # Unbalanced journal MUST be rejected (422)
        with pytest.raises(ProblemError) as unbal:
            post_journal_entry(
                body=JournalEntryCreate(
                    description="Unbalanced entry test",
                    lines=[
                        JournalLineInput(account_code="1100", currency="GBP", debit=Decimal("100.00")),
                        JournalLineInput(account_code="4000", currency="GBP", credit=Decimal("99.99")),
                    ],
                ),
                principal=finance,
                db=db,
            )
        assert unbal.value.status == 422

        # Balanced journal posts cleanly
        posted = post_journal_entry(
            body=JournalEntryCreate(
                description="Sales invoice recognition",
                lines=[
                    JournalLineInput(account_code="1100", currency="GBP", debit=Decimal("720.0000")),
                    JournalLineInput(account_code="4000", currency="GBP", credit=Decimal("600.0000")),
                    JournalLineInput(account_code="2200", currency="GBP", credit=Decimal("120.0000")),
                ],
            ),
            principal=finance,
            db=db,
        )
        assert posted.status == "posted"

        # Cross-tenant cannot read journal entry
        with pytest.raises(ProblemError) as xj:
            get_journal_entry(entry_id=posted.id, principal=globex, db=db)
        assert xj.value.status == 404

        # Immutable reversal swaps debit and credit
        rev = reverse_journal_entry(entry_id=posted.id, principal=finance, db=db)
        assert rev.reversed_from_id == posted.id
        assert sum(line.debit for line in rev.lines) == Decimal("720.0000")
        assert sum(line.credit for line in rev.lines) == Decimal("720.0000")
        assert get_journal_entry(entry_id=posted.id, principal=finance, db=db).status == "reversed"


def test_inventory_prevents_negative_stock_reservation(test_db_session):
    TestingSession, _ids = test_db_session
    with TestingSession() as db:
        admin = _principal(db, "dev|alice-acme", "alice@acme.demo.invalid", "acme-demo")
        globex = _principal(db, "dev|dave-globex", "dave@globex.demo.invalid", "globex-demo")

        item = create_inventory_item(
            body=InventoryItemCreate(sku="HW-GATEWAY-1", name="Edge Gateway", on_hand=Decimal("5.0000")),
            principal=admin,
            db=db,
        )
        r1 = reserve_stock(item_id=item.id, body=ReserveStockRequest(quantity=Decimal("3.0000")), principal=admin, db=db)
        assert Decimal(str(r1.reserved)) == Decimal("3.0000")

        # Attempting to reserve 3 more (only 2 available) MUST fail (409)
        with pytest.raises(ProblemError) as neg:
            reserve_stock(item_id=item.id, body=ReserveStockRequest(quantity=Decimal("3.0000")), principal=admin, db=db)
        assert neg.value.status == 409

        # Cross-tenant cannot reserve Tenant A inventory
        with pytest.raises(ProblemError) as xi:
            reserve_stock(item_id=item.id, body=ReserveStockRequest(quantity=Decimal("1.0000")), principal=globex, db=db)
        assert xi.value.status == 404
