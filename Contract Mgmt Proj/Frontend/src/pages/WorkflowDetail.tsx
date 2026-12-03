import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client";
import type { Stage, WorkflowDetail as Detail } from "../api/types";
import { Badge, Card, ErrorBox, Loading } from "../components/ui";
import { fmtDate, fmtDateTime, humanize } from "../lib/format";
import { useAsync } from "../lib/useAsync";

const DECISION_HELP: Record<string, string> = {
  RENEW: "Proceed to exchange & formal signature of the renewal.",
  RENEGOTIATE: "Send back to Procurement for another drafting + review iteration.",
  EXIT: "Do not renew. Automatically starts the governed exit/termination workflow.",
  APPROVE: "Proceed to exchange & formal signature.",
  REVISE: "Send back to Procurement for revision.",
  REJECT: "Reject the request. The contract will not proceed.",
  APPROVE_EXIT: "Confirm exit and issue notice to the supplier.",
  RETAIN: "Retain the contract; cancel the exit.",
};

export default function WorkflowDetail() {
  const id = Number(useParams().id);
  const { data: wf, error, loading, setData } = useAsync(() => api.workflow(id), [id]);
  const [err, setErr] = useState<string | null>(null);

  if (loading) return <Loading />;
  if (error || !wf) return <ErrorBox message={error ?? "Not found"} />;

  const run = async (fn: () => Promise<Detail>) => {
    setErr(null);
    try { setData(await fn()); } catch (e) { setErr((e as Error).message); }
  };

  const sequences = [...new Set(wf.stages.map((s) => s.sequence))].sort((a, b) => a - b);
  const gate = wf.stages.find((s) => s.stage_type === "GATE");
  const gateLate = gate?.due_date && wf.notice_deadline && gate.due_date > wf.notice_deadline;

  return (
    <>
      <header className="page-header">
        <div>
          <div className="eyebrow"><Link to={`/contracts/${wf.contract_id}`}>{wf.contract_reference}</Link> · {wf.supplier_name}</div>
          <h1>{humanize(wf.workflow_type)} workflow — {wf.contract_title}</h1>
          <div className="header-badges">
            <Badge value={wf.status} />
            <Badge value={`ITERATION_${wf.iteration}`} tone="grey" />
            {wf.decision && <Badge value={wf.decision} />}
          </div>
        </div>
        <div className="header-actions">
          {wf.teams_channel_url && <a className="btn btn-ghost" href={wf.teams_channel_url} target="_blank" rel="noreferrer">Open Teams channel</a>}
        </div>
      </header>

      <div className="facts">
        <div className="fact"><span className="fact-label">Initiated by</span><span className="fact-value">{wf.initiated_by_name}</span><span className="fact-sub">{fmtDateTime(wf.started_at)}</span></div>
        <div className="fact"><span className="fact-label">Decision gate due</span><span className="fact-value">{fmtDate(gate?.due_date)}</span><span className="fact-sub">{gate ? humanize(gate.status) : ""}</span></div>
        <div className={`fact ${gateLate ? "fact-warn" : ""}`}><span className="fact-label">Supplier notice deadline</span><span className="fact-value">{fmtDate(wf.notice_deadline)}</span><span className="fact-sub">{gateLate ? "Gate planned AFTER notice deadline" : "Gate planned before deadline"}</span></div>
        <div className="fact"><span className="fact-label">Contract expiry</span><span className="fact-value">{fmtDate(wf.expiry_date)}</span><span className="fact-sub">Target completion {fmtDate(wf.target_completion_date)}</span></div>
      </div>

      {wf.risk_flags.length > 0 && (
        <div className="warn-box"><strong>Risk flags</strong><ul>{wf.risk_flags.map((f) => <li key={f}>{f}</li>)}</ul></div>
      )}
      {wf.reason && <p className="muted small">Reason: {wf.reason}</p>}
      {err && <ErrorBox message={err} />}

      <div className="pipeline">
        {sequences.map((seq) => {
          const stages = wf.stages.filter((s) => s.sequence === seq);
          return (
            <div key={seq} className="pipeline-step">
              <div className="pipeline-index">{seq}</div>
              <div className={`pipeline-stages ${stages.length > 1 ? "parallel" : ""}`}>
                {stages.length > 1 && <div className="parallel-label">Parallel specialist reviews</div>}
                {stages.map((s) => (
                  s.stage_type === "GATE"
                    ? <GatePanel key={s.id} wf={wf} stage={s} onDecide={(d, r, m) => run(() => api.decide(wf.id, d, r, m))} />
                    : <StageCard key={s.id} stage={s}
                        onClaim={() => run(() => api.claimStage(s.id))}
                        onComplete={(o, c) => run(() => api.completeStage(s.id, o, c))} />
                ))}
              </div>
            </div>
          );
        })}
      </div>

      {wf.decisions.length > 0 && (
        <Card title="Gate decision log">
          <ul className="timeline">
            {wf.decisions.map((d) => (
              <li key={d.id}><span className="tl-time">{fmtDateTime(d.decided_at)}</span>
                <span className="tl-body"><Badge value={d.decision} /> by <strong>{d.approver_name}</strong> (iteration {d.iteration}){d.new_term_months ? ` · new term ${d.new_term_months} months` : ""}<div className="small">{d.rationale}</div></span>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </>
  );
}

function StageCard({ stage: s, onClaim, onComplete }: {
  stage: Stage; onClaim: () => void; onComplete: (outcome: string, comments?: string) => void;
}) {
  const [comments, setComments] = useState("");
  const open = s.status === "IN_PROGRESS";
  const isReview = s.stage_type === "REVIEW";

  return (
    <div className={`stage stage-${s.status.toLowerCase()} ${s.overdue_days ? "stage-overdue" : ""}`}>
      <div className="stage-head">
        <strong>{s.name}</strong>
        <Badge value={s.status} />
      </div>
      <div className="stage-meta">
        <span>{humanize(s.assigned_role)}{s.assignee_name ? ` · ${s.assignee_name}` : ""}</span>
        <span>SLA {s.sla_days}d · due {fmtDate(s.due_date)}</span>
        {s.overdue_days > 0 && <span className="t-critical">{s.overdue_days}d overdue</span>}
      </div>
      {s.description && <p className="small muted">{s.description}</p>}
      {s.completed_by_name && (
        <p className="small"><b>{humanize(s.outcome)}</b> by {s.completed_by_name} · {fmtDateTime(s.completed_at)}</p>
      )}
      {s.comments && <blockquote className="small">{s.comments}</blockquote>}

      {open && s.blocked_reason && <div className="locked small">🔒 {s.blocked_reason}</div>}
      {open && s.can_act && (
        <div className="stage-actions">
          {!s.assignee_name && <button className="btn btn-ghost btn-sm" onClick={onClaim}>Claim ownership</button>}
          <textarea placeholder={isReview ? "Review comments (required to request changes)" : "Notes"} value={comments} onChange={(e) => setComments(e.target.value)} rows={2} />
          {isReview ? (
            <div className="btn-row">
              <button className="btn btn-primary btn-sm" onClick={() => onComplete("APPROVED", comments || undefined)}>Approve review</button>
              <button className="btn btn-warn btn-sm" onClick={() => onComplete("CHANGES_REQUESTED", comments)}>Request changes</button>
            </div>
          ) : (
            <button className="btn btn-primary btn-sm" onClick={() => onComplete("COMPLETED", comments || undefined)}>
              {s.stage_type === "SIGNATURE" ? "Confirm signed & uploaded" : "Mark complete"}
            </button>
          )}
        </div>
      )}
    </div>
  );
}

function GatePanel({ wf, stage: s, onDecide }: {
  wf: Detail; stage: Stage; onDecide: (decision: string, rationale: string, months?: number) => void;
}) {
  const [decision, setDecision] = useState<string>("");
  const [rationale, setRationale] = useState("");
  const [months, setMonths] = useState(24);
  const open = s.status === "IN_PROGRESS";

  return (
    <div className={`stage gate stage-${s.status.toLowerCase()} ${s.overdue_days ? "stage-overdue" : ""}`}>
      <div className="stage-head">
        <strong>⛩ {s.name}</strong>
        <Badge value={s.status} />
      </div>
      <div className="stage-meta">
        <span>Human decision · {humanize(s.assigned_role)}</span>
        <span>due {fmtDate(s.due_date)}</span>
        {s.overdue_days > 0 && <span className="t-critical">{s.overdue_days}d overdue</span>}
      </div>
      {s.outcome && !open && <p className="small"><b>{humanize(s.outcome)}</b>{s.completed_by_name ? ` by ${s.completed_by_name}` : ""}</p>}
      {open && s.blocked_reason && <div className="locked small">🔒 {s.blocked_reason}</div>}
      {open && s.can_act && (
        <div className="gate-form">
          <div className="decision-options">
            {wf.gate_options.map((o) => (
              <label key={o} className={`decision ${decision === o ? "selected" : ""}`}>
                <input type="radio" name="decision" value={o} checked={decision === o} onChange={() => setDecision(o)} />
                <strong>{humanize(o)}</strong>
                <small>{DECISION_HELP[o]}</small>
              </label>
            ))}
          </div>
          {decision === "RENEW" && (
            <label className="inline">New term (months)
              <input type="number" min={1} max={120} value={months} onChange={(e) => setMonths(Number(e.target.value))} />
            </label>
          )}
          <textarea rows={3} placeholder="Decision rationale (required, recorded in the audit trail)" value={rationale} onChange={(e) => setRationale(e.target.value)} />
          <button className="btn btn-primary" disabled={!decision || rationale.trim().length < 10}
            onClick={() => onDecide(decision, rationale, decision === "RENEW" ? months : undefined)}>
            Record decision
          </button>
        </div>
      )}
    </div>
  );
}
