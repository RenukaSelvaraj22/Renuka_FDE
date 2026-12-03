"""End-to-end: alert -> due soon -> initiate renewal -> iterative reviews -> human gate -> signature -> new term."""
from datetime import date, timedelta

from app.db.seed import TODAY


def _contract_id(client, h, ref):
    return next(c["id"] for c in client.get("/api/contracts", headers=h).json() if c["reference"] == ref)


def _stage(wf, code):
    return next(s for s in wf["stages"] if s["code"] == code)


def test_dashboard_buckets_and_access(client, as_user):
    s = client.get("/api/dashboard/summary", headers=as_user("priya")).json()
    assert s["due_soon"]["within_30"] == 3 and s["due_soon"]["within_60"] == 3 and s["due_soon"]["within_90"] == 3
    assert s["at_risk"] >= 3 and s["high_risk"] >= 1

    # RESTRICTED SOC contract is hidden from Finance, visible to its owner and Procurement
    refs = lambda who: {c["reference"] for c in client.get("/api/contracts", headers=as_user(who)).json()}  # noqa: E731
    assert "CON-2023-0178" not in refs("fiona")
    assert "CON-2023-0178" in refs("jordan") and "CON-2023-0178" in refs("priya")
    # Business owners only see their own contracts
    assert all(c["business_owner"]["email"].startswith("alex") for c in client.get("/api/contracts", headers=as_user("alex")).json())


def test_unauthenticated_rejected(client):
    assert client.get("/api/contracts").status_code == 401


def test_full_renewal_journey(client, as_user):
    priya, alex, fiona, liam = as_user("priya"), as_user("alex"), as_user("fiona"), as_user("liam")
    cid = _contract_id(client, priya, "CON-2022-0087")  # 26 days left, Alex owns it
    old_expiry = date.fromisoformat(client.get(f"/api/contracts/{cid}", headers=priya).json()["expiry_date"])

    due = client.get("/api/existing-contracts/renewals/due", headers=priya).json()
    assert any(c["id"] == cid and c["renewal_bucket"] == 30 for c in due)

    # Finance cannot initiate; Procurement can
    assert client.post(f"/api/existing-contracts/{cid}/renewal", headers=fiona).status_code == 403
    r = client.post(f"/api/existing-contracts/{cid}/renewal", headers=priya)
    assert r.status_code == 201, r.text
    wf = r.json()
    wid = wf["id"]
    assert client.post(f"/api/existing-contracts/{cid}/renewal", headers=priya).status_code == 409  # no duplicates

    # Every stage has an owner role and SLA due date; gate is planned
    assert all(s["due_date"] for s in wf["stages"])
    complete = lambda h, code, outcome="COMPLETED", comments=None: client.post(  # noqa: E731
        f"/api/workflows/stages/{_stage(wf, code)['id']}/complete", headers=h,
        json={"outcome": outcome, "comments": comments})

    # Only the contract's business owner may complete intake (Jordan can't even see Alex's contract -> 404)
    assert complete(as_user("jordan"), "RENEWAL_INTAKE").status_code == 404
    wf = complete(alex, "RENEWAL_INTAKE", comments="Still needed").json()
    wf = complete(priya, "PROC_DRAFT", comments="Draft v4 prepared").json()

    # Initiator cannot review (self-approval disabled) even if they held the role -> check via blocked reason
    # Legal requests changes -> back to drafting, iteration 2
    r = complete(liam, "LEGAL_REVIEW", "CHANGES_REQUESTED")
    assert r.status_code == 422  # comments required
    wf = complete(liam, "LEGAL_REVIEW", "CHANGES_REQUESTED", "Add data-return clause").json()
    assert wf["iteration"] == 2 and _stage(wf, "PROC_DRAFT")["status"] == "IN_PROGRESS"

    # Liam uploads the redline himself -> he is now blocked from reviewing his own version
    up =client.post(f"/api/contracts/{cid}/documents", headers=liam, files={"file": ("CON-2022-0087_redline.pdf", b"%PDF-1.4 test", "application/pdf")},
                     data={"kind": "REDLINE", "change_summary": "Data-return clause"})
    assert up.status_code == 200, up.text
    assert up.json()["version_no"] == 4 and up.json()["is_current"]

    wf = complete(priya, "PROC_DRAFT", comments="Accepted legal redline").json()
    legal = _stage(wf, "LEGAL_REVIEW")
    assert legal["status"] == "IN_PROGRESS"
    blocked = client.get(f"/api/workflows/{wid}", headers=liam).json()
    assert "authored" in (_stage(blocked, "LEGAL_REVIEW")["blocked_reason"] or "")
    assert complete(liam, "LEGAL_REVIEW", "APPROVED").status_code == 403

    # Procurement uploads clean version; now reviewers can approve
    client.post(f"/api/contracts/{cid}/documents", headers=priya, files={"file": ("v5.pdf", b"%PDF-1.4 clean", "application/pdf")},
                data={"kind": "DRAFT", "change_summary": "Clean version"})
    for who, code in [("fiona", "COMMERCIAL_REVIEW"), ("liam", "LEGAL_REVIEW"), ("chloe", "COMPLIANCE_REVIEW"),
                      ("sam", "CYBER_REVIEW"), ("ian", "IT_REVIEW")]:
        r = complete(as_user(who), code, "APPROVED", "OK")
        assert r.status_code == 200, (code, r.text)
        wf = r.json()
    wf = complete(priya, "COLLAB_REVIEW", comments="Teams session held").json()
    assert _stage(wf, "DECISION_GATE")["status"] == "IN_PROGRESS"

    # Gate: business owner and reviewers can't decide; Tom (approver) can since he did not initiate
    decide = lambda h, d, rationale="Value for money confirmed", m=None: client.post(  # noqa: E731
        f"/api/approvals/workflows/{wid}/decision", headers=h,
        json={"decision": d, "rationale": rationale, "new_term_months": m})
    assert decide(alex, "RENEW").status_code == 403
    assert decide(as_user("tom"), "RENEW", "short").status_code == 422
    r = decide(as_user("tom"), "RENEW", m=24)
    assert r.status_code == 200, r.text
    wf = r.json()
    assert _stage(wf, "SIGNATURE")["status"] == "IN_PROGRESS"

    # Signature requires an EXECUTED version
    assert complete(priya, "SIGNATURE").status_code == 409
    client.post(f"/api/contracts/{cid}/documents", headers=priya, files={"file": ("signed.pdf", b"%PDF-1.4 signed", "application/pdf")},
                data={"kind": "EXECUTED", "change_summary": "Countersigned renewal"})
    wf = complete(priya, "SIGNATURE").json()
    wf = complete(priya, "ACTIVATE").json()
    assert wf["status"] == "COMPLETED" and wf["decision"] == "RENEW"

    c = client.get(f"/api/contracts/{cid}", headers=priya).json()
    assert c["status"] == "ACTIVE"
    assert date.fromisoformat(c["start_date"]) == old_expiry + timedelta(days=1)
    assert date.fromisoformat(c["expiry_date"]) > old_expiry + timedelta(days=700)
    assert sum(d["is_current"] for d in c["documents"]) == 1

    actions = [a["action"] for a in client.get(f"/api/audit?contract_id={cid}", headers=priya).json()]
    for expected in ("workflow.started", "workflow.sent_back", "gate.decided", "document.version_added", "workflow.closed"):
        assert expected in actions


