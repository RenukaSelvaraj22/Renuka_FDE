import type {
  AuditEntry, ContractDetail, ContractListItem, DashboardSummary, RiskItem, Supplier, TaskItem, User,
  WorkflowDetail, WorkflowSummary, Alert,
} from "./types";

const TOKEN_KEY = "clm_token";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (t: string) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const token = tokenStore.get();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (init.body && !(init.body instanceof FormData)) headers.set("Content-Type", "application/json");

  const res = await fetch(`/api${path}`, { ...init, headers });
  if (res.status === 401) {
    tokenStore.clear();
    if (!path.startsWith("/auth/login")) window.location.assign("/login");
  }
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch { /* non-JSON error */ }
    throw new ApiError(res.status, detail);
  }
  return res.json() as Promise<T>;
}

const post = <T>(path: string, body?: unknown) =>
  request<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });

export const api = {
  login: (email: string, password: string) =>
    post<{ access_token: string; user: User }>("/auth/login", { email, password }),
  me: () => request<User>("/auth/me"),
  demoUsers: () => request<User[]>("/auth/demo-users"),

  dashboard: () => request<DashboardSummary>("/dashboard/summary"),
  awaitingAction: () => request<TaskItem[]>("/dashboard/awaiting-action"),
  atRisk: () => request<RiskItem[]>("/dashboard/at-risk"),

  dueForRenewal: (horizon = 90) => request<ContractListItem[]>(`/existing-contracts/renewals/due?horizon_days=${horizon}`),
  initiateRenewal: (contractId: number) => post<WorkflowDetail>(`/existing-contracts/${contractId}/renewal`),
  initiateTermination: (contractId: number, reason: string) =>
    post<WorkflowDetail>(`/existing-contracts/${contractId}/termination`, { reason }),

  contracts: (q?: string) => request<ContractListItem[]>(`/contracts${q ? `?q=${encodeURIComponent(q)}` : ""}`),
  contract: (id: number) => request<ContractDetail>(`/contracts/${id}`),
  suppliers: () => request<Supplier[]>("/suppliers"),
  submitNewContract: (body: unknown) => post<WorkflowDetail>("/new-contracts/requests", body),

  workflows: () => request<WorkflowSummary[]>("/workflows"),
  workflow: (id: number) => request<WorkflowDetail>(`/workflows/${id}`),
  claimStage: (stageId: number) => post<WorkflowDetail>(`/workflows/stages/${stageId}/claim`),
  completeStage: (stageId: number, outcome: string, comments?: string) =>
    post<WorkflowDetail>(`/workflows/stages/${stageId}/complete`, { outcome, comments }),
  decide: (workflowId: number, decision: string, rationale: string, new_term_months?: number) =>
    post<WorkflowDetail>(`/approvals/workflows/${workflowId}/decision`, { decision, rationale, new_term_months }),

  uploadVersion: (contractId: number, file: File, kind: string, changeSummary: string) => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("kind", kind);
    fd.append("change_summary", changeSummary);
    return request(`/contracts/${contractId}/documents`, { method: "POST", body: fd });
  },
  downloadVersion: async (versionId: number, fileName: string) => {
    const res = await fetch(`/api/documents/${versionId}/download`, {
      headers: { Authorization: `Bearer ${tokenStore.get()}` },
    });
    if (!res.ok) throw new ApiError(res.status, "Download failed");
    const url = URL.createObjectURL(await res.blob());
    const a = Object.assign(document.createElement("a"), { href: url, download: fileName });
    a.click();
    URL.revokeObjectURL(url);
  },

  audit: (contractId: number) => request<AuditEntry[]>(`/audit?contract_id=${contractId}&limit=100`),
  alerts: () => request<Alert[]>("/notifications/alerts?unacknowledged_only=true"),
  ackAlert: (id: number) => post<Alert>(`/notifications/alerts/${id}/ack`),
};
