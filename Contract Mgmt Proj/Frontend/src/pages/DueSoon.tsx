import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api/client";
import type { ContractListItem } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { Badge, DaysChip, Empty, ErrorBox, Loading } from "../components/ui";
import { fmtDate, fmtMoney } from "../lib/format";
import { useAsync } from "../lib/useAsync";

type Bucket = "all" | 30 | 60 | 90;
const TABS: { key: Bucket; label: string }[] = [
  { key: "all", label: "All (≤90 days)" },
  { key: 30, label: "≤ 30 days" },
  { key: 60, label: "31–60 days" },
  { key: 90, label: "61–90 days" },
];

export default function DueSoon() {
  const { user, hasRole } = useAuth();
  const navigate = useNavigate();
  const { data, error, loading } = useAsync(() => api.dueForRenewal(90), []);
  const [bucket, setBucket] = useState<Bucket>("all");
  const [busy, setBusy] = useState<number | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const canInitiate = (c: ContractListItem) =>
    c.status === "ACTIVE" && !c.active_workflow_id &&
    (hasRole("PROCUREMENT") || (hasRole("BUSINESS_OWNER") && c.business_owner.id === user?.id));

  async function initiate(c: ContractListItem) {
    if (!window.confirm(`Start the governed renewal workflow for ${c.reference} – ${c.title}?`)) return;
    setBusy(c.id);
    setActionError(null);
    try {
      const wf = await api.initiateRenewal(c.id);
      navigate(`/workflows/${wf.id}`);
    } catch (e) {
      setActionError((e as Error).message);
      setBusy(null);
    }
  }

  if (loading) return <Loading />;
  if (error || !data) return <ErrorBox message={error ?? "Failed to load"} />;
  const rows = bucket === "all" ? data : data.filter((c) => c.renewal_bucket === bucket);
  const count = (b: Bucket) => (b === "all" ? data.length : data.filter((c) => c.renewal_bucket === b).length);

  return (
    <>
      <header className="page-header">
        <div>
          <h1>Due soon</h1>
          <p className="muted">Contracts expiring within 90 days. Alerts fire automatically at 90, 60 and 30 days.</p>
        </div>
      </header>

      <div className="tabs">
        {TABS.map((t) => (
          <button key={t.key} className={`tab ${bucket === t.key ? "active" : ""}`} onClick={() => setBucket(t.key)}>
            {t.label} <span className="tab-count">{count(t.key)}</span>
          </button>
        ))}
      </div>
      {actionError && <ErrorBox message={actionError} />}

      {rows.length === 0 ? <Empty>No contracts in this window.</Empty> : (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Contract</th><th>Supplier</th><th>Business owner</th><th>Expiry</th><th>Time left</th>
                <th>Notice deadline</th><th>Annual value</th><th>Status</th><th></th>
              </tr>
            </thead>
            <tbody>
              {rows.map((c) => (
                <tr key={c.id}>
                  <td>
                    <Link to={`/contracts/${c.id}`} className="strong-link">{c.reference}</Link>
                    <div className="small muted">{c.title}</div>
                  </td>
                  <td>{c.supplier_name}</td>
                  <td>{c.business_owner.full_name}<div className="small muted">{c.business_owner.department}</div></td>
                  <td>{fmtDate(c.expiry_date)}</td>
                  <td><DaysChip days={c.days_to_expiry} /></td>
                  <td>
                    {fmtDate(c.notice_deadline)}
                    {c.days_to_notice_deadline != null && c.days_to_notice_deadline < 0 && <div className="small t-critical">passed</div>}
                  </td>
                  <td>{fmtMoney(c.annual_value, c.currency)}</td>
                  <td><Badge value={c.status} /></td>
                  <td className="actions-cell">
                    {c.active_workflow_id ? (
                      <Link className="btn btn-ghost btn-sm" to={`/workflows/${c.active_workflow_id}`}>View workflow</Link>
                    ) : (
                      <button className="btn btn-primary btn-sm" disabled={!canInitiate(c) || busy === c.id}
                        title={canInitiate(c) ? "" : "Only Procurement or this contract's business owner can initiate"}
                        onClick={() => initiate(c)}>
                        {busy === c.id ? "Starting…" : "Initiate renewal process"}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
