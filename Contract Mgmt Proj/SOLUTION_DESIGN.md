# NorthSar Contract Hub — Solution Design

**Status:** Draft v0.1 (MVP built) · **Author:** Forward Deployed Engineering · **Date:** 2 Dec 2026

---

## 1. Problem statement

Contract management at NorthSar Ltd has no single owner and no single system:

| Today | Consequence |
|---|---|
| Key dates tracked in Excel | Missed renewal/notice deadlines; auto-renewals on unfavourable terms |
| Reviews & approvals by Outlook email | No visibility of who holds the next action; approvals stall |
| Drafts and signed copies in SharePoint, no version discipline | "Which file is the latest?" — risk of signing or relying on the wrong version |
| Teams used to chase updates | Decisions and comments are scattered and not auditable |
| ERP holds POs/payments, disconnected from the contract | Spend can't be checked against contract value or term |

**Root cause:** the process is a set of tools, not a *governed journey*. Nothing enforces who owns a contract, what happens next, by when, and who may approve.

## 2. Goals and measures

| Goal | Measure (target after rollout) |
|---|---|
| No missed notice deadlines | 0 contracts passing notice deadline without a recorded decision |
| Clear ownership | 100 % of open stages have an accountable role/person and a due date |
| One source of truth | 100 % of live contracts have exactly one *current* version; executed copy on file |
| Faster, controlled approvals | Median renewal cycle ≤ 25 days; 0 self-approvals |
| Auditability | Every state change, upload, download and decision in an immutable log |

**Non-goals for the MVP:** e-signature integration, supplier portal, clause authoring/redlining inside the tool, full ERP write-back.

## 3. The governed journey (target operating model)

```mermaid
flowchart LR
  A[1. Business owner request] --> B[2. Procurement drafts]
  B --> C{{Parallel specialist reviews<br/>Commercial/Finance · Legal · Compliance · Cybersecurity · IT}}
  C -- changes requested --> B
  C --> D[Collaborative review in Teams<br/>with Business SMEs]
  D --> E{3. Human approval gate}
  E -- revise/renegotiate --> B
  E -- approve --> F[4. Exchange & formal signature]
  F --> G[5. Manage obligations & dates<br/>during validity]
  G -- 90/60/30-day alerts --> H{6. Renewal / exit gate<br/>human decision}
  H -- renew --> F
  H -- exit --> X[Termination workflow]
```

### Controls woven through every stage

| Control | How it is enforced |
|---|---|
| **Ownership + next action** | Each contract has a named *business owner* and *procurement owner*. Each workflow stage has an accountable role, an optional named assignee (claim), an SLA and a due date. "Awaiting action" shows each user exactly what they owe. |
| **Version + audit** | Documents are immutable numbered versions with SHA‑256; a partial unique index guarantees one *current* version per contract. Every transition writes to an append-only `audit_log` (UPDATE/DELETE blocked by DB trigger) in the same transaction. |
| **Access + permissions** | RBAC (10 roles) + record-level policy (owners, explicit grants, confidentiality: INTERNAL/CONFIDENTIAL/RESTRICTED). Lists, search, RAG and MCP tools all apply the same filter; hidden records return 404, not 403. |
| **Segregation of duties** | Self-approval disabled at every review and gate (rules below). |

### Segregation-of-duties rules (implemented)

| Stage type | Blocked when the user… |
|---|---|
| Review | initiated the workflow; **or** uploaded the document version currently under review |
| Gate | initiated the workflow; **or** is the requesting business owner; **or** completed any review stage in this workflow |
| Business-owner task | is not *this contract's* business owner |
| Any stage | lacks the stage's role, or the stage is claimed by someone else |

Platform `ADMIN` is deliberately **not** a workflow super-user.

### RACI (renewal)

| Activity | Business owner | Procurement | Finance | Legal | Compliance | Cyber | IT | Approver |
|---|---|---|---|---|---|---|---|---|
| Confirm need / performance | **R/A** | C | | | | | | |
| Market check & renewal draft | C | **R/A** | C | C | | | | |
| Specialist reviews | I | C | **R** | **R** | **R** | **R** | **R** | |
| Collaborative review (Teams) | C | **R/A** | C | C | C | C | C | I |
| Renewal decision | C | C | | | | | | **R/A** |
| Signature & record | I | **R/A** | I | C | | | | I |

## 4. MVP scope — Supplier contract renewal

Chosen because it is where the cost of the mess is most visible (missed notice windows, auto-renewals, last-minute approvals) and it exercises every control.

