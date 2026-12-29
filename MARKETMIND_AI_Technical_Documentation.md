# MARKETMIND AI — Technical Documentation

**Subtitle:** Generative AI-Powered Digital Marketing Intelligence SaaS Platform  
**Codebase Baseline:** `digital_marketing` workspace (FastAPI + React 19 + SQLAlchemy + Alembic)  

---

## 1. Architecture Overview & Implementation Classification

| Capability / Component | Classification | Notes |
|---|---|---|
| JWT Auth, Refresh Token Rotation, Session Revocation, RBAC | **Fully Implemented** | PBKDF2-SHA256 (`310,000` iterations), `UserSession`, `RevokedToken`, 5 workspace roles |
| Multi-Workspace Management & Encrypted LLM Key Storage | **Fully Implemented** | Workspace isolation (`404` non-member, `403` insufficient role), Fernet-encrypted `ai_api_key` |
| Alembic Database Migrations & Safe Backup Runner | **Fully Implemented** | `alembic/` revisions `0001_baseline` -> `0002_sessions_indexes` -> `0003_rec_confidence_outcome` -> `0004_feature_enhancements` |
| 8-Agent Orchestration DAG, Contracts, Retries & Background Runs | **Fully Implemented** | Dependency-ordered wave execution, Pydantic output contracts, timeouts, human approval gate |
| Local Intelligence Engine & External LLM Adapters | **Fully Implemented** | Deterministic local engine works offline; OpenAI, Gemini, OpenAI-compatible adapters included |
| Advanced Ad Report Analyzer & Optimization Review | **Fully Implemented** | CSV, XLSX & tabular PDF parser, column preview/mapping, AI agent recommendations, approval/outcome modal, compare, PDF/CSV export |
| Dynamic AI Content Studio (8 Platforms, 3 Languages, 15 Tones) | **Fully Implemented** | Dynamic platform/content-type brief fields, `English` / `Tanglish` / `Tamil`, structured cards, Search Ads limits, export |
| MARKETMIND Copilot (Project RAG + Workspace Intelligence) | **Fully Implemented** | 12-chunk authoritative KB + live workspace query grounding + multi-session history |
| Campaign Manager, Studio, Calendar, Reports (PDF/CSV) | **Fully Implemented** | Persistent SQLite/PostgreSQL CRUD, ReportLab PDF, formula-safe CSV export |
| Audience Intelligence & Competitor Research | **Partially Simulated / Workspace CRUD** | Demo records are seeded with `is_demo=true`; user-created records persist in workspace |
| Live Google Ads / Meta Marketing API Sync | **Not Implemented (Extensible Interface Only)** | `AdPlatformConnector` ABC + disconnected stubs in `backend/app/services/ad_connectors.py` |
| AWS Cloud Infrastructure & Jenkins CI/CD Pipeline | **Proposed Architecture** | `Jenkinsfile`, `Dockerfile`s, and `docker-compose.yml` prepared; AWS infra not deployed |

---

## 2. Backend Architecture (`backend/`)

### 2.1 Configuration & Security (`app/config.py`, `app/security.py`, `app/auth.py`)
- **Environment Loading:** Controlled via `.env` (template at `backend/.env.example`).
- **`APP_ENV` & `SECRET_KEY`:** In `production`, startup fails immediately (`RuntimeError`) if `SECRET_KEY` is shorter than 32 characters or starts with placeholder prefixes. In non-production, an out-of-repo temporary key is stored in the system temp folder so no `.secret_key` file is committed or distributed.
- **`DEMO_MODE`:** Defaults to `true` in development and `false` in production; gates automatic seeding of `demo@marketmind.ai` in `app/main.py` lifespan.
- **Encryption at Rest:** `WorkspaceSetting.ai_api_key` is encrypted using `cryptography.fernet.Fernet` (`enc:v1:` prefix) derived from `LLM_ENCRYPTION_KEY` or `SECRET_KEY`. Legacy plaintext rows remain readable and re-encrypt on update.
- **Rate Limiting:** Thread-safe sliding-window `RateLimiter` enforces `LOGIN_RATE_LIMIT_MAX` (`10 / 300s`) and `REGISTER_RATE_LIMIT_MAX` (`5 / 300s`) with `HTTP 429` and `Retry-After`.
- **RBAC Matrix (`resolve_workspace`):**
  - `Admin`: Full control (workspace updates, AI keys, team management, demo controls, all marketing & approval operations).
  - `Manager`: Read settings/team, approve/reject optimization proposals & agent gates, full campaign/content/report operations.
  - `Marketer`: Create/edit/delete campaigns, strategies, content, calendar events, intelligence records, trigger/retry agent runs.
  - `Analyst`: Read all workspace analytics/campaigns, upload/delete CSV/XLSX ad reports, generate/delete PDF/CSV reports.
  - `Viewer`: Read-only access across GET endpoints and analytics exports; `403 Forbidden` on write mutations.

