import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { Badge, DaysChip, ErrorBox, Loading } from "../components/ui";
import { fmtDate, fmtMoney, humanize } from "../lib/format";
import { useAsync } from "../lib/useAsync";

export function Contracts() {
  const [q, setQ] = useState("");
  const { data, error, loading } = useAsync(() => api.contracts(q || undefined), [q]);

  return (
    <>
      <header className="page-header">
        <div><h1>All contracts</h1><p className="muted">Single source of truth — only contracts you are permitted to see.</p></div>
        <input className="search" placeholder="Search reference, title, supplier…" value={q} onChange={(e) => setQ(e.target.value)} />
      </header>
      {loading ? <Loading /> : error || !data ? <ErrorBox message={error ?? "Failed"} /> : (
        <div className="table-wrap">
          <table className="table">
            <thead><tr><th>Contract</th><th>Supplier</th><th>Owner</th><th>Status</th><th>Expiry</th><th>Time left</th><th>Value</th><th>Access</th></tr></thead>
            <tbody>
              {data.map((c) => (
                <tr key={c.id}>
                  <td><Link className="strong-link" to={`/contracts/${c.id}`}>{c.reference}</Link><div className="small muted">{c.title}</div></td>
                  <td>{c.supplier_name}</td><td>{c.business_owner.full_name}</td><td><Badge value={c.status} /></td>
                  <td>{fmtDate(c.expiry_date)}</td><td><DaysChip days={c.days_to_expiry} /></td>
                  <td>{fmtMoney(c.annual_value, c.currency)}</td><td className="small">{humanize(c.confidentiality)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}

export function Workflows() {
  const { data, error, loading } = useAsync(() => api.workflows(), []);
  return (
    <>
      <header className="page-header"><div><h1>Active workflows</h1><p className="muted">Every live journey, its current stage and risk flags.</p></div></header>
      {loading ? <Loading /> : error || !data ? <ErrorBox message={error ?? "Failed"} /> : (
        <div className="table-wrap">
          <table className="table">
            <thead><tr><th>Contract</th><th>Type</th><th>Current stage(s)</th><th>Iteration</th><th>Target</th><th>Risk</th><th></th></tr></thead>
            <tbody>
              {data.map((w) => (
                <tr key={w.id}>
                  <td><Link className="strong-link" to={`/contracts/${w.contract_id}`}>{w.contract_reference}</Link><div className="small muted">{w.contract_title}</div></td>
                  <td>{humanize(w.workflow_type)}</td><td>{w.current_stages.join(", ")}</td><td>{w.iteration}</td>
                  <td>{fmtDate(w.target_completion_date)}</td>
                  <td>{w.risk_flags.length ? <span className="small t-critical">{w.risk_flags[0]}</span> : <span className="small muted">On track</span>}</td>
                  <td><Link className="btn btn-ghost btn-sm" to={`/workflows/${w.id}`}>Open</Link></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
