import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api/client";
import type { ContractDetail as Detail } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { Badge, Card, DaysChip, Empty, ErrorBox, Loading } from "../components/ui";
import { fmtDate, fmtDateTime, fmtMoney, humanize } from "../lib/format";
import { useAsync } from "../lib/useAsync";

type Tab = "overview" | "documents" | "workflows" | "audit";

export default function ContractDetail() {
  const id = Number(useParams().id);
  const { user, hasRole } = useAuth();
  const navigate = useNavigate();
  const { data: c, error, loading, reload } = useAsync(() => api.contract(id), [id]);
  const [tab, setTab] = useState<Tab>("overview");
  const [actionError, setActionError] = useState<string | null>(null);

  if (loading) return <Loading />;
  if (error || !c) return <ErrorBox message={error ?? "Not found"} />;

  const canRenew = c.status === "ACTIVE" && !c.active_workflow_id &&
    (hasRole("PROCUREMENT") || (hasRole("BUSINESS_OWNER") && c.business_owner.id === user?.id));
  const canExit = c.status === "ACTIVE" && !c.active_workflow_id && hasRole("PROCUREMENT");

  async function startRenewal() {
    if (!window.confirm(`Start the governed renewal workflow for ${c!.reference}?`)) return;
    try { navigate(`/workflows/${(await api.initiateRenewal(c!.id)).id}`); }
    catch (e) { setActionError((e as Error).message); }
  }
  async function startExit() {
    const reason = window.prompt("Reason for exit / termination (min 10 characters):");
    if (!reason) return;
    try { navigate(`/workflows/${(await api.initiateTermination(c!.id, reason)).id}`); }
    catch (e) { setActionError((e as Error).message); }
  }

  return (
    <>
      <header className="page-header">
        <div>
          <div className="eyebrow">{c.reference} · {c.contract_type} · <Badge value={c.confidentiality} tone="grey" /></div>
          <h1>{c.title}</h1>
          <div className="header-badges"><Badge value={c.status} /><DaysChip days={c.days_to_expiry} />{c.auto_renew && <Badge value="AUTO_RENEW" tone="amber" />}</div>
        </div>
        <div className="header-actions">
          {c.active_workflow_id && <Link className="btn btn-ghost" to={`/workflows/${c.active_workflow_id}`}>Open active {humanize(c.active_workflow_type)} workflow</Link>}
          {canRenew && <button className="btn btn-primary" onClick={startRenewal}>Initiate renewal process</button>}
          {canExit && <button className="btn btn-danger-ghost" onClick={startExit}>Start exit</button>}
        </div>
      </header>
      {actionError && <ErrorBox message={actionError} />}

      <div className="facts">
        <Fact label="Business owner" value={c.business_owner.full_name} sub={c.business_owner.department} />
        <Fact label="Procurement owner" value={c.procurement_owner?.full_name ?? "Unassigned"} sub={c.procurement_owner?.email} />
        <Fact label="Supplier" value={c.supplier.name} sub={`ERP vendor ${c.supplier.erp_vendor_id ?? "—"} · risk ${c.supplier.risk_rating}`} />
        <Fact label="Supplier contact" value={c.supplier.contact_name ?? "—"} sub={c.supplier.contact_email ?? undefined} />
        <Fact label="Term" value={`${fmtDate(c.start_date)} → ${fmtDate(c.expiry_date)}`} sub={c.term_months ? `${c.term_months} months` : undefined} />
        <Fact label="Notice deadline" value={fmtDate(c.notice_deadline)} sub={`${c.notice_period_days} days' notice${c.days_to_notice_deadline != null && c.days_to_notice_deadline < 0 ? " · PASSED" : ""}`} warn={c.days_to_notice_deadline != null && c.days_to_notice_deadline < 0} />
        <Fact label="Annual value" value={fmtMoney(c.annual_value, c.currency)} sub={c.cost_centre ?? undefined} />
        <Fact label="ERP spend" value={fmtMoney(c.spend.invoiced, c.currency)} sub={`of ${fmtMoney(c.spend.committed, c.currency)} on ${c.spend.po_count} PO(s)`} />
      </div>

      <div className="tabs">
        {(["overview", "documents", "workflows", "audit"] as Tab[]).map((t) => (
          <button key={t} className={`tab ${tab === t ? "active" : ""}`} onClick={() => setTab(t)}>
            {humanize(t)}{t === "documents" && <span className="tab-count">{c.documents.length}</span>}
          </button>
        ))}
      </div>

      {tab === "overview" && <Overview c={c} />}
      {tab === "documents" && <Documents c={c} onChange={reload} />}
      {tab === "workflows" && <Workflows c={c} />}
      {tab === "audit" && <Audit contractId={c.id} />}
    </>
  );
}

