"""ERP adapter (MVP: reads the purchase_orders mirror table).

Production: a scheduled sync pulls PO / vendor / invoice data from the ERP (OData/REST or
file drop) into `purchase_orders`; the CLM never writes payments to the ERP, it only links
contract references to PO numbers so Finance can check spend vs. contract value.
"""
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.contracts.models import PurchaseOrder


def get_purchase_orders(db: Session, contract_id: int) -> list[PurchaseOrder]:
    return list(db.scalars(select(PurchaseOrder).where(PurchaseOrder.contract_id == contract_id)
                           .order_by(PurchaseOrder.raised_on)))


def spend_summary(db: Session, contract_id: int) -> dict:
    pos = get_purchase_orders(db, contract_id)
    committed = sum((p.amount for p in pos), Decimal(0))
    invoiced = sum((p.invoiced_to_date for p in pos), Decimal(0))
    return {"po_count": len(pos), "committed": float(committed), "invoiced": float(invoiced)}
