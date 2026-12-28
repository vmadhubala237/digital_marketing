# MARKETMIND AI — Autonomous Digital Marketing Intelligence Platform

**MARKETMIND AI** is a full-stack, commercial-grade SaaS web application for planning, creating, analyzing, and optimizing digital marketing campaigns using AI-powered intelligence and a real 8-agent orchestration workflow.

> **Important Transparency Notes**
> - **No External Advertising Accounts Connected:** This platform intentionally does **not** connect to real Google Ads, Meta Ads, or paid social APIs. All campaign operations stay safely inside your local workspace database.
> - **Demo Data Clearly Labeled:** Initial demo records are flagged with `is_demo = true` and badged as **Simulated Demo Data**. You can load or clear demo data anytime in **Settings → Demo Data**.
> - **AI Generation Modes:** Out of the box, all strategies, content generation, assistant replies, and multi-agent runs execute via an input-driven **Local Intelligence Engine** (zero paid API key required). To switch to a Live LLM, configure an **OpenAI**, **Google Gemini**, or **OpenAI-compatible** API key in **Settings → Integrations** (or `backend/.env`).
> - **Human-in-the-Loop Safety:** Optimization recommendations and the Optimization Agent never modify budgets automatically; explicit user approval is required.

---

## Project Structure

```
GEN-AI/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app, CORS, DB init & demo seeding
│   │   ├── config.py            # Environment configuration
│   │   ├── database.py          # SQLAlchemy engine (SQLite default, PostgreSQL-ready)
│   │   ├── models.py            # All ORM models (16+ persistent tables)
│   │   ├── schemas.py           # Pydantic request/response validation
│   │   ├── auth.py              # PBKDF2-SHA256 hashing & JWT auth
│   │   ├── seed.py              # Demo account + load/clear demo dataset helpers
│   │   ├── services/
│   │   │   ├── analytics.py     # Exact KPI formulas (CTR, CPC, CPM, CPA, CVR, ROAS, ROI)
│   │   │   ├── ai_service.py    # Configurable Live LLM + Local Intelligence Engine
│   │   │   ├── agents.py        # Real 8-agent orchestration pipeline + approval gates
│   │   │   ├── optimizer.py     # Data-backed recommendation engine
│   │   │   └── reports.py       # PDF (ReportLab) & CSV report exporters
│   │   └── routers/             # Modular REST API routers (auth, workspace, dashboard, campaigns, studio, content, calendar, intelligence, analytics, optimization, agents, reports, assistant)
│   ├── requirements.txt
│   ├── .env.example
│   └── run.py
├── frontend/
│   ├── src/
│   │   ├── App.tsx              # Auth guard, theme, routing for all 12 modules + login + detail
│   │   ├── index.css            # Tailwind v4 + Inter + Design Tokens (#101827, #14D9C5, #8B5CF6)
│   │   ├── context/             # AuthContext, ThemeContext, ToastContext
│   │   ├── lib/                 # Typed API client & formatting helpers
│   │   ├── types/               # TypeScript interfaces
│   │   ├── components/          # Sidebar, TopBar, AppShell, GlobalAssistant, reusable UI
│   │   └── pages/               # Login + all 12 modules + Campaign Detail
│   └── package.json
├── start.ps1                    # Windows PowerShell launcher
└── README.md
```

---

## Preloaded Business Demo Account

- **Email:** `demo@marketmind.ai`
- **Password:** `MarketMind2026!`

You can also click **Create Business Account** on the login page to register your own company workspace.

---

## Quick Start (Local Development)

### Option 1: One-click Windows PowerShell launcher
```powershell
.\start.ps1
```

### Option 2: Manual Setup

#### 1. Backend (FastAPI + SQLite)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
Copy-Item .env.example .env   # Optional: customize SECRET_KEY or LLM API key
.\.venv\Scripts\python.exe run.py
```
Backend API runs at `http://127.0.0.1:8000` (Interactive OpenAPI docs: `http://127.0.0.1:8000/docs`).

#### 2. Frontend (React + TypeScript + Vite + Tailwind v4)
```powershell
cd frontend
npm install
npm run dev
```
Frontend runs at `http://localhost:5173`.

---

## Modules Included

1. **Business Account Login & Registration** (`/login`) — Sign in or register a new business account + workspace with optional demo data.
2. **Overview Dashboard** (`/`) — 12 KPI cards, date/platform/campaign filters, performance trends, impressions & reach, engagement, conversions, platform comparison, budget utilization, health indicators, activities, AI recommendations.
3. **AI Marketing Studio** (`/studio`) — Input-driven 14-section strategy generator with edit, save, regenerate, export JSON, and one-click Convert to Campaign.
4. **Campaign Manager** (`/campaigns` & `/campaigns/:id`) — Full CRUD, category tabs, search/filter/sort, pause/resume, multi-campaign compare, daily metric logging, budget utilization, ad preview.
5. **AI Content Studio** (`/content`) — All 13 content types, multi-variations, edit/copy/save/delete, platform preview, send straight to Content Calendar.
6. **Content Calendar** (`/calendar`) — Monthly, Weekly & Daily views, drag-and-drop rescheduling, platform/campaign filters, status indicators (local scheduling notice).
7. **Audience Intelligence** (`/audience`) — Demographics, age/gender/geo charts, active hours, personas, segment CRUD, targeting recommendations.
8. **Competitor Research** (`/competitors`) — Competitor CRUD, SWOT matrix, engagement & Share-of-Voice comparison charts, AI competitive insights.
9. **Marketing Analytics** (`/analytics`) — All 14 calculated KPIs, conversion funnel, platform comparison, trend charts, budget utilization, CSV export.
10. **AI Optimization Engine** (`/optimization`) — Data-driven recommendations with problem, evidence, improvement, expected impact, priority, Accept/Reject/Mark Implemented workflow.
11. **AI Agent Command Center** (`/agents`) — Master Orchestrator + 7 specialist agents passing context downstream, pipeline visualization, execution history, logs, retry, and human approval gate.
12. **Reports** (`/reports`) — Generate 8 report categories, preview modal, download PDF (ReportLab) & CSV, report history, delete.
13. **Settings** (`/settings`) — Profile, Workspace CRUD & switcher, Team invites/roles, Integrations & AI provider key configuration, Notifications, Security/Password, Subscription usage, Load/Clear Demo Data.
14. **Global AI Marketing Assistant** — Floating context-aware copilot accessible from every screen with history, quick prompts, copy, and route shortcuts.

---

## Testing Checklist

To verify the production build and backend APIs:

```powershell
# Frontend typecheck & production build
cd frontend
npm run build

# Backend health & API smoke test (with backend running)
curl http://127.0.0.1:8000/api/health
```