### 2.2 Database Models & Migrations (`app/models.py`, `alembic/`, `migrate.py`)
All **22 SQLAlchemy tables** and composite indexes:
1. `users` — User credentials (`password_hash`), profile, `is_active`.
2. `user_sessions` — Active/revoked sessions (`jti`, `refresh_token_hash`, `expires_at`, `revoked_at`).
3. `revoked_tokens` — Revoked JWT `jti` blocklist entries.
4. `workspaces` — Business tenant containers (`owner_id`, `currency`, `timezone`, `has_demo_data`).
5. `workspace_settings` — Encrypted AI provider config, thresholds, AI credit counters.
6. `team_members` — Workspace membership & RBAC roles (`ix_team_members_ws_email`).
7. `campaigns` — Marketing campaigns (`ix_campaigns_ws_status_platform`).
8. `campaign_metrics` — Daily performance records (`ix_campaign_metrics_ws_camp_date`).
9. `campaign_reports` — Imported CSV/XLSX/PDF report snapshots (`file_format`, `file_size`, `column_mapping_json`, `ai_summary`, `agent_run_id`, `ix_campaign_reports_ws_created`).
10. `campaign_report_recommendations` — Per-report structured AI recommendations with approval, implementation status, reviewer notes, and `actual_outcome` (`ix_cr_recs_report_ws`).
11. `marketing_strategies` — 14-section generated strategies.
12. `generated_content` — Saved multi-variant creative assets (`extra_fields`, `structured_variations`).
13. `calendar_events` — Local publishing calendar entries (`ix_calendar_events_ws_scheduled`).
14. `audience_segments` — Target audience segments & persona JSON.
15. `competitors` — Tracked competitors & SWOT intelligence.
16. `ai_recommendations` — Workspace optimization proposals including `confidence_level` & `actual_outcome` (`ix_ai_recommendations_ws_status`).
17. `agent_runs` — Multi-agent workflow executions (`ix_agent_runs_ws_status`).
18. `agent_tasks` — Individual agent state, dependency context, progress, approval flag.
19. `agent_logs` — Timestamped structured agent logs.
20. `reports` — Snapshot reports with JSON payload for PDF/CSV export.
21. `notifications` — Workspace activity & alert feed.
22. `assistant_messages` — Session-scoped MARKETMIND Copilot conversation history (`session_id`, `ix_assistant_messages_ws_session`).

**Safe Migration Procedure (`backend/migrate.py`):**
1. Copies existing SQLite file to `backend/backups/<name>.<timestamp>.bak`.
2. Stamps `0001_baseline` automatically if tables already exist without `alembic_version`.
3. Runs `alembic upgrade head` (`0002_sessions_indexes` → `0003_rec_confidence_outcome` → `0004_feature_enhancements`).

### 2.3 Eight-Agent AI Orchestration (`app/services/agents.py`)
Exact agents preserved and upgraded with a dependency-aware DAG:
- **Wave 1:** `Master Orchestrator Agent` (`orchestrator`)
- **Wave 2 (Parallel Read/Audit):** `Research Agent` (`research`), `Audience Agent` (`audience`), `Analytics Agent` (`analytics`)
- **Wave 3 (Parallel Synthesis):** `Strategy Agent` (`strategy`, depends on `research`, `audience`, `analytics`) and `Prediction Agent` (`prediction`, depends on `analytics`)
- **Wave 4:** `Content Agent` (`content`, depends on `strategy`, `audience`)
- **Wave 5 (Human Gate):** `Optimization Agent` (`optimization`, depends on `analytics`, `prediction`, `content`; pauses at `Waiting for Approval` when `require_approval_gate=true` and sets `auto_applied=false`)

