import { Link, useNavigate } from "react-router-dom";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { Badge, Card, DaysChip, Empty, ErrorBox, Loading } from "../components/ui";
import { fmtDate } from "../lib/format";
import { useAsync } from "../lib/useAsync";

export default function Home() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const summary = useAsync(() => api.dashboard(), []);
  const tasks = useAsync(() => api.awaitingAction(), []);
  const risks = useAsync(() => api.atRisk(), []);
  const alerts = useAsync(() => api.alerts(), []);

  if (summary.loading) return <Loading />;
  if (summary.error || !summary.data) return <ErrorBox message={summary.error ?? "Failed to load"} />;
  const s = summary.data;

  return (
    <>
      <header className="page-header">
        <div>
          <h1>Welcome back, {user?.full_name.split(" ")[0]}</h1>
          <p className="muted">Here is what needs attention across the contracts you can see.</p>
        </div>
      </header>

      <div className="kpi-row">
        <button className="kpi kpi-due" onClick={() => navigate("/due-soon")}>
          <span className="kpi-label">Due soon</span>
          <span className="kpi-value">{s.due_soon.total}</span>
          <span className="kpi-sub">
            <b className="t-critical">{s.due_soon.within_30}</b> ≤30d · <b className="t-warning">{s.due_soon.within_60}</b> ≤60d ·{" "}
            <b className="t-notice">{s.due_soon.within_90}</b> ≤90d
          </span>
          <span className="kpi-foot">{s.due_soon.not_started} with no renewal started →</span>
        </button>
        <button className="kpi kpi-action" onClick={() => navigate("/awaiting-action")}>
          <span className="kpi-label">Awaiting action</span>
          <span className="kpi-value">{s.awaiting_action}</span>
          <span className="kpi-sub">Stages you own right now</span>
          <span className="kpi-foot">Open my queue →</span>
        </button>
        <button className="kpi kpi-risk" onClick={() => navigate("/at-risk")}>
          <span className="kpi-label">At risk</span>
          <span className="kpi-value">{s.at_risk}</span>
          <span className="kpi-sub"><b className="t-critical">{s.high_risk}</b> high severity</span>
          <span className="kpi-foot">Review risks →</span>
        </button>
      </div>

      <div className="grid-2">
        <Card title="My next actions" actions={<Link to="/awaiting-action">View all</Link>}>
          {tasks.loading ? <Loading /> : !tasks.data?.length ? <Empty>Nothing waiting on you.</Empty> : (
            <ul className="list">
              {tasks.data.slice(0, 6).map((t) => (
                <li key={t.stage_id}>
                  <Link to={`/workflows/${t.workflow_id}`}>
                    <strong>{t.stage_name}</strong>
                    <span className="muted"> · {t.contract_reference} {t.contract_title}</span>
                  </Link>
                  <span className="list-meta">
                    {t.overdue_days > 0 ? <span className="chip chip-critical">{t.overdue_days}d overdue</span> : <span className="muted">due {fmtDate(t.due_date)}</span>}
                    {!t.can_act && <span className="chip chip-locked" title={t.blocked_reason ?? ""}>locked</span>}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card title="Top risks" actions={<Link to="/at-risk">View all</Link>}>
          {risks.loading ? <Loading /> : !risks.data?.length ? <Empty>No risks detected.</Empty> : (
            <ul className="list">
              {risks.data.slice(0, 6).map((r) => (
                <li key={r.contract_id}>
                  <Link to={`/contracts/${r.contract_id}`}>
                    <strong>{r.contract_reference}</strong> <span className="muted">{r.contract_title}</span>
                    <div className="small">{r.reasons[0]}</div>
                  </Link>
                  <span className="list-meta"><Badge value={r.severity} /><DaysChip days={r.days_to_expiry} /></span>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      {!!alerts.data?.length && (
        <Card title={`Renewal alerts (${alerts.data.length} unread)`}>
          <ul className="list">
            {alerts.data.slice(0, 8).map((a) => (
              <li key={a.id}>
                <Link to={`/contracts/${a.contract_id}`}>
                  <span className={`chip chip-${a.threshold_days === 30 ? "critical" : a.threshold_days === 60 ? "warning" : "notice"}`}>{a.threshold_days}-day</span>{" "}
                  {a.message}
                </Link>
                <button className="btn btn-ghost btn-sm" onClick={() => api.ackAlert(a.id).then(alerts.reload)}>Acknowledge</button>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </>
  );
}
