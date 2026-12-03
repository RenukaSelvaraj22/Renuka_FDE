"""Synthetic demo data. Dates are relative to *today* so the 90/60/30 views are always populated.

    python -m app.db.seed --reset      # drop & recreate everything
    python -m app.db.seed --if-empty   # seed only on a fresh database (used by docker compose)

All people, suppliers and contracts are fictitious. Every demo user's password is "demo".
"""
import argparse
import logging
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.core.dates import add_months
from app.core.security import hash_password
from app.db.init_db import init_db
from app.modules.auth.models import User
from app.modules.contracts.models import Contract, ContractStatus, Obligation, PurchaseOrder
from app.modules.documents import synthetic
from app.modules.documents.service import store_version
from app.modules.notifications.service import scan_renewal_alerts
from app.modules.suppliers.models import Supplier
from app.modules.workflows import engine
from app.modules.workflows.models import WorkflowInstance, WorkflowType

log = logging.getLogger("clm.seed")
TODAY = date.today()

USERS = [
    # key, email, name, department, title, roles
    ("alex", "alex.owner@northsar.example", "Alex Morgan", "Operations", "Head of Operations", ["BUSINESS_OWNER"]),
    ("jordan", "jordan.owner@northsar.example", "Jordan Patel", "IT Infrastructure", "Infrastructure Lead", ["BUSINESS_OWNER"]),
    ("priya", "priya.procurement@northsar.example", "Priya Shah", "Procurement", "Category Manager", ["PROCUREMENT"]),
    ("tom", "tom.procurement@northsar.example", "Tom Reed", "Procurement", "Head of Procurement", ["PROCUREMENT", "APPROVER"]),
    ("fiona", "fiona.finance@northsar.example", "Fiona Clarke", "Finance", "Commercial Finance Partner", ["FINANCE"]),
    ("liam", "liam.legal@northsar.example", "Liam O'Connor", "Legal", "Senior Counsel", ["LEGAL"]),
    ("chloe", "chloe.compliance@northsar.example", "Chloe Evans", "Compliance", "Compliance Manager", ["COMPLIANCE"]),
    ("sam", "sam.cyber@northsar.example", "Sam Okafor", "Cybersecurity", "Security Risk Analyst", ["CYBERSECURITY"]),
    ("ian", "ian.it@northsar.example", "Ian Brooks", "IT", "Enterprise Architect", ["IT"]),
    ("diana", "diana.director@northsar.example", "Diana Walsh", "Executive", "Chief Procurement Officer", ["APPROVER"]),
    ("admin", "admin@northsar.example", "Platform Admin", "IT", "CLM Administrator", ["ADMIN"]),
    ("auditor", "audit.reader@northsar.example", "Audit Reader", "Internal Audit", "Internal Auditor", ["AUDITOR"]),
]

SUPPLIERS = [
    ("brightwave", "Brightwave Cloud Services", "V-10021", "Cloud & Hosting", "HIGH"),
    ("kestrel", "Kestrel Logistics", "V-10034", "Logistics", "MEDIUM"),
    ("orbitline", "Orbitline Telecom", "V-10047", "Telecoms", "LOW"),
    ("harbourview", "Harbourview Facilities", "V-10052", "Facilities", "MEDIUM"),
    ("quantafy", "Quantafy Analytics", "V-10068", "Software", "MEDIUM"),
    ("sentinel", "Sentinel CyberGuard", "V-10071", "Security Services", "HIGH"),
    ("ironbridge", "Ironbridge Engineering", "V-10085", "Engineering", "MEDIUM"),
    ("clearpath", "Clearpath Payroll", "V-10093", "HR & Payroll", "HIGH"),
    ("novagrid", "Novagrid Energy", "V-10104", "Energy", "LOW"),
    ("lumen", "Lumen Print & Mail", "V-10112", "Print", "LOW"),
]

