from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, utcnow
from app.modules.auth.models import User
from app.modules.suppliers.models import Supplier


class ContractStatus:
    DRAFT = "DRAFT"
    IN_REVIEW = "IN_REVIEW"
    ACTIVE = "ACTIVE"
    RENEWAL_IN_PROGRESS = "RENEWAL_IN_PROGRESS"
    EXIT_IN_PROGRESS = "EXIT_IN_PROGRESS"
    EXPIRED = "EXPIRED"
    TERMINATED = "TERMINATED"
    REJECTED = "REJECTED"

    LIVE = (ACTIVE, RENEWAL_IN_PROGRESS, EXIT_IN_PROGRESS)


class Contract(Base):
    __tablename__ = "contracts"

    id: Mapped[int] = mapped_column(primary_key=True)
    reference: Mapped[str] = mapped_column(String(30), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    contract_type: Mapped[str] = mapped_column(String(60))  # e.g. SaaS, Services, Supply, Licence
    status: Mapped[str] = mapped_column(String(30), default=ContractStatus.DRAFT, index=True)
    confidentiality: Mapped[str] = mapped_column(String(20), default="INTERNAL")  # INTERNAL | CONFIDENTIAL | RESTRICTED

    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"))
    business_owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    procurement_owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))

    start_date: Mapped[date | None] = mapped_column(Date)
    expiry_date: Mapped[date | None] = mapped_column(Date, index=True)
    term_months: Mapped[int | None]
    notice_period_days: Mapped[int] = mapped_column(default=30)
    auto_renew: Mapped[bool] = mapped_column(default=False)
    annual_value: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    currency: Mapped[str] = mapped_column(String(3), default="GBP")
    cost_centre: Mapped[str | None] = mapped_column(String(20))

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    supplier: Mapped[Supplier] = relationship(lazy="joined")
    business_owner: Mapped[User] = relationship(foreign_keys=[business_owner_id], lazy="joined")
    procurement_owner: Mapped[User | None] = relationship(foreign_keys=[procurement_owner_id], lazy="joined")
    obligations: Mapped[list["Obligation"]] = relationship(back_populates="contract", order_by="Obligation.due_date")
    purchase_orders: Mapped[list["PurchaseOrder"]] = relationship(back_populates="contract")
    access_grants: Mapped[list["ContractAccess"]] = relationship(back_populates="contract")

    # ---- derived dates -------------------------------------------------
    @property
    def notice_deadline(self) -> date | None:
        """Last day a renewal/exit decision can be communicated to the supplier."""
        if not self.expiry_date:
            return None
        return self.expiry_date - timedelta(days=self.notice_period_days)

    def days_to_expiry(self, today: date | None = None) -> int | None:
        if not self.expiry_date:
            return None
        return (self.expiry_date - (today or date.today())).days

    def days_to_notice_deadline(self, today: date | None = None) -> int | None:
        nd = self.notice_deadline
        return None if nd is None else (nd - (today or date.today())).days


class ContractAccess(Base):
    """Explicit record-level grant (e.g. a Business SME invited to a collaborative review)."""

    __tablename__ = "contract_access"
    __table_args__ = (UniqueConstraint("contract_id", "user_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    contract_id: Mapped[int] = mapped_column(ForeignKey("contracts.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    access_level: Mapped[str] = mapped_column(String(10), default="READ")  # READ | CONTRIBUTE
    granted_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    contract: Mapped[Contract] = relationship(back_populates="access_grants")


class Obligation(Base):
    __tablename__ = "obligations"

    id: Mapped[int] = mapped_column(primary_key=True)
    contract_id: Mapped[int] = mapped_column(ForeignKey("contracts.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    obligation_type: Mapped[str] = mapped_column(String(40))  # PAYMENT | SLA_REPORT | INSURANCE | AUDIT | DATA_PROTECTION | PRICE_REVIEW
    owner_party: Mapped[str] = mapped_column(String(20), default="SUPPLIER")  # SUPPLIER | NORTHSAR
    due_date: Mapped[date | None] = mapped_column(Date)
    recurrence: Mapped[str | None] = mapped_column(String(20))  # MONTHLY | QUARTERLY | ANNUAL | ONCE
    status: Mapped[str] = mapped_column(String(20), default="OPEN")  # OPEN | MET | BREACHED | WAIVED
    notes: Mapped[str | None] = mapped_column(Text)

    contract: Mapped[Contract] = relationship(back_populates="obligations")


class PurchaseOrder(Base):
    """Read-model mirror of ERP purchase orders, synced by integrations.erp."""

    __tablename__ = "purchase_orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    po_number: Mapped[str] = mapped_column(String(30), unique=True)
    contract_id: Mapped[int | None] = mapped_column(ForeignKey("contracts.id", ondelete="SET NULL"), index=True)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"))
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    currency: Mapped[str] = mapped_column(String(3), default="GBP")
    status: Mapped[str] = mapped_column(String(20))  # OPEN | PART_INVOICED | CLOSED
    raised_on: Mapped[date] = mapped_column(Date)
    invoiced_to_date: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0)
    last_synced_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    contract: Mapped[Contract | None] = relationship(back_populates="purchase_orders")
