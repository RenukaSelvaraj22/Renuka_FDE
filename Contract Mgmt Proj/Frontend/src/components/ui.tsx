import type { ReactNode } from "react";
import { humanize, urgency } from "../lib/format";

const STATUS_TONE: Record<string, string> = {
  ACTIVE: "green", COMPLETED: "green", APPROVED: "green", RENEW: "green", APPROVE: "green",
  IN_PROGRESS: "blue", IN_REVIEW: "blue", RENEWAL_IN_PROGRESS: "blue",
  PENDING: "grey", SKIPPED: "grey", DRAFT: "grey",
  CHANGES_REQUESTED: "amber", RENEGOTIATE: "amber", REVISE: "amber", EXIT_IN_PROGRESS: "amber",
  EXPIRED: "red", TERMINATED: "red", REJECTED: "red", REJECT: "red", EXIT: "red", HIGH: "red", MEDIUM: "amber",
};

export function Badge({ value, tone }: { value: string; tone?: string }) {
  return <span className={`badge badge-${tone ?? STATUS_TONE[value] ?? "grey"}`}>{humanize(value)}</span>;
}

export function DaysChip({ days }: { days: number | null }) {
  if (days == null) return <span className="muted">—</span>;
  const label = days < 0 ? `${-days}d overdue` : `${days} days`;
  return <span className={`chip chip-${days < 0 ? "critical" : urgency(days)}`}>{label}</span>;
}

export function Card({ title, actions, children }: { title?: ReactNode; actions?: ReactNode; children: ReactNode }) {
  return (
    <section className="card">
      {(title || actions) && (
        <header className="card-header">
          <h3>{title}</h3>
          <div className="card-actions">{actions}</div>
        </header>
      )}
      {children}
    </section>
  );
}

export function Loading() {
  return <div className="loading">Loading…</div>;
}

export function ErrorBox({ message }: { message: string }) {
  return <div className="error-box" role="alert">{message}</div>;
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="empty">{children}</div>;
}