# ref, title, supplier, owner, procurement, type, days_to_expiry, term_months, notice_days, value, auto_renew, confidentiality
CONTRACTS = [
    ("CON-2023-0101", "Cloud hosting & managed services", "brightwave", "jordan", "priya", "Managed Service", 12, 36, 30, 480000, False, "CONFIDENTIAL"),
    ("CON-2022-0087", "Warehouse logistics & distribution", "kestrel", "alex", "priya", "Services", 26, 36, 60, 1250000, False, "INTERNAL"),
    ("CON-2023-0144", "Corporate mobile & data plan", "orbitline", "alex", "tom", "Telecoms", 29, 24, 30, 96000, True, "INTERNAL"),
    ("CON-2024-0012", "Facilities management - HQ", "harbourview", "alex", "priya", "Services", 40, 24, 30, 310000, False, "INTERNAL"),
    ("CON-2024-0031", "BI & analytics platform licences", "quantafy", "jordan", "tom", "SaaS", 52, 24, 45, 145000, False, "INTERNAL"),
    ("CON-2023-0178", "Managed SOC & threat monitoring", "sentinel", "jordan", "priya", "Managed Service", 58, 36, 60, 420000, False, "RESTRICTED"),
    ("CON-2024-0055", "Plant maintenance services", "ironbridge", "alex", "priya", "Services", 67, 24, 60, 275000, False, "INTERNAL"),
    ("CON-2024-0063", "Payroll outsourcing", "clearpath", "alex", "tom", "BPO", 84, 36, 60, 188000, False, "CONFIDENTIAL"),
    ("CON-2024-0070", "Energy supply - all sites", "novagrid", "alex", "priya", "Supply", 89, 24, 60, 890000, True, "INTERNAL"),
    ("CON-2025-0004", "Print & mail services", "lumen", "alex", "priya", "Services", 150, 24, 30, 42000, False, "INTERNAL"),
    ("CON-2025-0019", "Cloud backup & DR", "brightwave", "jordan", "tom", "SaaS", 300, 36, 90, 120000, False, "CONFIDENTIAL"),
    ("CON-2023-0122", "Courier services", "kestrel", "alex", "priya", "Services", -5, 24, 30, 38000, False, "INTERNAL"),
]


def _dt(d: date) -> datetime:
    return datetime.combine(d, time(10, 0), tzinfo=timezone.utc)


def _complete(db: Session, wf: WorkflowInstance, code: str, user: User, outcome: str = "APPROVED", comments: str | None = None):
    stage = next(s for s in wf.stages if s.code == code)
    engine.complete_stage(db, stage, user, outcome, comments)
    db.flush()