def test_initiator_cannot_approve_own_gate_and_exit_spawns_termination(client, as_user):
    tom, diana = as_user("tom"), as_user("diana")
    wf = next(w for w in client.get("/api/workflows", headers=tom).json() if w["contract_reference"] == "CON-2024-0031")
    detail = client.get(f"/api/workflows/{wf['id']}", headers=tom).json()
    gate = _stage(detail, "DECISION_GATE")
    assert not gate["can_act"] and "initiated" in gate["blocked_reason"]

    r = client.post(f"/api/approvals/workflows/{wf['id']}/decision", headers=diana,
                    json={"decision": "EXIT", "rationale": "Consolidating onto group BI platform"})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "COMPLETED"
    cid = detail["contract_id"]
    c = client.get(f"/api/contracts/{cid}", headers=diana).json()
    assert c["status"] == "EXIT_IN_PROGRESS" and c["active_workflow_type"] == "TERMINATION"


def test_audit_log_is_append_only():
    import pytest
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError

    from app.core.database import engine
    with pytest.raises(DBAPIError):
        with engine.begin() as conn:
            conn.execute(text("UPDATE audit_log SET action = 'tampered'"))


def test_rag_and_mcp_tools(client, as_user):
    h = as_user("liam")
    hits = client.post("/api/rag/search", headers=h, json={"query": "notice of non-renewal before expiry", "k": 3}).json()
    assert hits and all(hit["is_current_version"] for hit in hits)
    tools = {t["name"] for t in client.get("/api/mcp/tools", headers=h).json()}
    assert {"list_due_renewals", "get_contract", "search_contract_clauses"} <= tools
    r = client.post("/api/mcp/tools/get_contract", headers=as_user("fiona"), json={"arguments": {"reference": "CON-2023-0178"}})
    assert r.status_code == 404  # RESTRICTED contract invisible to Finance via MCP too
    assert TODAY  # seed dates are relative to today
