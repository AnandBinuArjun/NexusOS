from __future__ import annotations

import uuid
from decimal import Decimal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.service import record_audit_and_outbox
from app.core.auth import Principal, require_permission
from app.core.errors import ProblemError
from app.db.base import get_db
from app.db.models import InventoryItem, PurchaseOrder

router = APIRouter(tags=["Inventory & Procurement"])


class InventoryItemCreate(BaseModel):
    sku: str = Field(..., min_length=1, max_length=80)
    name: str = Field(..., min_length=1, max_length=200)
    on_hand: Decimal = Field(default=Decimal("0.0000"), ge=0)


class ReserveStockRequest(BaseModel):
    quantity: Decimal = Field(..., gt=0)


class InventoryItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    sku: str
    name: str
    on_hand: Decimal
    reserved: Decimal
    version: int


class PurchaseOrderCreate(BaseModel):
    supplier_name: str = Field(..., min_length=2, max_length=200)
    total: Decimal = Field(..., gt=0)
    currency: str = Field(default="GBP", min_length=3, max_length=3)


class PurchaseOrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    po_number: str
    supplier_name: str
    status: str
    total: Decimal
    currency: str
    version: int


@router.get("/inventory", response_model=list[InventoryItemResponse])
def list_inventory_items(
    principal: Principal = Depends(require_permission("inventory:write")),
    db: Session = Depends(get_db),
) -> list[InventoryItemResponse]:
    rows = db.execute(
        select(InventoryItem)
        .where(InventoryItem.tenant_id == principal.tenant_id)
        .order_by(InventoryItem.sku.asc())
    ).scalars().all()
    return [InventoryItemResponse.model_validate(i) for i in rows]


@router.post("/inventory", response_model=InventoryItemResponse, status_code=201)
def create_inventory_item(
    body: InventoryItemCreate,
    principal: Principal = Depends(require_permission("inventory:write")),
    db: Session = Depends(get_db),
) -> InventoryItemResponse:
    item = InventoryItem(
        tenant_id=principal.tenant_id,
        sku=body.sku.strip().upper(),
        name=body.name.strip(),
        on_hand=body.on_hand,
        reserved=Decimal("0.0000"),
    )
    db.add(item)
    db.commit()
    return InventoryItemResponse.model_validate(item)


@router.post("/inventory/{item_id}/reserve", response_model=InventoryItemResponse)
def reserve_stock(
    item_id: str,
    body: ReserveStockRequest,
    principal: Principal = Depends(require_permission("inventory:write")),
    db: Session = Depends(get_db),
) -> InventoryItemResponse:
    item = db.execute(
        select(InventoryItem).where(InventoryItem.tenant_id == principal.tenant_id, InventoryItem.id == item_id)
    ).scalar_one_or_none()
    if item is None:
        raise ProblemError(status=404, title="Not Found", detail="Inventory item not found.")

    available = Decimal(str(item.on_hand)) - Decimal(str(item.reserved))
    if body.quantity > available:
        raise ProblemError(
            status=409,
            title="Insufficient Stock",
            detail=f"Cannot reserve {body.quantity}; only {available} available (no negative stock allowed).",
        )

    item.reserved = Decimal(str(item.reserved)) + body.quantity
    item.version += 1
    record_audit_and_outbox(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="stock.reserved",
        event_type="stock.reserved",
        resource_type="inventory_item",
        resource_id=item.id,
        aggregate_version=item.version,
        reason=f"Reserved {body.quantity} units of {item.sku}",
        correlation_id=principal.correlation_id,
        after_snapshot={"sku": item.sku, "reserved": str(item.reserved)},
        outbox_payload={"item_id": item.id, "sku": item.sku, "quantity": str(body.quantity)},
    )
    db.commit()
    return InventoryItemResponse.model_validate(item)


@router.get("/purchase-orders", response_model=list[PurchaseOrderResponse])
def list_purchase_orders(
    principal: Principal = Depends(require_permission("procurement:write")),
    db: Session = Depends(get_db),
) -> list[PurchaseOrderResponse]:
    rows = db.execute(
        select(PurchaseOrder)
        .where(PurchaseOrder.tenant_id == principal.tenant_id)
        .order_by(PurchaseOrder.created_at.desc())
    ).scalars().all()
    return [PurchaseOrderResponse.model_validate(po) for po in rows]


@router.post("/purchase-orders", response_model=PurchaseOrderResponse, status_code=201)
def create_purchase_order(
    body: PurchaseOrderCreate,
    principal: Principal = Depends(require_permission("procurement:write")),
    db: Session = Depends(get_db),
) -> PurchaseOrderResponse:
    po = PurchaseOrder(
        tenant_id=principal.tenant_id,
        po_number=f"PO-{uuid.uuid4().hex[:8].upper()}",
        supplier_name=body.supplier_name.strip(),
        status="draft",
        total=body.total,
        currency=body.currency.upper(),
        created_by=principal.user_id,
    )
    db.add(po)
    db.commit()
    return PurchaseOrderResponse.model_validate(po)
