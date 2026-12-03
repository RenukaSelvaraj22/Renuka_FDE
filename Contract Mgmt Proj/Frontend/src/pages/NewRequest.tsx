import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";
import { Card, ErrorBox } from "../components/ui";
import { useAsync } from "../lib/useAsync";

export default function NewRequest() {
  const navigate = useNavigate();
  const suppliers = useAsync(() => api.suppliers(), []);
  const [err, setErr] = useState<string | null>(null);
  const [form, setForm] = useState({
    title: "", description: "", supplier_id: "", contract_type: "Services", estimated_annual_value: "",
    requested_start_date: "", term_months: "12", notice_period_days: "60", confidentiality: "INTERNAL", cost_centre: "",
  });
  const set = (k: keyof typeof form) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value });

  async function submit(e: FormEvent) {
    e.preventDefault();
    setErr(null);
    try {
      const wf = await api.submitNewContract({
        ...form,
        supplier_id: Number(form.supplier_id),
        estimated_annual_value: form.estimated_annual_value ? Number(form.estimated_annual_value) : null,
        requested_start_date: form.requested_start_date || null,
        term_months: Number(form.term_months),
        notice_period_days: Number(form.notice_period_days),
        cost_centre: form.cost_centre || null,
      });
      navigate(`/workflows/${wf.id}`);
    } catch (e2) { setErr((e2 as Error).message); }
  }

  return (
    <>
      <header className="page-header"><div><h1>New contract request</h1><p className="muted">Submitted requests route to Procurement, then Finance, Legal, Compliance, Cybersecurity and IT review before an approval gate.</p></div></header>
      <Card>
        <form className="form-grid" onSubmit={submit}>
          <label className="span-2">Title<input required minLength={5} value={form.title} onChange={set("title")} /></label>
          <label className="span-2">Business need & scope<textarea required minLength={10} rows={4} value={form.description} onChange={set("description")} /></label>
          <label>Supplier
            <select required value={form.supplier_id} onChange={set("supplier_id")}>
              <option value="">Select…</option>
              {suppliers.data?.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
          </label>
          <label>Contract type
            <select value={form.contract_type} onChange={set("contract_type")}>
              {["Services", "SaaS", "Licence", "Supply", "Consultancy", "Managed Service"].map((t) => <option key={t}>{t}</option>)}
            </select>
          </label>
          <label>Estimated annual value (GBP)<input type="number" min={0} value={form.estimated_annual_value} onChange={set("estimated_annual_value")} /></label>
          <label>Requested start date<input type="date" value={form.requested_start_date} onChange={set("requested_start_date")} /></label>
          <label>Term (months)<input type="number" min={1} max={120} value={form.term_months} onChange={set("term_months")} /></label>
          <label>Notice period (days)<input type="number" min={0} max={365} value={form.notice_period_days} onChange={set("notice_period_days")} /></label>
          <label>Confidentiality
            <select value={form.confidentiality} onChange={set("confidentiality")}>
              <option>INTERNAL</option><option>CONFIDENTIAL</option><option>RESTRICTED</option>
            </select>
          </label>
          <label>Cost centre<input value={form.cost_centre} onChange={set("cost_centre")} /></label>
          <div className="span-2"><button className="btn btn-primary" type="submit">Submit to Procurement</button></div>
          {err && <div className="span-2"><ErrorBox message={err} /></div>}
        </form>
      </Card>
    </>
  );
}