Key safeguards:
- **Pydantic Output Contracts:** Every agent output is validated against `AGENT_OUTPUT_CONTRACTS` (`OrchestratorOutput` .. `OptimizationOutput`).
- **Timeouts & Retries:** Each agent runs with a `45s` timeout (`DEFAULT_AGENT_TIMEOUT_SECONDS`) and transient retry (`DEFAULT_AGENT_MAX_RETRIES=1`) plus manual task retry (`/api/agents/tasks/{task_id}/retry`).
- **Background Execution:** Passing `run_in_background: true` to `POST /api/agents/runs` returns `202 Accepted` immediately and executes the DAG via FastAPI `BackgroundTasks` with an isolated SQLAlchemy session while the UI polls `GET /api/agents/runs/{run_id}`.

### 2.4 Digital Marketing KPIs & Formulas (`app/services/analytics.py`, `app/services/report_optimizer.py`)
All division operations safely handle zero or missing denominators (`0.0` in workspace analytics; `None` / `N/A` in uploaded ad reports):
- `CTR (%) = (Clicks / Impressions) * 100`
- `CPC = Spend / Clicks`
- `CPM = (Spend / Impressions) * 1000`
- `CPA = Spend / Conversions`
- `CVR (%) = (Conversions / Clicks) * 100`
- `ROAS (x) = Revenue / Spend` *(gross revenue multiplier per ad dollar)*
- `ROI (%) = ((Revenue - Spend) / Spend) * 100` *(net profit percentage relative to ad spend)*

---

## 3. REST API Inventory (89 Verified Operations Across 70 OpenAPI Paths)

| Group | Endpoints |
|---|---|
| **Health** | `GET /api/health` |
| **Authentication** | `GET /api/auth/config`, `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/refresh`, `GET /api/auth/me`, `GET /api/auth/sessions`, `PUT /api/auth/profile`, `PUT /api/auth/password`, `POST /api/auth/logout`, `POST /api/auth/logout-all` |
| **Workspace & RBAC** | `GET /api/workspace`, `POST /api/workspace`, `PUT /api/workspace/{workspace_id}`, `GET /api/workspace/settings`, `PUT /api/workspace/settings`, `GET /api/workspace/team`, `POST /api/workspace/team`, `PUT /api/workspace/team/{member_id}`, `DELETE /api/workspace/team/{member_id}`, `GET /api/workspace/notifications`, `POST /api/workspace/notifications/read-all`, `POST /api/workspace/demo-data/load`, `POST /api/workspace/demo-data/clear`, `GET /api/workspace/search` |
| **Dashboard & Analytics** | `GET /api/dashboard`, `GET /api/analytics`, `GET /api/analytics/export/csv` |
| **Campaigns & Connectors** | `GET /api/campaigns`, `POST /api/campaigns`, `GET /api/campaigns/connectors`, `GET /api/campaigns/compare`, `GET /api/campaigns/{campaign_id}`, `PUT /api/campaigns/{campaign_id}`, `POST /api/campaigns/{campaign_id}/toggle-status`, `POST /api/campaigns/{campaign_id}/metrics`, `DELETE /api/campaigns/{campaign_id}` |
| **Ad Report Analyzer** | `POST /api/campaign-optimization/reports/preview`, `POST /api/campaign-optimization/reports`, `GET /api/campaign-optimization/reports`, `GET /api/campaign-optimization/reports/compare`, `GET /api/campaign-optimization/reports/{report_id}`, `PUT /api/campaign-optimization/reports/{report_id}/recommendations/{rec_id}`, `GET /api/campaign-optimization/reports/{report_id}/download/pdf`, `GET /api/campaign-optimization/reports/{report_id}/download/csv`, `DELETE /api/campaign-optimization/reports/{report_id}` |
| **AI Studio & Content** | `GET /api/studio/strategies`, `POST /api/studio/generate`, `PUT /api/studio/strategies/{strategy_id}`, `DELETE /api/studio/strategies/{strategy_id}`, `POST /api/studio/strategies/{strategy_id}/convert-to-campaign`, `GET /api/content/catalog`, `GET /api/content`, `POST /api/content/generate`, `POST /api/content`, `PUT /api/content/{content_id}`, `GET /api/content/{content_id}/export`, `DELETE /api/content/{content_id}` |
| **Calendar & Intelligence** | `GET /api/calendar`, `POST /api/calendar`, `PUT /api/calendar/{event_id}`, `DELETE /api/calendar/{event_id}`, `GET /api/intelligence/audience`, `POST /api/intelligence/audience`, `DELETE /api/intelligence/audience/{segment_id}`, `GET /api/intelligence/competitors`, `POST /api/intelligence/competitors`, `PUT /api/intelligence/competitors/{comp_id}`, `DELETE /api/intelligence/competitors/{comp_id}` |
| **Optimization & Agents** | `GET /api/optimization`, `POST /api/optimization/generate`, `PUT /api/optimization/{rec_id}/status`, `GET /api/agents/definitions`, `GET /api/agents/runs`, `GET /api/agents/runs/{run_id}`, `POST /api/agents/runs`, `POST /api/agents/tasks/{task_id}/retry`, `POST /api/agents/tasks/{task_id}/approve` |
| **Reports & Copilot** | `GET /api/reports`, `POST /api/reports/generate`, `GET /api/reports/{report_id}/download/pdf`, `GET /api/reports/{report_id}/download/csv`, `DELETE /api/reports/{report_id}`, `GET /api/assistant/config`, `GET /api/assistant/knowledge`, `GET /api/assistant/sessions`, `GET /api/assistant/history`, `POST /api/assistant/chat`, `DELETE /api/assistant/history` |