### 4.1 Alerting
A scheduled scan (daily; idempotent) raises alerts to the business owner and procurement owner when a live contract crosses **90, 60 and 30 days** to expiry. Alerts are keyed by `(contract, threshold, expiry_date, recipient)` so a renewed contract automatically re-arms for its new term, and a contract loaded late gets only the most urgent alert. Channels: in-app now; Teams/email via the notifier adapter.

### 4.2 Home screen
Three headline tiles, each a click-through:

* **Due soon** — count within 90 days, split ≤30 / 31–60 / 61–90, plus how many have no renewal started.
* **Awaiting action** — open stages the user can act on now.
* **At risk** — HIGH/MEDIUM items with reasons.

**Due soon list:** tabbed by bucket; each row links to the contract record (business owner, supplier details, expiry, notice deadline, value, status) and has **Initiate renewal process** (enabled for Procurement or that contract's business owner; replaced by *View workflow* once started).

### 4.3 Renewal workflow and timescales

| # | Stage | Role | SLA (days) | Type |
|---|---|---|---|---|
| 1 | Business owner renewal input | Business owner (of this contract) | 3 | Task |
| 2 | Procurement renewal position & draft | Procurement | 5 | Task |
| 3 | Commercial · Legal · Compliance · Cybersecurity · IT reviews | Each specialist role | 5 (parallel) | Review |
| 4 | Collaborative review (Teams) with Business SMEs | Procurement | 3 | Task |
| 5 | **Renewal decision gate (human)** | Approver | 3 | Gate |
| 6 | Exchange & formal signature | Procurement | 5 | Signature (requires EXECUTED version) |
| 7 | Update term, dates & obligations | Procurement | 2 | Task |

Planned time to gate = **19 days**; to completion = **26 days**. Due dates are planned at initiation and re-planned from today on every send-back. The engine compares the gate's due date with the **supplier notice deadline** (`expiry − notice period`) and raises a risk flag if the decision would land too late — which is exactly why alerts start at 90 days.

**Gate outcomes:** `RENEW` (with new term months → signature), `RENEGOTIATE` (back to stage 2, iteration +1), `EXIT` (closes renewal and auto-starts the termination workflow, initiated by the original procurement owner so the exit gate is still decided independently).

**Iteration:** any reviewer can *Request changes* (comment mandatory) → workflow returns to drafting, iteration increments, downstream stages reset, history preserved in audit.

### 4.4 At-risk rules
* Notice deadline passed (≤90 days to expiry) with no renewal/exit workflow — HIGH
* Notice deadline within 14 days and no workflow (HIGH if ≤7)
* ≤30 days to expiry and renewal not started — HIGH
* Any open stage past its due date
* Renewal gate planned after notice deadline — HIGH
* Past expiry but still marked live — HIGH

## 5. Architecture

```mermaid
flowchart TB
  subgraph Users
    U1[Browser: React + TypeScript SPA]
    U2[Teams: notifications / deep links]
    U3[AI agents via MCP]
  end
  subgraph API[Business API — Python FastAPI]
    M[main.py composition root]
    AUTH[auth / RBAC]; AUD[audit]; NC[new_contracts]; EC[existing_contracts<br/>renewal · termination]
    WF[workflows engine]; APR[approvals]; DOC[documents]; NOTI[notifications + scheduler]
    DASH[dashboard]; MCP[mcp_tools]; RAG[rag]
  end
  subgraph Data
    PG[(PostgreSQL 17<br/>+ pgvector)]
    DS[(Document store<br/>MVP: filesystem · Prod: SharePoint/Blob)]
  end
  subgraph Enterprise
    ERP[ERP — vendors, POs, invoices]
    SP[SharePoint]; TEAMS[MS Teams]; ENTRA[Entra ID SSO]
  end
  U1 -->|JWT / REST| M
  U3 -->|MCP stdio/HTTP| MCP
  M --> AUTH & AUD & NC & EC & WF & APR & DOC & NOTI & DASH & MCP & RAG
  API --> PG
  DOC --> DS
  NOTI --> TEAMS
  ERP -->|scheduled sync| PG
  DS -.migration.- SP
  AUTH -.prod.- ENTRA
```

### 5.1 Backend structure (as built)

```
backend/app
├── main.py                       # composition root: registers every module router + alert scheduler
├── core/                         # config, database, security (JWT, PBKDF2), date helpers
├── db/                           # init_db (pgvector ext, audit trigger), seed (synthetic data)
├── integrations/                 # erp.py (PO read model), teams.py (notifier)
└── modules/
    ├── auth/                     # users, roles, login, current-user & role guards
    ├── audit/                    # append-only audit log + query API
    ├── suppliers/                # supplier master (keyed to ERP vendor id)
    ├── contracts/                # contract registry, obligations, POs, access policy
    ├── new_contracts/            # business-owner request intake → NEW_CONTRACT workflow
    ├── existing_contracts/       # renewal_service, termination_service
    ├── workflows/                # templates, engine (SLA plan, iteration, SoD), presenter
    ├── approvals/                # human decision gates
    ├── documents/                # versioned store, upload/download, synthetic DOCX/PDF generator
    ├── notifications/            # 90/60/30 alerts, scheduler
    ├── dashboard/                # due soon / awaiting action / at risk
    ├── mcp_tools/                # tool registry, HTTP facade, native MCP server
    └── rag/                      # chunking, embeddings, pgvector retrieval, orchestrator stub
```

Each module owns its `models.py` / `service.py` / `router.py`; modules talk through services, never through another module's router.

### 5.2 Data model

```mermaid
erDiagram
  users ||--o{ contracts : "business/procurement owner"
  suppliers ||--o{ contracts : supplies
  contracts ||--o{ obligations : has
  contracts ||--o{ purchase_orders : "ERP mirror"
  contracts ||--o{ contract_access : grants
  contracts ||--o{ document_versions : versions
  document_versions ||--o{ document_chunks : "pgvector chunks"
  contracts ||--o{ workflow_instances : journeys
  workflow_instances ||--o{ workflow_stages : stages
  workflow_instances ||--o{ approval_decisions : "gate decisions"
  contracts ||--o{ alerts : "90/60/30"
  contracts ||--o{ audit_log : events
```

Key integrity rules in the database (not just the app):
* `uq_document_current` — one current version per contract (partial unique index).
* `uq_one_active_workflow` — one ACTIVE workflow per contract & type.
* `alerts` unique on `(contract_id, threshold_days, expiry_date, recipient_id)`.
* `audit_log` immutability trigger.
* HNSW cosine index on `document_chunks.embedding`.

### 5.3 API surface (prefix `/api`)

| Area | Endpoints |
|---|---|
| Auth | `POST /auth/login`, `GET /auth/me`, `GET /auth/demo-users` (demo only) |
| Dashboard | `GET /dashboard/summary`, `/dashboard/awaiting-action`, `/dashboard/at-risk` |
| Contracts | `GET /contracts`, `GET /contracts/{id}`, `GET /suppliers` |
| New contracts | `POST /new-contracts/requests` |
| Existing contracts | `GET /existing-contracts/renewals/due`, `POST /existing-contracts/{id}/renewal`, `POST /existing-contracts/{id}/termination` |
| Workflows | `GET /workflows`, `GET /workflows/{id}`, `POST /workflows/stages/{id}/claim`, `POST /workflows/stages/{id}/complete` |
| Approvals | `GET /approvals/pending`, `POST /approvals/workflows/{id}/decision` |
| Documents | `GET/POST /contracts/{id}/documents`, `GET /documents/{id}/download` |
| Notifications | `GET /notifications/alerts`, `POST /notifications/alerts/{id}/ack`, `POST /notifications/scan` |
| Audit | `GET /audit?contract_id=` |
| MCP | `GET /mcp/tools`, `POST /mcp/tools/{name}` |
| RAG | `POST /rag/search`, `POST /rag/ask`, `POST /rag/ingest/{version_id}` |

OpenAPI docs at `/docs`.

## 6. AI extension: MCP tools and RAG

**Principle:** AI assists, humans decide. Tools are read-only and run *as a user*, so they can never see more than that user can.

* **MCP tools (built):** `list_due_renewals`, `get_contract`, `get_contract_obligations`, `get_workflow_status`, `get_po_references`, `search_contract_clauses`. Exposed natively (`python -m app.modules.mcp_tools.server`) and over HTTP. Every call is audited.
* **RAG (foundation built):** DOCX/PDF text extraction → clause-aware chunking → embeddings → pgvector (HNSW, cosine). Retrieval is permission-filtered and defaults to *current versions only* (removing wrong-version risk from AI answers too). The MVP embedder is a deterministic hashing model so it runs offline; swap `get_embedder()` for a production model.
* **Next (orchestrator stub in `rag/orchestrator.py`):** renewal brief generation for the gate (term, spend vs value, performance, clause deltas between versions), obligation extraction from executed contracts into `obligations`, version-diff summaries for reviewers, Q&A with citations `[REF vN]`.

## 7. Security and compliance

* **Identity:** MVP uses local JWT; production uses Entra ID (OIDC) with group → role mapping, MFA via Conditional Access.
* **Authorisation:** server-side only; UI hides what it can't do but the API is the control.
* **Data:** TLS in transit; Postgres and blob encryption at rest; RESTRICTED contracts limited to Procurement/Legal/Approver/Audit + owners.
* **Audit:** append-only, transactional with the change; downloads and AI tool calls audited too. Retention aligned to contract retention policy (e.g. term + 7 years).
* **Files:** allow-list (.docx, .pdf), size limit, hash on ingest; production adds AV scanning and WORM/immutable storage for EXECUTED versions.
* **Secrets:** env/Key Vault; no secrets in code. Change the dev JWT secret.

## 8. Integrations

| System | MVP | Production |
|---|---|---|
| SharePoint | Synthetic filesystem store | Graph API: store versions in a governed library; CLM is the system of record for metadata/version state; SharePoint links read-only |
| Outlook | — | Notification emails with deep links; no approvals by email |
| Teams | Notifier stub + channel link per contract | Adaptive cards with *Open task* buttons; channel per active workflow; meeting link for collaborative review |
| ERP | `purchase_orders` read model | Scheduled sync of vendors/POs/invoices; contract ref on PO; spend vs value alerts |
| Excel tracker | — | One-off migration (below) then retired |

## 9. Migration from today's estate

1. **Inventory:** import the Excel tracker into staging; match suppliers to ERP vendor IDs.
2. **Ownership sweep:** every contract must get a business owner and procurement owner before go-live (data-quality report).
3. **Executed copy:** locate the signed version in SharePoint for each contract; load as `EXECUTED` v1 with hash; flag gaps.
4. **Dates:** validate expiry/notice dates against the executed document (RAG-assisted extraction + human confirmation).
5. **Triage:** anything already inside 90 days goes straight to the Due soon list on day one.

## 10. Non-functional requirements and deployment

* Containerised (`docker compose` for dev): `db` (pgvector/pg17), `api` (FastAPI/Uvicorn), `web` (Vite).
* Production: managed Postgres with pgvector, API on container platform (≥2 replicas), alert scan moved to a single scheduled worker, Alembic migrations, structured logs + tracing, SLOs: p95 API < 300 ms, 99.5 % availability in business hours.
* Backups: PITR on Postgres; versioned, immutable document storage.

## 11. Roadmap

| Phase | Scope |
|---|---|
| **MVP (done)** | Renewal journey end-to-end, home tiles, 90/60/30 alerts, SoD, versioning, audit, RBAC, MCP read tools, RAG foundation, synthetic documents |
| **Phase 2 (6–8 wks)** | Entra SSO; SharePoint & Teams adaptive cards; ERP sync; new-contract journey hardening; obligation tracking alerts; Alembic; reporting |
| **Phase 3** | AI renewal brief at the gate; obligation extraction; version diff summaries; e-signature (DocuSign/Adobe Sign); supplier performance inputs; configurable workflow templates & delegation-of-authority thresholds by value |

## 12. Risks and open questions

| Item | Mitigation / question |
|---|---|
| Adoption — teams keep emailing | No approvals accepted outside the tool; Teams cards bring tasks to where people work |
| Data quality of migrated dates | Human-confirmed extraction; at-risk view highlights anomalies |
| Delegation of authority | Need value thresholds (e.g. > £500k requires CFO co-approval) — confirm with Finance |
| Holiday cover | Add delegate assignment per role/person |
| Notice-period edge cases (business days, rolling terms) | Confirm Legal's interpretation; extend date engine |

## 13. MVP demo script (≈10 minutes)

1. **Priya (Procurement)** — Home: Due soon 9 (3/3/3), At risk with *notice deadline passed* items. Open Due soon → ≤30 days.
2. Click **CON-2023-0101** → full record: owner, supplier, dates, notice deadline (passed), versions v1→v3 with hashes, POs, audit trail.
3. Back to Due soon → **Initiate renewal process** on **CON-2024-0055** → workflow opens with SLA dates and a risk flag that the gate lands after the notice deadline.
4. **Alex (Business owner)** — Awaiting action → complete renewal input.
5. **Liam (Legal)** — request changes → iteration 2; show the send-back in the audit trail.
6. **Tom (Head of Procurement + Approver)** — open **CON-2024-0031**: gate is 🔒 *Self-approval disabled: you initiated this workflow*.
7. **Diana (CPO)** — same gate: choose **Renew / Renegotiate / Exit** with rationale; *Exit* spawns a termination workflow.
8. Show `GET /api/mcp/tools` and `POST /api/rag/search` — Finance can't see the RESTRICTED SOC contract via UI, MCP or RAG.
