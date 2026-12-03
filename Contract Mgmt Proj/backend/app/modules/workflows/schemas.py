from datetime import date, datetime

from pydantic import BaseModel


class StageOut(BaseModel):
    id: int
    code: str
    name: str
    description: str | None
    sequence: int
    stage_type: str
    assigned_role: str
    assignee_name: str | None
    status: str
    sla_days: int
    due_date: date | None
    started_at: datetime | None
    completed_at: datetime | None
    completed_by_name: str | None
    outcome: str | None
    comments: str | None
    overdue_days: int
    can_act: bool
    blocked_reason: str | None


class DecisionOut(BaseModel):
    id: int
    approver_name: str
    decision: str
    rationale: str
    new_term_months: int | None
    iteration: int
    decided_at: datetime


class WorkflowSummary(BaseModel):
    id: int
    contract_id: int
    contract_reference: str
    contract_title: str
    supplier_name: str
    workflow_type: str
    status: str
    iteration: int
    decision: str | None
    initiated_by_name: str
    started_at: datetime
    target_completion_date: date | None
    current_stages: list[str]
    risk_flags: list[str]


class WorkflowDetail(WorkflowSummary):
    reason: str | None
    teams_channel_url: str | None
    notice_deadline: date | None
    expiry_date: date | None
    gate_options: list[str]
    stages: list[StageOut]
    decisions: list[DecisionOut]


class CompleteStageRequest(BaseModel):
    outcome: str  # APPROVED | CHANGES_REQUESTED (reviews) or COMPLETED (tasks/signature)
    comments: str | None = None


class TaskItem(BaseModel):
    """An open stage, as shown in a user's 'Awaiting action' list."""
    stage_id: int
    stage_name: str
    stage_type: str
    assigned_role: str
    due_date: date | None
    overdue_days: int
    workflow_id: int
    workflow_type: str
    contract_id: int
    contract_reference: str
    contract_title: str
    supplier_name: str
    can_act: bool
    blocked_reason: str | None
