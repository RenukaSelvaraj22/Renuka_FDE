import { Link } from "react-router-dom";
import { api } from "../api/client";
import { Badge, DaysChip, Empty, ErrorBox, Loading } from "../components/ui";
import { fmtDate } from "../lib/format";
import { useAsync } from "../lib/useAsync";

export default function AtRisk() {
  const { data, error, loading } = useAsync(() => api.atRisk(), []);
  if (loading) return <Loading />;
  if (error || !data) return <ErrorBox message={error ?? "Failed to load"} />;

  return (
    <>
      <header className="page-header">
        <div>
          <h1>At risk</h1>
          <p className="muted">Missed or imminent notice deadlines, overdue stages, and decision gates planned too late.</p>
        </div>
      </header>
      {data.length === 0 ? <Empty>No risks detected.</Empty> : (
        <div className="risk-list">
          {data.map((r) => (
            <article key={r.contract_id} className={`risk risk-${r.severity.toLowerCase()}`}>
              <div className="risk-main">
                <div className="risk-title">
                  <Badge value={r.severity} />
                  <Link to={`/contracts/${r.contract_id}`} className="strong-link">{r.contract_reference}</Link>
                  <span>{r.contract_title}</span>
                </div>
                <div className="small muted">{r.supplier_name} · Owner: {r.business_owner_name} · Expires {fmtDate(r.expiry_date)} · Notice by {fmtDate(r.notice_deadline)}</div>
                <ul className="reasons">{r.reasons.map((x) => <li key={x}>{x}</li>)}</ul>
              </div>
              <div className="risk-side">
                <DaysChip days={r.days_to_expiry} />
                {r.workflow_id
                  ? <Link className="btn btn-ghost btn-sm" to={`/workflows/${r.workflow_id}`}>Open workflow</Link>
                  : <Link className="btn btn-primary btn-sm" to={`/contracts/${r.contract_id}`}>Open record</Link>}
              </div>
            </article>
          ))}
        </div>
      )}
    </>
  );
}