def seed(db: Session) -> None:
    users = {k: User(email=e, full_name=n, department=d, job_title=t, roles=r, password_hash=hash_password("demo"))
             for k, e, n, d, t, r in USERS}
    db.add_all(users.values())
    suppliers = {k: Supplier(name=n, erp_vendor_id=v, category=c, risk_rating=risk, registration_no=f"GB{v[2:]}77",
                             contact_name="Account Manager", contact_email=f"contracts@{k}.example",
                             contact_phone="+44 20 7946 0000", address=f"1 {n.split()[0]} Way, London")
                 for k, n, v, c, risk in SUPPLIERS}
    db.add_all(suppliers.values())
    db.flush()

    contracts: dict[str, Contract] = {}
    po_seq = 4500001200
    for ref, title, sup, owner, proc, ctype, days, term, notice, value, auto, conf in CONTRACTS:
        expiry = TODAY + timedelta(days=days)
        start = add_months(expiry + timedelta(days=1), -term)
        c = Contract(
            reference=ref, title=title, contract_type=ctype, status=ContractStatus.ACTIVE, confidentiality=conf,
            supplier_id=suppliers[sup].id, business_owner_id=users[owner].id, procurement_owner_id=users[proc].id,
            start_date=start, expiry_date=expiry, term_months=term, notice_period_days=notice, auto_renew=auto,
            annual_value=Decimal(value), currency="GBP", cost_centre=f"CC-{100 + len(contracts)}",
            description=f"{title} provided by {suppliers[sup].name} to NorthSar Ltd.",
        )
        db.add(c)
        db.flush()
        contracts[ref] = c
        db.add_all([
            Obligation(contract_id=c.id, title="Monthly service performance report", obligation_type="SLA_REPORT",
                       owner_party="SUPPLIER", due_date=TODAY.replace(day=1) + timedelta(days=40), recurrence="MONTHLY"),
            Obligation(contract_id=c.id, title="Insurance certificate renewal evidence", obligation_type="INSURANCE",
                       owner_party="SUPPLIER", due_date=TODAY + timedelta(days=45 + len(contracts) * 11),
                       recurrence="ANNUAL"),
            Obligation(contract_id=c.id, title="Annual price review (CPI + 1% cap)", obligation_type="PRICE_REVIEW",
                       owner_party="NORTHSAR", due_date=expiry - timedelta(days=notice + 30), recurrence="ANNUAL"),
            Obligation(contract_id=c.id, title="Data protection / security assessment", obligation_type="DATA_PROTECTION",
                       owner_party="SUPPLIER", due_date=TODAY + timedelta(days=25 + len(contracts) * 7), recurrence="ANNUAL"),
        ])
        for i in range(2 if value > 200000 else 1):
            po_seq += 1
            amount = Decimal(value) / (2 if value > 200000 else 1)
            db.add(PurchaseOrder(po_number=f"PO-{po_seq}", contract_id=c.id, supplier_id=c.supplier_id, amount=amount,
                                 status="OPEN" if i == 0 else "PART_INVOICED", raised_on=start + timedelta(days=7 + i * 180),
                                 invoiced_to_date=(amount * Decimal("0.6")).quantize(Decimal("0.01"))))
    db.commit()

    # ---- versioned synthetic documents (DOCX drafts / redline, PDF executed) ----
    for ref, c in contracts.items():
        facts = synthetic.ContractFacts(ref, c.title, c.supplier.name, c.start_date, c.expiry_date,
                                        c.notice_period_days, float(c.annual_value), c.currency, c.auto_renew)
        for v, (uploader, builder, ext) in {1: ("priya", synthetic.build_docx, "docx"),
                                            2: ("liam", synthetic.build_docx, "docx"),
                                            3: ("priya", synthetic.build_pdf, "pdf")}.items():
            kind, *_, summary = synthetic.VERSION_PROFILES[v]
            store_version(db, c, users[uploader], file_name=f"{ref}_v{v}_{kind.lower()}.{ext}", data=builder(facts, v),
                          kind=kind, change_summary=summary, uploaded_at=_dt(c.start_date - timedelta(days=(3 - v) * 10 + 1)))
        db.commit()

    # ---- Renewal in progress with overdue reviews (at-risk demo) ----
    hq = contracts["CON-2024-0012"]
    wf = engine.start_workflow(db, hq, WorkflowType.RENEWAL, users["priya"], reason="Renewal initiated at 60-day alert",
                               planned_start=TODAY - timedelta(days=16))
    wf.started_at = _dt(TODAY - timedelta(days=16))
    db.flush()
    _complete(db, wf, "RENEWAL_INTAKE", users["alex"], "COMPLETED", "Service still required; minor scope change for new floor.")
    _complete(db, wf, "PROC_DRAFT", users["priya"], "COMPLETED", "Benchmarked 3 suppliers; incumbent best value at +3.5%.")
    _complete(db, wf, "COMMERCIAL_REVIEW", users["fiona"], "APPROVED", "Within budget line CC-103.")
    _complete(db, wf, "LEGAL_REVIEW", users["liam"], "APPROVED", "Variation agreement acceptable.")
    _complete(db, wf, "IT_REVIEW", users["ian"], "APPROVED", "No IT impact.")
    db.commit()

    # ---- Renewal waiting at the human decision gate (approver demo; Tom initiated => cannot approve) ----
    bi = contracts["CON-2024-0031"]
    wf2 = engine.start_workflow(db, bi, WorkflowType.RENEWAL, users["tom"], reason="Renewal initiated at 90-day alert",
                                planned_start=TODAY - timedelta(days=20))
    wf2.started_at = _dt(TODAY - timedelta(days=20))
    db.flush()
    _complete(db, wf2, "RENEWAL_INTAKE", users["jordan"], "COMPLETED", "Platform critical for monthly reporting; add 20 seats.")
    _complete(db, wf2, "PROC_DRAFT", users["tom"], "COMPLETED", "Negotiated 8% uplift down to 4%; 24-month term proposed.")
    _complete(db, wf2, "COMMERCIAL_REVIEW", users["fiona"], "APPROVED", "Budget approved for FY.")
    _complete(db, wf2, "LEGAL_REVIEW", users["liam"], "CHANGES_REQUESTED", "Liability cap must be at least 125%.")
    _complete(db, wf2, "PROC_DRAFT", users["tom"], "COMPLETED", "Supplier accepted 125% liability cap.")
    for code, who in [("COMMERCIAL_REVIEW", "fiona"), ("LEGAL_REVIEW", "liam"), ("COMPLIANCE_REVIEW", "chloe"),
                      ("CYBER_REVIEW", "sam"), ("IT_REVIEW", "ian")]:
        _complete(db, wf2, code, users[who], "APPROVED", "Reviewed in iteration 2 - no further issues.")
    _complete(db, wf2, "COLLAB_REVIEW", users["priya"], "COMPLETED", "Teams review held with BI SMEs; recommendation: RENEW 24m.")
    db.commit()

    # ---- New contract request from a business owner ----
    req = Contract(reference=f"CON-{TODAY.year}-0001", title="Data science consultancy (demand forecasting)",
                   contract_type="Consultancy", supplier_id=suppliers["quantafy"].id, business_owner_id=users["alex"].id,
                   procurement_owner_id=users["priya"].id, term_months=12, notice_period_days=30,
                   annual_value=Decimal(85000), description="Six-month forecasting model build plus 6 months support.")
    db.add(req)
    db.flush()
    engine.start_workflow(db, req, WorkflowType.NEW_CONTRACT, users["alex"], reason="New contract request")
    db.commit()

    scan_renewal_alerts(db)


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true")
    parser.add_argument("--if-empty", action="store_true")
    args = parser.parse_args()

    init_db(reset=args.reset)
    with SessionLocal() as db:
        if args.if_empty and db.scalar(select(func.count()).select_from(User)):
            log.info("Database already seeded; skipping.")
            return
        seed(db)
    log.info("Seed complete.")


if __name__ == "__main__":
    main()