function Fact({ label, value, sub, warn }: { label: string; value: string; sub?: string; warn?: boolean }) {
  return (
    <div className={`fact ${warn ? "fact-warn" : ""}`}>
      <span className="fact-label">{label}</span>
      <span className="fact-value">{value}</span>
      {sub && <span className="fact-sub">{sub}</span>}
    </div>
  );
}

function Overview({ c }: { c: Detail }) {
  return (
    <div className="grid-2">
      <Card title="Obligations & key dates">
        {c.obligations.length === 0 ? <Empty>No obligations captured.</Empty> : (
          <table className="table table-compact">
            <thead><tr><th>Obligation</th><th>Party</th><th>Due</th><th>Recurs</th><th>Status</th></tr></thead>
            <tbody>
              {c.obligations.map((o) => (
                <tr key={o.id}><td>{o.title}<div className="small muted">{humanize(o.obligation_type)}</div></td>
                  <td>{humanize(o.owner_party)}</td><td>{fmtDate(o.due_date)}</td><td>{humanize(o.recurrence)}</td><td><Badge value={o.status} tone="grey" /></td></tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
      <Card title="ERP purchase orders">
        {c.purchase_orders.length === 0 ? <Empty>No POs linked.</Empty> : (
          <table className="table table-compact">
            <thead><tr><th>PO</th><th>Raised</th><th>Amount</th><th>Invoiced</th><th>Status</th></tr></thead>
            <tbody>
              {c.purchase_orders.map((p) => (
                <tr key={p.po_number}><td>{p.po_number}</td><td>{fmtDate(p.raised_on)}</td><td>{fmtMoney(p.amount, p.currency)}</td>
                  <td>{fmtMoney(p.invoiced_to_date, p.currency)}</td><td>{humanize(p.status)}</td></tr>
              ))}
            </tbody>
          </table>
        )}
        {c.description && <p className="small muted" style={{ marginTop: 12 }}>{c.description}</p>}
      </Card>
      {c.alerts.length > 0 && (
        <Card title="Renewal alerts sent to business owner">
          <ul className="list">{c.alerts.map((a) => <li key={a.id}><span>{a.threshold_days}-day alert · {fmtDateTime(a.created_at)}</span><span className="small muted">{a.channels}</span></li>)}</ul>
        </Card>
      )}
    </div>
  );
}

function Documents({ c, onChange }: { c: Detail; onChange: () => void }) {
  const { hasRole } = useAuth();
  const [file, setFile] = useState<File | null>(null);
  const [kind, setKind] = useState("DRAFT");
  const [summary, setSummary] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const canUpload = hasRole("PROCUREMENT", "LEGAL");

  async function upload() {
    if (!file) return;
    setErr(null);
    try {
      await api.uploadVersion(c.id, file, kind, summary);
      setFile(null); setSummary("");
      onChange();
    } catch (e) { setErr((e as Error).message); }
  }

  return (
    <Card title="Version history" actions={<span className="small muted">Exactly one version is “current”; earlier versions are immutable.</span>}>
      <table className="table">
        <thead><tr><th>Version</th><th>Type</th><th>File</th><th>Change summary</th><th>Uploaded</th><th>SHA-256</th><th></th></tr></thead>
        <tbody>
          {c.documents.map((d) => (
            <tr key={d.id} className={d.is_current ? "row-current" : ""}>
              <td><strong>v{d.version_no}</strong> {d.is_current && <Badge value="CURRENT" tone="green" />}</td>
              <td><Badge value={d.kind} tone={d.kind === "EXECUTED" ? "green" : "grey"} /></td>
              <td>{d.file_name}<div className="small muted">{(d.size_bytes / 1024).toFixed(0)} KB</div></td>
              <td>{d.change_summary}</td>
              <td>{d.uploaded_by_name}<div className="small muted">{fmtDateTime(d.uploaded_at)}</div></td>
              <td><code className="small">{d.sha256.slice(0, 12)}…</code></td>
              <td><button className="btn btn-ghost btn-sm" onClick={() => api.downloadVersion(d.id, d.file_name)}>Download</button></td>
            </tr>
          ))}
        </tbody>
      </table>
      {canUpload && (
        <div className="upload-row">
          <input type="file" accept=".docx,.pdf" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
          <select value={kind} onChange={(e) => setKind(e.target.value)}>
            <option value="DRAFT">Draft</option><option value="REDLINE">Redline</option>
            {hasRole("PROCUREMENT") && <option value="EXECUTED">Executed (signed)</option>}
            {hasRole("PROCUREMENT") && <option value="NOTICE">Notice</option>}
          </select>
          <input placeholder="What changed?" value={summary} onChange={(e) => setSummary(e.target.value)} />
          <button className="btn btn-primary" disabled={!file} onClick={upload}>Upload new version</button>
        </div>
      )}
      {err && <ErrorBox message={err} />}
    </Card>
  );
}

function Workflows({ c }: { c: Detail }) {
  if (!c.workflows.length) return <Empty>No workflows yet.</Empty>;
  return (
    <div className="table-wrap">
      <table className="table">
        <thead><tr><th>Workflow</th><th>Status</th><th>Current stage</th><th>Initiated</th><th>Target</th><th>Decision</th><th></th></tr></thead>
        <tbody>
          {c.workflows.map((w) => (
            <tr key={w.id}>
              <td>{humanize(w.workflow_type)}<div className="small muted">iteration {w.iteration}</div></td>
              <td><Badge value={w.status} /></td>
              <td>{w.current_stages.join(", ") || "—"}</td>
              <td>{w.initiated_by_name}<div className="small muted">{fmtDateTime(w.started_at)}</div></td>
              <td>{fmtDate(w.target_completion_date)}</td>
              <td>{w.decision ? <Badge value={w.decision} /> : "—"}</td>
              <td><Link className="btn btn-ghost btn-sm" to={`/workflows/${w.id}`}>Open</Link></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Audit({ contractId }: { contractId: number }) {
  const { data, loading, error } = useAsync(() => api.audit(contractId), [contractId]);
  if (loading) return <Loading />;
  if (error || !data) return <ErrorBox message={error ?? "Failed"} />;
  return (
    <Card title="Audit trail" actions={<span className="small muted">Append-only; enforced by a database trigger.</span>}>
      <ul className="timeline">
        {data.map((a) => (
          <li key={a.id}>
            <span className="tl-time">{fmtDateTime(a.occurred_at)}</span>
            <span className="tl-body"><strong>{a.actor_name ?? "System"}</strong> · <code>{a.action}</code>
              {Object.keys(a.details).length > 0 && <span className="small muted"> {summarise(a.details)}</span>}
            </span>
          </li>
        ))}
      </ul>
    </Card>
  );
}

function summarise(d: Record<string, unknown>) {
  return Object.entries(d)
    .filter(([, v]) => v !== null && v !== undefined && typeof v !== "object")
    .slice(0, 4).map(([k, v]) => `${k}: ${String(v).slice(0, 80)}`).join(" · ");
}
