"""Synthetic contract documents (DOCX drafts/redlines, PDF executed copies) for demos and RAG tests.
All parties, terms and figures are fictitious."""
import io
from dataclasses import dataclass
from datetime import date


@dataclass
class ContractFacts:
    reference: str
    title: str
    supplier: str
    start_date: date
    expiry_date: date
    notice_days: int
    annual_value: float
    currency: str
    auto_renew: bool


def _clauses(f: ContractFacts, *, payment_days: int, liability_multiple: int, extra: str | None) -> list[tuple[str, str]]:
    renewal = (
        f"This Agreement shall automatically renew for successive twelve (12) month periods unless either party "
        f"gives not less than {f.notice_days} days' written notice of non-renewal before the Expiry Date."
        if f.auto_renew else
        f"This Agreement shall not renew automatically. Any renewal must be agreed in writing by both parties. "
        f"The Customer shall notify the Supplier of its renewal intention no later than {f.notice_days} days "
        f"before the Expiry Date."
    )
    clauses = [
        ("1. Definitions", f"'Customer' means NorthSar Ltd. 'Supplier' means {f.supplier}. 'Services' means the "
                           f"services described in Schedule 1 relating to {f.title.lower()}."),
        ("2. Term", f"This Agreement commences on {f.start_date:%d %B %Y} and expires on {f.expiry_date:%d %B %Y} "
                    f"(the 'Expiry Date') unless terminated earlier in accordance with clause 9."),
        ("3. Renewal", renewal),
        ("4. Charges and Payment", f"The annual charges are {f.currency} {f.annual_value:,.2f} excluding VAT. "
                                   f"Invoices must quote a valid NorthSar purchase order number and are payable "
                                   f"within {payment_days} days of receipt of a valid invoice."),
        ("5. Service Levels", "The Supplier shall meet the service levels in Schedule 2 and provide a monthly "
                              "service report within ten (10) working days of each month end. Service credits "
                              "apply for availability below 99.5%."),
        ("6. Data Protection", "The Supplier shall process personal data only on documented instructions, maintain "
                               "appropriate technical and organisational measures, and notify the Customer of any "
                               "personal data breach without undue delay and in any event within 24 hours."),
        ("7. Information Security", "The Supplier shall maintain ISO/IEC 27001 certification (or equivalent), permit "
                                    "annual security assessments, and remediate critical vulnerabilities within 14 days."),
        ("8. Limitation of Liability", f"Each party's total liability in any contract year shall not exceed "
                                       f"{liability_multiple * 100}% of the charges paid or payable in that year."),
        ("9. Termination", "Either party may terminate for material breach not remedied within 30 days of notice. "
                           "The Customer may terminate for convenience on 90 days' written notice."),
        ("10. Exit and Data Return", "On expiry or termination the Supplier shall return all Customer data in an "
                                     "agreed format within 30 days and certify its secure deletion thereafter."),
        ("11. Insurance", "The Supplier shall maintain professional indemnity insurance of not less than "
                          "GBP 5,000,000 and provide evidence annually."),
        ("12. Governing Law", "This Agreement is governed by the laws of England and Wales."),
    ]
    if extra:
        clauses.insert(8, ("8A. Price Review", extra))
    return clauses


VERSION_PROFILES = {
    # version_no: (kind, payment_days, liability_multiple, extra clause, change summary)
    1: ("DRAFT", 30, 100, None, "Initial draft from procurement template"),
    2: ("REDLINE", 45, 150, None, "Supplier redline: payment 45 days, liability cap 150%"),
    3: ("EXECUTED", 45, 125, "Charges may be adjusted annually by no more than CPI + 1%.",
        "Executed version: liability 125%, CPI+1% price-review cap agreed"),
}


def build_docx(f: ContractFacts, version_no: int) -> bytes:
    from docx import Document

    kind, pay, liab, extra, _ = VERSION_PROFILES[version_no]
    doc = Document()
    doc.add_heading(f"{f.title}", level=1)
    doc.add_paragraph(f"Contract reference: {f.reference}    Version: v{version_no} ({kind})")
    doc.add_paragraph(f"Between NorthSar Ltd (Customer) and {f.supplier} (Supplier)")
    doc.add_paragraph("SYNTHETIC SAMPLE - FOR DEMONSTRATION ONLY")
    for heading, body in _clauses(f, payment_days=pay, liability_multiple=liab, extra=extra):
        doc.add_paragraph(heading)
        doc.add_paragraph(body)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def build_pdf(f: ContractFacts, version_no: int) -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    kind, pay, liab, extra, _ = VERSION_PROFILES[version_no]
    styles = getSampleStyleSheet()
    buf = io.BytesIO()
    story = [
        Paragraph(f.title, styles["Title"]),
        Paragraph(f"Contract reference: {f.reference} &nbsp; Version: v{version_no} ({kind})", styles["Normal"]),
        Paragraph(f"Between NorthSar Ltd (Customer) and {f.supplier} (Supplier)", styles["Normal"]),
        Paragraph("SYNTHETIC SAMPLE - FOR DEMONSTRATION ONLY", styles["Italic"]),
        Spacer(1, 12),
    ]
    for heading, body in _clauses(f, payment_days=pay, liability_multiple=liab, extra=extra):
        story += [Paragraph(heading, styles["Heading3"]), Paragraph(body, styles["BodyText"])]
    story += [Spacer(1, 24), Paragraph("Signed for and on behalf of NorthSar Ltd: ______________", styles["Normal"]),
              Paragraph(f"Signed for and on behalf of {f.supplier}: ______________", styles["Normal"])]
    SimpleDocTemplate(buf, pagesize=A4, title=f"{f.reference} v{version_no}").build(story)
    return buf.getvalue()
