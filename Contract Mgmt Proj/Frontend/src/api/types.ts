export interface User {
  id: number;
  email: string;
  full_name: string;
  department: string;
  job_title: string | null;
  roles: string[];
}

export interface UserRef {
  id: number;
  full_name: string;
  email: string;
  department: string;
}

export interface Supplier {
  id: number;
  name: string;
  erp_vendor_id: string | null;
  registration_no: string | null;
  category: string | null;
  contact_name: string | null;
  contact_email: string | null;
  contact_phone: string | null;
  address: string | null;
  risk_rating: string;
}

export interface ContractListItem {
  id: number;
  reference: string;
  title: string;
  contract_type: string;
  status: string;
  confidentiality: string;
  supplier_id: number;
  supplier_name: string;
  business_owner: UserRef;
  procurement_owner: UserRef | null;
  start_date: string | null;
  expiry_date: string | null;
  notice_period_days: number;
  notice_deadline: string | null;
  days_to_expiry: number | null;
  days_to_notice_deadline: number | null;
  renewal_bucket: 30 | 60 | 90 | null;
  annual_value: number | null;
  currency: string;
  auto_renew: boolean;
  active_workflow_id: number | null;
  active_workflow_type: string | null;
}

export interface Obligation {
  id: number;
  title: string;
  obligation_type: string;
  owner_party: string;
  due_date: string | null;
  recurrence: string | null;
  status: string;
}

export interface PurchaseOrder {
  po_number: string;
  amount: number;
  currency: string;
  status: string;
  raised_on: string;
  invoiced_to_date: number;
}

export interface DocumentVersion {
  id: number;
  version_no: number;
  kind: string;
  file_name: string;
  mime_type: string;
  size_bytes: number;
  sha256: string;
  change_summary: string | null;
  is_current: boolean;
  uploaded_by_name: string;
  uploaded_at: string;
}

export interface Alert {
  id: number;
  contract_id: number;
  threshold_days: number;
  expiry_date: string;
  channels: string;
  message: string;
  created_at: string;
  acknowledged_at: string | null;
}

export interface WorkflowSummary {
  id: number;
  contract_id: number;
  contract_reference: string;
  contract_title: string;
  supplier_name: string;
  workflow_type: string;
  status: string;
  iteration: number;
  decision: string | null;
  initiated_by_name: string;
  started_at: string;
  target_completion_date: string | null;
  current_stages: string[];
  risk_flags: string[];
}

export interface Stage {
  id: number;
  code: string;
  name: string;
  description: string | null;
  sequence: number;
  stage_type: "TASK" | "REVIEW" | "GATE" | "SIGNATURE";
  assigned_role: string;
  assignee_name: string | null;
  status: string;
  sla_days: number;
  due_date: string | null;
  started_at: string | null;
  completed_at: string | null;
  completed_by_name: string | null;
  outcome: string | null;
  comments: string | null;
  overdue_days: number;
  can_act: boolean;
  blocked_reason: string | null;
}

export interface Decision {
  id: number;
  approver_name: string;
  decision: string;
  rationale: string;
  new_term_months: number | null;
  iteration: number;
  decided_at: string;
}

export interface WorkflowDetail extends WorkflowSummary {
  reason: string | null;
  teams_channel_url: string | null;
  notice_deadline: string | null;
  expiry_date: string | null;
  gate_options: string[];
  stages: Stage[];
  decisions: Decision[];
}

export interface ContractDetail extends ContractListItem {
  description: string | null;
  term_months: number | null;
  cost_centre: string | null;
  supplier: Supplier;
  obligations: Obligation[];
  purchase_orders: PurchaseOrder[];
  spend: { po_count: number; committed: number; invoiced: number };
  documents: DocumentVersion[];
  workflows: WorkflowSummary[];
  alerts: Alert[];
}

export interface TaskItem {
  stage_id: number;
  stage_name: string;
  stage_type: string;
  assigned_role: string;
  due_date: string | null;
  overdue_days: number;
  workflow_id: number;
  workflow_type: string;
  contract_id: number;
  contract_reference: string;
  contract_title: string;
  supplier_name: string;
  can_act: boolean;
  blocked_reason: string | null;
}

export interface RiskItem {
  contract_id: number;
  contract_reference: string;
  contract_title: string;
  supplier_name: string;
  business_owner_name: string;
  expiry_date: string | null;
  days_to_expiry: number | null;
  notice_deadline: string | null;
  workflow_id: number | null;
  severity: "HIGH" | "MEDIUM";
  reasons: string[];
}

export interface DashboardSummary {
  due_soon: { total: number; within_30: number; within_60: number; within_90: number; not_started: number };
  awaiting_action: number;
  at_risk: number;
  high_risk: number;
}

export interface AuditEntry {
  id: number;
  occurred_at: string;
  actor_id: number | null;
  actor_name: string | null;
  action: string;
  entity_type: string;
  entity_id: number | null;
  contract_id: number | null;
  details: Record<string, unknown>;
}
