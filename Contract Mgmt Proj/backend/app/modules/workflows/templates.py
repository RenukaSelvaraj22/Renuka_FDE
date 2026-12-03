"""Declarative workflow templates. Stages sharing a `sequence` run in parallel; the next sequence
opens only when every stage in the current one is complete. SLA days drive each stage's due date."""
from dataclasses import dataclass

from app.modules.auth.rbac import Role
from app.modules.workflows.models import StageType, WorkflowType


@dataclass(frozen=True)
class StageTemplate:
    code: str
    name: str
    sequence: int
    stage_type: str
    role: str
    sla_days: int
    description: str = ""
    auto_complete_by_initiator: bool = False


def _specialist_reviews(seq: int, *, sla: int = 5) -> list[StageTemplate]:
    return [
        StageTemplate("COMMERCIAL_REVIEW", "Commercial review", seq, StageType.REVIEW, Role.FINANCE, sla,
                      "Pricing, budget cover, PO/ERP alignment, payment terms."),
        StageTemplate("LEGAL_REVIEW", "Legal review", seq, StageType.REVIEW, Role.LEGAL, sla,
                      "Liability, indemnities, termination & renewal clauses, governing law."),
        StageTemplate("COMPLIANCE_REVIEW", "Compliance review", seq, StageType.REVIEW, Role.COMPLIANCE, sla,
                      "Regulatory, sanctions/ESG checks, data-protection (DPA) terms."),
        StageTemplate("CYBER_REVIEW", "Cybersecurity review", seq, StageType.REVIEW, Role.CYBERSECURITY, sla,
                      "Supplier security posture, certifications, incident-notification terms."),
        StageTemplate("IT_REVIEW", "IT requirements review", seq, StageType.REVIEW, Role.IT, sla,
                      "Integration, architecture fit, access provisioning, exit/data-return needs."),
    ]


TEMPLATES: dict[str, list[StageTemplate]] = {
    WorkflowType.NEW_CONTRACT: [
        StageTemplate("REQUEST", "Business request submitted", 1, StageType.TASK, Role.BUSINESS_OWNER, 1,
                      "Business owner raises the need, scope and budget.", auto_complete_by_initiator=True),
        StageTemplate("PROC_DRAFT", "Procurement drafting & sourcing", 2, StageType.TASK, Role.PROCUREMENT, 7,
                      "Procurement prepares the draft contract and uploads it as a new version."),
        *_specialist_reviews(3),
        StageTemplate("COLLAB_REVIEW", "Collaborative review (Teams) with Business SMEs", 4, StageType.TASK,
                      Role.PROCUREMENT, 3, "Consolidate review comments in the Teams channel; agree final draft."),
        StageTemplate("APPROVAL_GATE", "Approval gate", 5, StageType.GATE, Role.APPROVER, 3,
                      "Human decision: approve to proceed to signature, send back for revision, or reject."),
        StageTemplate("SIGNATURE", "Contract exchange & formal signature", 6, StageType.SIGNATURE,
                      Role.PROCUREMENT, 5, "Exchange with supplier; upload the EXECUTED version."),
        StageTemplate("ACTIVATE", "Record obligations & activate", 7, StageType.TASK, Role.PROCUREMENT, 2,
                      "Capture key dates/obligations; link ERP PO; contract becomes ACTIVE."),
    ],
    WorkflowType.RENEWAL: [
        StageTemplate("RENEWAL_INTAKE", "Business owner renewal input", 1, StageType.TASK, Role.BUSINESS_OWNER, 3,
                      "Confirm continued need, supplier performance and any scope change."),
        StageTemplate("PROC_DRAFT", "Procurement renewal position & draft", 2, StageType.TASK, Role.PROCUREMENT, 5,
                      "Market check, commercial position, renewal draft/variation uploaded."),
        *_specialist_reviews(3),
        StageTemplate("COLLAB_REVIEW", "Collaborative review (Teams) with Business SMEs", 4, StageType.TASK,
                      Role.PROCUREMENT, 3, "Iterate in Teams until all reviewers agree the recommendation."),
        StageTemplate("DECISION_GATE", "Renewal decision gate (human)", 5, StageType.GATE, Role.APPROVER, 3,
                      "Decide: RENEW, RENEGOTIATE (send back) or EXIT (starts termination)."),
        StageTemplate("SIGNATURE", "Exchange & formal signature", 6, StageType.SIGNATURE, Role.PROCUREMENT, 5,
                      "Signed renewal/variation exchanged; EXECUTED version uploaded."),
        StageTemplate("ACTIVATE", "Update term, dates & obligations", 7, StageType.TASK, Role.PROCUREMENT, 2,
                      "New term recorded; alerts re-arm automatically for the new expiry date."),
    ],
    WorkflowType.TERMINATION: [
        StageTemplate("EXIT_PLAN", "Exit plan & notice draft", 1, StageType.TASK, Role.PROCUREMENT, 3,
                      "Prepare exit plan, transition approach and notice letter."),
        StageTemplate("LEGAL_REVIEW", "Legal review of notice", 2, StageType.REVIEW, Role.LEGAL, 3,
                      "Validate notice period, termination rights and post-term obligations."),
        StageTemplate("COMMERCIAL_REVIEW", "Final commercial position", 2, StageType.REVIEW, Role.FINANCE, 3,
                      "Close POs in ERP, final invoices, credits/penalties."),
        StageTemplate("IT_REVIEW", "Access revocation & data return", 2, StageType.REVIEW, Role.IT, 3,
                      "Plan system access removal and data return."),
        StageTemplate("CYBER_REVIEW", "Data deletion assurance", 2, StageType.REVIEW, Role.CYBERSECURITY, 3,
                      "Obtain data-deletion certificate requirements."),
        StageTemplate("EXIT_GATE", "Exit decision gate (human)", 3, StageType.GATE, Role.APPROVER, 2,
                      "Confirm exit (APPROVE_EXIT) or retain the contract (RETAIN)."),
        StageTemplate("NOTICE_ISSUED", "Notice issued to supplier", 4, StageType.SIGNATURE, Role.PROCUREMENT, 2,
                      "Formal notice sent; signed notice uploaded as a NOTICE version."),
    ],
}

DRAFT_STAGE = {
    WorkflowType.NEW_CONTRACT: "PROC_DRAFT",
    WorkflowType.RENEWAL: "PROC_DRAFT",
    WorkflowType.TERMINATION: "EXIT_PLAN",
}

GATE_DECISIONS = {
    # decision -> effect: ADVANCE | SEND_BACK | EXIT | REJECT | CLOSE
    WorkflowType.NEW_CONTRACT: {"APPROVE": "ADVANCE", "REVISE": "SEND_BACK", "REJECT": "REJECT"},
    WorkflowType.RENEWAL: {"RENEW": "ADVANCE", "RENEGOTIATE": "SEND_BACK", "EXIT": "EXIT"},
    WorkflowType.TERMINATION: {"APPROVE_EXIT": "ADVANCE", "RETAIN": "CLOSE"},
}
