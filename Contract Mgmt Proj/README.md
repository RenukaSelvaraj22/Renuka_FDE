# NorthSar Contract Hub (MVP)

Governed contract lifecycle for NorthSar Ltd — MVP scenario: **supplier contract renewal**.
Full design: [docs/SOLUTION_DESIGN.md](docs/SOLUTION_DESIGN.md).

| Layer | Tech |
|---|---|
| Frontend | React 18 + TypeScript (Vite) — `frontend/` |
| Business API | Python 3.12 + FastAPI, modular (`backend/app/modules/*`) |
| Data | PostgreSQL 17 + pgvector; synthetic versioned DOCX/PDF document store |

## Run it

```powershell
docker compose up -d --build
```

* App: http://localhost:5173 — pick a demo persona (all passwords `demo`)
* API docs: http://localhost:8000/docs
* Postgres: `localhost:5433` (user/pass/db `clm`)

The API seeds synthetic data on first start. Dates are relative to today, so the 90/60/30 views are always populated. To reset:

```powershell
docker compose exec api python -m app.db.seed --reset
```

## Tests

End-to-end journey tests (alert → initiate → iterate → gate → signature → new term; SoD; RBAC; audit immutability; RAG/MCP) run against a separate `clm_test` database:

```powershell
docker compose run --rm -v "${PWD}\backend:/app" api python -m pytest -q tests
```

## Demo personas

| Persona | Role(s) | Use it to show |
|---|---|---|
| Priya Shah | Procurement | Due soon list, initiate renewal, drafting, signature |
| Alex Morgan / Jordan Patel | Business owner | Renewal input, new contract request, sees only own contracts |
| Fiona / Liam / Chloe / Sam / Ian | Finance / Legal / Compliance / Cyber / IT | Parallel reviews, request changes |
| Tom Reed | Procurement + Approver | Self-approval blocked on a renewal he initiated |
| Diana Walsh | Approver (CPO) | Renew / Renegotiate / Exit gate |
| Audit Reader | Auditor | Read-only, org-wide audit; identity used by the MCP server |

## Native MCP server

```powershell
docker compose exec api python -m app.modules.mcp_tools.server
```

Read-only tools, run as `MCP_SERVICE_USER_EMAIL` (default: the auditor), every call audited.

## Windows note

If you run the frontend outside Docker and `vite build` fails with *"An Application Control policy has blocked this file"* (Rollup's native binary), use the `web` container as above, or ask IT to allow `@rollup/rollup-win32-x64-msvc`.
