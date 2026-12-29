# MARKETMIND AI — Autonomous Digital Marketing Intelligence Platform

**MARKETMIND AI** is a full-stack SaaS web application for planning, creating, analyzing, and optimizing digital marketing campaigns using an 8-agent orchestration pipeline, a deterministic Local Intelligence Engine, and optional Live LLM integrations (OpenAI, Google Gemini, or OpenAI-compatible APIs).

> **Important Transparency & Deployment Notes**
> - **No Live External Ad Accounts Connected:** This platform intentionally operates standalone without live Google Ads or Meta Marketing API connections. Extensible connector interfaces exist in `backend/app/services/ad_connectors.py`, while real campaign data can be imported via Google Ads / Meta Ads CSV, XLSX, or text-based tabular PDF exports in **Ad Report Analyzer**.
> - **Core Enhanced Capabilities:**
>   1. **Advanced Ad Report Analyzer (`/campaign-optimization`):** 6-stage pipeline (Upload CSV/XLSX/tabular PDF -> Preview & Manual Column Mapping -> Validation -> Automated 8-Agent AI Optimization -> Human Review with Approve/Edit/Reject/Outcome -> Report Comparison, PDF & CSV Export).
>   2. **Advanced AI Content Studio (`/content`):** Platform-aware dynamic formats & input briefs across 8 platforms (`Search Ads`, `Instagram`, `Facebook`, `YouTube`, `LinkedIn`, `TikTok`, `Email`, `Blog / Web`), 3 languages (`English`, `Tanglish`, `Tamil`), 15 brand tones + secondary tones, `1/2/3/5` structured variations, Search Ads character bounds (`30`/`90`), `.md`/`.txt`/`.json` export, and calendar scheduling.
>   3. **MARKETMIND Copilot (`GlobalAssistant`):** Authoritative project RAG knowledge base + strictly workspace-scoped live database analytics + persistent multi-session chat (`GET /api/assistant/config`, `/knowledge`, `/sessions`, `/history`, `POST /chat`).
> - **Demo Data Clearly Labeled:** Demo records are flagged with `is_demo = true` and badged as **Simulated Demo Data**. Automatic demo seeding is controlled by `DEMO_MODE` (enabled in development, disabled by default when `APP_ENV=production`).
> - **AI Generation Modes:** Out of the box, workflows run via the built-in **Local Intelligence Engine** (`local_engine` / `local_rag_engine`) without paid API keys. Configure OpenAI, Google Gemini, or an OpenAI-compatible endpoint in **Settings → Integrations** (encrypted at rest via Fernet) or `backend/.env`.
> - **Human-in-the-Loop Safety:** Optimization recommendations and the Optimization Agent never auto-modify external advertising budgets; explicit `Admin`/`Manager` approval is enforced.
> - **AWS / Jenkins Configuration Status:** `Jenkinsfile` and the AWS ECS Fargate architecture documented in `MARKETMIND_AI_Technical_Documentation.md` represent the **proposed** cloud deployment target and are not provisioned or deployed in this repository environment.

---

## Project Structure