---

## 4. Feature Modules & Known Limitations

- **Ad Report Analyzer (`app/services/report_optimizer.py`):** Extracts CSV (UTF-8/UTF-16/CP1252), XLSX (`openpyxl`), and text-based tabular PDF (`pypdf`) exports; scanned/image PDFs or unstructured prose PDFs return `HTTP 422` rather than fabricating metrics. Persists structured `CampaignReportRecommendation` rows and links an 8-agent optimization `AgentRun` (`agent_run_id`).
- **AI Content Studio (`app/services/content_studio_engine.py`):** Validates `platform` against 8 supported platforms and enforces matching `content_type` choices (`HTTP 422` on mismatch), exact 3 languages (`English`, `Tanglish`, `Tamil`), 15 tones, `Short`/`Medium`/`Long`, `1/2/3/5` variations, Search Ads `<=30` char headline / `<=90` char description formatting, structured cards, and `.md`/`.txt`/`.json` downloads.
- **MARKETMIND Copilot (`app/services/copilot_kb.py`, `app/services/copilot_service.py`):** Combines 12 indexed knowledge base sections (`GET /api/assistant/knowledge`) with strictly workspace-scoped SQLAlchemy queries (`_gather_workspace_context`), multi-session persistence (`session_id`), and automatic fallback to `local_rag_engine` if external LLMs fail.
- **Known Limitations:**
  - Live Google Ads and Meta Marketing API OAuth/sync endpoints are not connected (`connected: false`); `AdPlatformConnector` is an extensible stub.
  - Content Calendar stores workspace schedule items locally and does not auto-publish to social platforms.
  - Live paid LLM providers (`openai`, `gemini`, `openai_compatible`) require user-supplied API keys in Settings; automated tests mock external HTTP calls and verify fallback behavior.
  - No headless browser runner (e.g., Playwright/Cypress) is installed in `frontend/package.json`; UI verification was performed via TypeScript compilation (`tsc -b`), Vite production bundling, and backend API end-to-end tests.

---

## 5. Proposed Deployment & CI/CD Reference (Not Live-Provisioned)

- **Docker Compose (`docker-compose.yml`):** Defines `postgres` (PostgreSQL 16), `backend` (running `python migrate.py && uvicorn ...`), and `frontend` (Nginx serving Vite bundle and proxying `/api/`).
- **Proposed AWS Target Architecture:**
  - **Amazon VPC** across multiple Availability Zones with **Public Subnets** (Application Load Balancer, NAT Gateway) and **Private Subnets** (ECS Fargate tasks & RDS PostgreSQL).
  - **Amazon Route 53** + **AWS Certificate Manager (ACM)** for TLS termination at the **Application Load Balancer (ALB)**.
  - **Amazon ECR** for backend/frontend container images running on **Amazon ECS Fargate**.
  - **Amazon RDS for PostgreSQL** replacing local SQLite in production.
  - **AWS Secrets Manager** injecting `SECRET_KEY`, `DATABASE_URL`, `LLM_ENCRYPTION_KEY`, and optional provider credentials.
  - **Amazon CloudWatch** ingesting structured JSON logs from `app/logging_config.py`.
- **Proposed Jenkins Pipeline (`Jenkinsfile`):** 6 stages — `1. Source Checkout` → `2. Build & Verify` (`pytest` + `npm run build`) → `3. Docker Build` → `4. Push to ECR` → `5. Rolling Deploy` (ECS) → `6. Health Probe` (`/api/health`).
