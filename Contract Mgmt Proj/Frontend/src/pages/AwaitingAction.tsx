import { Link } from "react-router-dom";
import { api } from "../api/client";
import { Badge, Empty, ErrorBox, Loading } from "../components/ui";
import { fmtDate, humanize } from "../lib/format";
import { useAsync } from "../lib/useAsync";

export default function AwaitingAction() {
  const { data, error, loading } = useAsync(() => api.awaitingAction(), []);
  if (loading) return <Loading />;
  if (error || !data) return <ErrorBox message={error ?? "Failed to load"} />;

  return (
    <>
      <header className="page-header">
        <div>
          <h1>Awaiting action</h1>
          <p className="muted">Open workflow stages assigned to your role(s). Locked items are blocked by segregation-of-duties rules.</p>
        </div>
      </header>
      {data.length === 0 ? <Empty>Nothing is waiting on you.</Empty> : (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr><th>Stage</th><th>Contract</th><th>Workflow</th><th>Role</th><th>Due</th><th>State</th><th></th></tr>
            </thead>
            <tbody>
              {data.map((t) => (
                <tr key={t.stage_id} className={t.can_act ? "" : "row-locked"}>
                  <td><strong>{t.stage_name}</strong><div className="small muted">{humanize(t.stage_type)}</div></td>
                  <td><Link to={`/contracts/${t.contract_id}`}>{t.contract_reference}</Link><div className="small muted">{t.contract_title} · {t.supplier_name}</div></td>
                  <td>{humanize(t.workflow_type)}</td>
                  <td>{humanize(t.assigned_role)}</td>
                  <td>{fmtDate(t.due_date)}{t.overdue_days > 0 && <div className="small t-critical">{t.overdue_days}d overdue</div>}</td>
                  <td>{t.can_act ? <Badge value="IN_PROGRESS" /> : <span className="small t-locked">🔒 {t.blocked_reason}</span>}</td>
                  <td><Link className="btn btn-primary btn-sm" to={`/workflows/${t.workflow_id}`}>Open</Link></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