```
digital_marketing/
├── backend/
│   ├── alembic/                     # Alembic migration scripts (0001..0004)
│   ├── alembic.ini                  # Alembic configuration
│   ├── migrate.py                   # Safe migration runner with automatic SQLite backup
│   ├── Dockerfile                   # Production backend container definition
│   ├── .dockerignore
│   ├── .env.example                 # Environment configuration template
│   ├── requirements.txt             # Pinned Python dependencies
│   ├── run.py                       # Local Uvicorn launcher
│   ├── tests/                       # Pytest security, agent, report, content, copilot & E2E tests
│   └── app/
│       ├── main.py                  # FastAPI app, security headers, structured JSON logging
│       ├── config.py                # Environment settings & production secret validation
│       ├── security.py              # Fernet LLM secret encryption & sliding-window rate limiter
│       ├── database.py              # SQLAlchemy engine, SQLite FK pragma, transaction rollback
│       ├── models.py                # 22 persistent ORM models & composite indexes
│       ├── schemas.py               # Pydantic v2 input validation schemas
│       ├── auth.py                  # PBKDF2-SHA256 (310k iters), JWT + refresh tokens, RBAC
│       ├── logging_config.py        # JSON structured request/application logging
│       ├── seed.py                  # Demo dataset helpers (gated by DEMO_MODE)
│       ├── services/
│       │   ├── analytics.py         # KPI formulas (CTR, CPC, CPM, CPA, CVR, ROAS, ROI) & 30d forecast
│       │   ├── ai_service.py        # Local Intelligence Engine + OpenAI/Gemini/Compatible adapters
│       │   ├── agents.py            # 8-agent DAG orchestration, contracts, retries, timeouts, background runs
│       │   ├── content_studio_engine.py # Platform-aware, multilingual (English/Tanglish/Tamil) content engine
│       │   ├── copilot_kb.py        # Structured project documentation knowledge base & RAG retriever
│       │   ├── copilot_service.py   # Project-aware + workspace-grounded MARKETMIND Copilot service
│       │   ├── optimizer.py         # Data-backed recommendations with confidence & outcome tracking
│       │   ├── report_optimizer.py  # CSV/XLSX/tabular PDF preview, column mapping & AI optimization rules
│       │   ├── ad_connectors.py     # Extensible connector interface for future Google/Meta Ads APIs
│       │   └── reports.py           # ReportLab PDF & formula-injection-safe CSV exporters
│       └── routers/                 # 14 modular REST API routers (89 operations across 70 OpenAPI paths)
├── frontend/
│   ├── Dockerfile                   # Multi-stage Node build + Nginx runtime
│   ├── nginx.conf                   # SPA fallback & /api reverse proxy
│   ├── .dockerignore
│   ├── package.json
│   └── src/
│       ├── App.tsx                  # Auth guard, theme, routing across all modules
│       ├── context/                 # AuthContext (with refresh/logout), ThemeContext, ToastContext
│       ├── lib/                     # Typed API client with silent refresh & formatting helpers
│       ├── types/                   # TypeScript interfaces
│       ├── components/              # Sidebar, TopBar, AppShell, GlobalAssistant, reusable UI
│       └── pages/                   # Login + 13 functional workspace modules + Campaign Detail
├── docker-compose.yml               # Local multi-container stack (Postgres + Backend + Frontend)
├── Jenkinsfile                      # Proposed 6-stage CI/CD pipeline (AWS ECR / ECS Fargate)
├── MARKETMIND_AI_Technical_Documentation.md
├── start.ps1                        # Windows PowerShell dev launcher
└── README.md
```

---

## Security & Authentication Highlights

- **Strong Secret Enforcement:** No `.secret_key` file is shipped or written inside the repository. `APP_ENV=production` requires a `SECRET_KEY` of at least 32 non-placeholder characters at startup.
- **Password Security:** PBKDF2-HMAC-SHA256 (`310,000` iterations, backward-compatible verification and transparent upgrade for legacy `120,000`-iteration hashes).
- **JWT + Refresh Token Rotation:** Short-lived access tokens (`jti` + `sid` session binding) paired with hashed `UserSession` refresh tokens, refresh reuse detection, `/api/auth/logout` revocation, and `/api/auth/logout-all`.
- **Workspace Isolation & Backend RBAC:** Multi-user workspace access via `Owner` (`Admin`) or `Active` `TeamMember` roles (`Admin`, `Manager`, `Marketer`, `Analyst`, `Viewer`). Non-members receive `404`; under-privileged members receive `403`.
- **Encrypted LLM API Keys:** Workspace AI keys are encrypted at rest with Fernet (`cryptography`) and masked (`••••last4`) in API responses.
- **Rate Limiting & Security Headers:** Sliding-window rate limits on `/api/auth/login` and `/api/auth/register`, plus `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, and `Cache-Control: no-store` on auth routes.

---

## Quick Start (Local Development)

### 1. Backend Setup & Database Migration
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
Copy-Item .env.example .env   # Configure SECRET_KEY, DEMO_MODE, or optional LLM keys
.\.venv\Scripts\python.exe migrate.py
.\.venv\Scripts\python.exe run.py
```
Backend API runs at `http://127.0.0.1:8000` (OpenAPI docs: `http://127.0.0.1:8000/docs`).

> In development (`DEMO_MODE=true`), a preloaded demo workspace account (`demo@marketmind.ai` / `MarketMind2026!`) is seeded on startup. Set `APP_ENV=production` and `DEMO_MODE=false` for production deployments.

### 2. Frontend Setup
```powershell
cd frontend
npm install
npm run dev
```
Frontend runs at `http://localhost:5173` and proxies `/api` to `http://127.0.0.1:8000`.

### 3. Containerized Stack (Docker Compose)
```bash
cp backend/.env.example .env
# Set POSTGRES_PASSWORD and a strong SECRET_KEY in .env
docker compose up --build
```

---

## Verification & Testing

```powershell
# Backend unit, security, migration, agent, report, and E2E API tests
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# Frontend TypeScript check & production build
cd ..\frontend
npm run build
```
