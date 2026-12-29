"""Verified project knowledge base and retrieval engine for MARKETMIND Copilot."""
from dataclasses import dataclass
import math
import re


@dataclass(frozen=True)
class KnowledgeChunk:
    id: str
    category: str
    title: str
    keywords: tuple[str, ...]
    content: str
    routes: tuple[str, ...] = ()
    endpoints: tuple[str, ...] = ()


KNOWLEDGE_BASE: tuple[KnowledgeChunk, ...] = (
    KnowledgeChunk(
        id="arch-overview",
        category="architecture",
        title="MARKETMIND AI System Architecture & Tech Stack",
        keywords=("architecture", "tech stack", "stack", "frontend", "backend", "overview", "fastapi", "react", "vite", "tailwind", "sqlalchemy", "how does it work"),
        content=(
            "**MARKETMIND AI** is a full-stack Generative AI Digital Marketing Intelligence SaaS platform:\n"
            "- **Frontend:** React 19, TypeScript, Tailwind CSS v4, Vite 6, React Router DOM v7, Recharts, Lucide React (`frontend/src/`).\n"
            "- **Backend:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0, Uvicorn, Alembic migrations (`backend/app/`).\n"
            "- **Database:** SQLite by default (`sqlite:///./marketmind.db`) with PostgreSQL compatibility (`DATABASE_URL`), managed via 22 ORM models and Alembic (`backend/migrate.py`).\n"
            "- **AI Engine:** Built-in deterministic **Local Intelligence Engine** (`local_engine`, zero API keys required) plus optional **Live LLM** adapters (`openai`, `gemini`, `openai_compatible`) configured in **Settings → Integrations**.\n"
            "- **Exports & Parsing:** ReportLab (PDF), `openpyxl` (XLSX), `pypdf` (tabular PDF), `csv` (formula-injection-safe CSV)."
        ),
        routes=("/", "/settings"),
        endpoints=("GET /api/health", "GET /openapi.json"),
    ),
    KnowledgeChunk(
        id="modules-14",
        category="modules",
        title="All 14+ Platform Modules & Capabilities",
        keywords=("14 modules", "modules", "capabilities", "features", "pages", "navigation", "sidebar", "explain all"),
        content=(
            "MARKETMIND AI provides these integrated modules:\n"
            "1. **Overview Dashboard (`/`)** — Aggregated KPI cards, health distribution, performance charts, upcoming schedule, notifications, and pending AI recommendations.\n"
            "2. **AI Marketing Studio (`/studio`)** — Generates 14-section strategies (`POST /api/studio/generate`) with edit, save, and one-click Convert to Campaign.\n"
            "3. **Campaign Manager (`/campaigns`, `/campaigns/:id`)** — Full campaign CRUD, pause/resume toggle, daily metric logging, and multi-campaign comparison.\n"
            "4. **Ad Report Analyzer (`/campaign-optimization`)** — Upload CSV/XLSX/tabular PDF ad reports, preview & map columns, compute KPIs, trigger AI optimization agents, approve/edit/reject recommendations, compare & export PDF/CSV.\n"
            "5. **AI Content Studio (`/content`)** — Platform-aware dynamic content creation in English, Tanglish, and Tamil across 15 tones, structured cards, export, and calendar scheduling.\n"
            "6. **Content Calendar (`/calendar`)** — Monthly/Weekly/Daily local publishing calendar (clearly labeled local schedule, no auto-publishing).\n"
            "7. **Audience Intelligence (`/audience`)** — Segments, demographics, active hours, personas, and targeting guidance.\n"
            "8. **Competitor Research (`/competitors`)** — Competitor CRUD, SWOT analysis, Share-of-Voice comparison, and counter-strategy insights.\n"
            "9. **Marketing Analytics (`/analytics`)** — 14 KPIs, conversion funnel, platform breakdown, 30-day directional forecast, ROAS vs ROI notes, and CSV export.\n"
            "10. **AI Optimization Engine (`/optimization`)** — Workspace-wide data-backed recommendations with confidence levels, human approval workflow, and actual outcome logging.\n"
            "11. **AI Agent Command Center (`/agents`)** — Master Orchestrator + 7 specialist agents with DAG execution, background runs, logs, retries, and human approval gates.\n"
            "12. **Reports (`/reports`)** — 8 snapshot report types with ReportLab PDF and formula-safe CSV downloads.\n"
            "13. **Authentication & Settings (`/login`, `/settings`)** — JWT + refresh-token login, workspace switcher, team RBAC, encrypted AI provider keys, session revocation, and Demo Data controls.\n"
            "14. **MARKETMIND Copilot** — Floating project-aware RAG & workspace-grounded assistant available on every page."
        ),
        routes=("/", "/studio", "/campaigns", "/campaign-optimization", "/content", "/calendar", "/audience", "/competitors", "/analytics", "/optimization", "/agents", "/reports", "/settings"),
    ),
    KnowledgeChunk(
        id="eight-agents",
        category="agents",
        title="Eight-Agent AI Orchestration System & DAG Workflow",
        keywords=("eight agents", "8 agents", "agent", "orchestrator", "research agent", "strategy agent", "audience agent", "content agent", "analytics agent", "prediction agent", "optimization agent", "dag", "approval gate"),
        content=(
            "The multi-agent orchestration engine (`backend/app/services/agents.py`) coordinates **8 specialized agents** using a dependency-aware DAG:\n"
            "1. **Master Orchestrator Agent (`orchestrator`)** — Wave 1: Parses the request, builds the topological execution plan, and synthesizes final executive outputs.\n"
            "2. **Research Agent (`research`)** — Wave 2 (parallel): Audits workspace profile and tracked competitors.\n"
            "3. **Audience Agent (`audience`)** — Wave 2 (parallel): Evaluates audience segments, personas, and conversion propensity.\n"
            "4. **Analytics Agent (`analytics`)** — Wave 2 (parallel): Audits campaign metrics and computes CTR, CPC, CPM, CPA, CVR, ROAS, and ROI.\n"
            "5. **Strategy Agent (`strategy`)** — Wave 3 (parallel): Builds channel strategy and budget allocation from research, audience, and analytics context.\n"
            "6. **Prediction Agent (`prediction`)** — Wave 3 (parallel): Produces directional 30-day forecasts and risk notes.\n"
            "7. **Content Agent (`content`)** — Wave 4: Generates strategy-aligned creative copy and hashtags.\n"
            "8. **Optimization Agent (`optimization`)** — Wave 5: Synthesizes prioritized proposals and **pauses at a Human Approval Gate** (`Waiting for Approval`, `auto_applied=false`).\n"
            "Each task validates Pydantic output contracts, supports automatic retries and timeouts, runs synchronously or in background (`run_in_background=true` returning `202 Accepted`), and records `AgentTask` and `AgentLog` entries."
        ),
        routes=("/agents",),
        endpoints=("GET /api/agents/definitions", "POST /api/agents/runs", "GET /api/agents/runs/{run_id}", "POST /api/agents/tasks/{task_id}/approve", "POST /api/agents/tasks/{task_id}/retry"),
    ),
    KnowledgeChunk(
        id="kpi-formulas",
        category="kpi",
        title="Marketing KPI Formulas & ROAS vs ROI Difference",
        keywords=("kpi", "roas", "roi", "ctr", "cpc", "cpm", "cpa", "cvr", "conversion rate", "formula", "difference between roas and roi", "metrics"),
        content=(
            "MARKETMIND AI computes all KPIs in `backend/app/services/analytics.py` and `report_optimizer.py` with explicit zero-denominator protection (`0.0` in workspace analytics; `N/A` in uploaded reports when data is missing):\n"
            "- **CTR (%)** = `(Clicks / Impressions) × 100`\n"
            "- **CPC** = `Total Spend / Clicks`\n"
            "- **CPM** = `(Total Spend / Impressions) × 1000`\n"
            "- **CPA** = `Total Spend / Conversions`\n"
            "- **CVR (%)** = `(Conversions / Clicks) × 100`\n"
            "- **ROAS (x)** = `Revenue / Advertising Spend` — measures **gross revenue earned per unit of ad spend** (e.g., `$300` revenue on `$100` spend = `3.0x`).\n"
            "- **ROI (%)** = `((Revenue - Total Cost) / Total Cost) × 100` — measures **net profit return percentage** relative to cost (e.g., `($300 - $100) / $100 × 100 = 200%`).\n"
            "Thus `ROI % = (ROAS - 1) × 100` when cost equals ad spend."
        ),
        routes=("/analytics", "/campaign-optimization"),
        endpoints=("GET /api/analytics", "GET /api/analytics/export/csv"),
    ),
    KnowledgeChunk(
        id="report-analyzer",
        category="report_analyzer",
        title="Ad Report Analyzer & Campaign Optimization Workflow",
        keywords=("upload", "report analyzer", "campaign optimization", "csv", "xlsx", "pdf", "column mapping", "preview", "recommendations", "approve", "reject"),
        content=(
            "The **Ad Report Analyzer** (`/campaign-optimization`, `backend/app/routers/campaign_reports.py`) follows a 6-step workflow:\n"
            "1. **Upload Report:** Accepts `.csv` (UTF-8/UTF-16/CP1252), `.xlsx` (`openpyxl`), and text-based tabular `.pdf` (`pypdf`) up to 5 MB.\n"
            "2. **Preview & Column Mapping (`POST /api/campaign-optimization/reports/preview`):** Extracts headers, file size/format, campaign count, date range, and auto-detected field mappings (`Campaign`, `Platform`, `Date`, `Impressions`, `Clicks`, `Spend`, `Conversions`, `Revenue`, `Reach`, `Engagements`, `Leads`, `Currency`) with manual dropdown overrides.\n"
            "3. **Validate Metrics:** Rejects negative values, invalid dates, corrupt files (`422`), and mixed currencies; removes exact duplicates and leaves missing metrics as `N/A`.\n"
            "4. **AI Optimization (`POST /api/campaign-optimization/reports`):** Automatically triggers specialist AI agents (`AgentRun` persisted) to detect High CPC, Low CTR, Low ROAS, High CPA, Low CVR, spend without conversions, and budget allocation opportunities using **actual uploaded KPI values**.\n"
            "5. **Human Review (`PUT /api/campaign-optimization/reports/{id}/recommendations/{rec_id}`):** Managers/Admins approve or reject proposals; editors can modify actions, add reviewer notes, track implementation status, and record actual outcomes. No live Google/Meta Ads accounts are altered automatically.\n"
            "6. **Save, Compare & Export:** Workspace-isolated history, multi-report comparison (`GET /api/campaign-optimization/reports/compare`), ReportLab PDF export, and CSV export."
        ),
        routes=("/campaign-optimization",),
        endpoints=("POST /api/campaign-optimization/reports/preview", "POST /api/campaign-optimization/reports", "GET /api/campaign-optimization/reports", "GET /api/campaign-optimization/reports/compare", "PUT /api/campaign-optimization/reports/{id}/recommendations/{rec_id}", "GET /api/campaign-optimization/reports/{id}/download/pdf", "GET /api/campaign-optimization/reports/{id}/download/csv"),
    ),
    KnowledgeChunk(
        id="content-studio",
        category="content_studio",
        title="AI Content Studio — Platforms, Formats, Languages & Tones",
        keywords=("content studio", "instagram", "reels", "carousel", "caption", "search ads", "tanglish", "tamil", "english", "tone", "variations", "hashtags"),
        content=(
            "**AI Content Studio** (`/content`, `backend/app/routers/content.py`, `backend/app/services/content_studio_engine.py`) adapts dynamically:\n"
            "- **8 Platforms:** `Search Ads`, `Instagram`, `Facebook`, `YouTube`, `LinkedIn`, `TikTok`, `Email`, `Blog / Web`.\n"
            "- **Dynamic Formats & Brief Fields:** Selecting a platform filters available formats (e.g., Instagram → `Reels Script`, `Single Image Post`, `Carousel Content`, `Caption`, `Hashtags`, `Story Content`; Search Ads → `Ad Headlines`, `Ad Descriptions`, `Keyword Suggestions`, `Call-to-Action Variations`, `Responsive Search Ad Copy` with `<=30` char headline and `<=90` char description counters). Brief inputs dynamically change (video duration/hook style for scripts, slide count/topic for carousels, etc.).\n"
            "- **3 Languages:** `English`, `Tanglish` (natural conversational Tamil-English mix), and `Tamil` (Tamil script `தமிழ்`).\n"
            "- **15 Tones:** `Professional`, `Friendly`, `Conversational`, `Persuasive`, `Creative`, `Informative`, `Educational`, `Humorous`, `Inspirational`, `Luxury / Premium`, `Bold`, `Emotional`, `Corporate`, `Minimalist`, `Storytelling` (plus optional secondary tones).\n"
            "- **Lengths & Variations:** `Short`, `Medium`, `Long` and `1`, `2`, `3`, or `5` distinct variations rendered as structured cards (slide-by-slide carousels, scene-by-scene scripts, separated captions/CTAs/hashtags), with Copy, Edit, Regenerate, Save, Export (`.md`/`.txt`/`.json`), and Send to Calendar."
        ),
        routes=("/content", "/calendar"),
        endpoints=("GET /api/content/catalog", "POST /api/content/generate", "POST /api/content", "GET /api/content/{id}/export"),
    ),
    KnowledgeChunk(
        id="campaign-studio-intel",
        category="modules",
        title="Campaign Manager, AI Marketing Studio, Calendar, Audience & Competitors",
        keywords=("create campaign", "campaign manager", "marketing studio", "strategy", "calendar", "audience", "competitor", "swot", "reports"),
        content=(
            "Core workspace planning & tracking modules:\n"
            "- **How to create a campaign:** Go to **Campaign Manager (`/campaigns`)** → click **New Campaign** (`POST /api/campaigns`), or generate a 14-section strategy in **AI Marketing Studio (`/studio`)** (`POST /api/studio/generate`) and click **Convert to Campaign** (`POST /api/studio/strategies/{id}/convert-to-campaign`). Click any campaign for `/campaigns/:id` daily metrics.\n"
            "- **Content Calendar (`/calendar`):** Local drag-and-drop schedule (`GET/POST/PUT/DELETE /api/calendar`). Never auto-publishes externally without future integrations.\n"
            "- **Audience Intelligence (`/audience`):** Segment CRUD, age/geo distribution, active hours, and personas (`/api/intelligence/audience`).\n"
            "- **Competitor Research (`/competitors`):** SWOT matrix, Share-of-Voice comparison, and AI counter-insights (`/api/intelligence/competitors`).\n"
            "- **Reports (`/reports`):** Generates 8 workspace report categories with ReportLab PDF and CSV export (`/api/reports/generate`)."
        ),
        routes=("/studio", "/campaigns", "/calendar", "/audience", "/competitors", "/reports"),
        endpoints=("POST /api/campaigns", "POST /api/studio/generate", "POST /api/studio/strategies/{id}/convert-to-campaign", "POST /api/reports/generate"),
    ),
    KnowledgeChunk(
        id="security-auth-rbac",
        category="security_auth",
        title="Authentication, JWT, Encryption, Database Schema & RBAC",
        keywords=("security", "jwt", "auth", "authentication", "password", "refresh token", "logout", "rbac", "roles", "workspace isolation", "encryption", "database", "alembic", "migrations", "tables"),
        content=(
            "Security & persistence architecture (`app/auth.py`, `app/security.py`, `app/models.py`):\n"
            "- **Passwords:** `PBKDF2-HMAC-SHA256` (`310,000` iterations) with per-user salts and automatic legacy hash upgrades.\n"
            "- **Tokens & Sessions:** Short-lived JWT access tokens (`sub`, `email`, `jti`, `sid`) + hashed refresh tokens stored in `user_sessions`, refresh token rotation with reuse detection, `revoked_tokens` table, `/api/auth/logout`, and `/api/auth/logout-all`.\n"
            "- **Rate Limiting & Headers:** Sliding-window limits on `/api/auth/login` (`10/300s`) and `/api/auth/register` (`5/300s`), plus `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Cache-Control: no-store` on auth responses.\n"
            "- **Workspace Isolation & RBAC:** Workspaces are scoped via `resolve_workspace_access`. Non-members get `404`; active team members enforce 5 roles (`Admin`, `Manager`, `Marketer`, `Analyst`, `Viewer`) returning `403` when unauthorized.\n"
            "- **Encrypted Keys:** `WorkspaceSetting.ai_api_key` is encrypted at rest via Fernet (`cryptography`) and masked (`••••last4`) in responses.\n"
            "- **Database & Migrations:** 22 persistent tables managed via Alembic (`backend/alembic/versions/0001..0004`) and `backend/migrate.py` with automatic SQLite backups."
        ),
        routes=("/login", "/settings"),
        endpoints=("POST /api/auth/login", "POST /api/auth/register", "POST /api/auth/refresh", "POST /api/auth/logout", "POST /api/auth/logout-all", "GET /api/workspace/settings"),
    ),
    KnowledgeChunk(
        id="ai-providers",
        category="troubleshooting",
        title="Local Intelligence Engine vs Live LLM Provider Configuration",
        keywords=("ai provider", "openai", "gemini", "local engine", "api key", "llm", "configure", "settings", "slow", "taking time", "integrations"),
        content=(
            "MARKETMIND AI supports two execution modes (`backend/app/services/ai_service.py`):\n"
            "1. **Local Intelligence Engine (`local_engine`):** Deterministic, input-driven engine active by default (`AI_PROVIDER=none`) — works immediately without external API keys.\n"
            "2. **Live LLM Mode (`live_llm:openai`, `live_llm:gemini`, `live_llm:openai_compatible`):** Configured per-workspace in **Settings → Integrations** (encrypted in DB) or globally in `backend/.env`.\n"
            "- **How to configure:** Open **Settings → Integrations**, select `OpenAI`, `Google Gemini`, or `OpenAI-Compatible Endpoint`, enter Model Name (`gpt-4o-mini` / `gemini-2.0-flash`) and API key, then click **Save AI Configuration**.\n"
            "- **Fallback behavior:** If an external provider returns an HTTP error or times out (30s timeout), the system logs a sanitized warning (without exposing keys) and falls back cleanly to the Local Intelligence Engine."
        ),
        routes=("/settings",),
        endpoints=("GET /api/workspace/settings", "PUT /api/workspace/settings"),
    ),
    KnowledgeChunk(
        id="troubleshooting-errors",
        category="troubleshooting",
        title="Troubleshooting Common Errors (Uploads, Auth, API, Agents)",
        keywords=("error", "fail", "failed", "upload fail", "500", "422", "401", "403", "429", "404", "troubleshoot", "problem", "why"),
        content=(
            "Common troubleshooting steps in MARKETMIND AI:\n"
            "- **Report upload failed (`422`):** Check that the file is `.csv`, `.xlsx`, or a text-based tabular `.pdf` (scanned image PDFs cannot extract tables), <= 5 MB, contains a Campaign column + at least one numeric metric (or use Step 2 Manual Column Mapping), has valid non-negative numbers/dates, and uses one currency.\n"
            "- **Report upload (`503`):** Ensure `openpyxl` (for `.xlsx`) and `pypdf` (for `.pdf`) are installed in `backend/.venv`.\n"
            "- **401 Unauthorized:** Access token expired or revoked; the frontend automatically attempts `/api/auth/refresh` or redirects to `/login`.\n"
            "- **403 Forbidden:** Your workspace role (`Viewer` or `Analyst`) does not permit that mutation (e.g., `Viewer` cannot create campaigns; only `Admin`/`Manager` can approve optimizations; `Admin` manages workspace settings).\n"
            "- **429 Too Many Requests:** Login/registration rate limit triggered; wait for the `Retry-After` window (5 minutes).\n"
            "- **Slow AI workflows:** Long multi-agent runs execute asynchronously when `run_in_background=true` (`202 Accepted`) and update progressively via polling."
        ),
        routes=("/campaign-optimization", "/agents", "/settings"),
        endpoints=("GET /api/health", "POST /api/auth/refresh"),
    ),
    KnowledgeChunk(
        id="proposed-aws-jenkins",
        category="deployment",
        title="Proposed AWS Cloud Architecture, Docker & Jenkins CI/CD (Not Deployed)",
        keywords=("aws", "cloud", "jenkins", "ci/cd", "pipeline", "docker", "ecs", "fargate", "ecr", "rds", "vpc", "alb", "route 53", "acm", "secrets manager", "cloudwatch", "deployment"),
        content=(
            "**Local Containerization (Verified Definitions):** `backend/Dockerfile`, `frontend/Dockerfile` (Nginx), and `docker-compose.yml` (PostgreSQL + FastAPI + Nginx) are included in the repository.\n"
            "**Proposed Cloud & CI/CD Architecture (Design Target — NOT currently deployed or live-provisioned):**\n"
            "- **AWS Infrastructure:** Amazon VPC with Public Subnets (Application Load Balancer) and Private Subnets (Amazon ECS Fargate services + Amazon RDS PostgreSQL), Amazon ECR for container images, Amazon Route 53 + AWS Certificate Manager (ACM) for TLS, AWS Secrets Manager for `SECRET_KEY`/DB/LLM secrets, and Amazon CloudWatch for structured JSON logs.\n"
            "- **Jenkins 6-Stage Pipeline (`Jenkinsfile`):** `1. Source Checkout` → `2. Build & Verify` (`pytest` + `npm run build`) → `3. Docker Build` → `4. Push to ECR` → `5. Rolling Deploy` (ECS) → `6. Health Probe` (`/api/health`)."
        ),
        endpoints=("GET /api/health",),
    ),
    KnowledgeChunk(
        id="known-limitations",
        category="architecture",
        title="Known Limitations & Standalone Transparency Boundaries",
        keywords=("limitation", "limitations", "live ads", "google ads api", "meta ads api", "connected", "demo data", "simulated"),
        content=(
            "Important system boundaries:\n"
            "- **No Live Ad Account Publishing/Sync:** `GET /api/campaigns/connectors` (`backend/app/services/ad_connectors.py`) provides extensible `GoogleAdsConnector` and `MetaAdsConnector` interfaces, both reporting `connected: false` (`csv_xlsx_import_only`). Real ad data enters through CSV/XLSX/tabular PDF uploads in Ad Report Analyzer or manual metric logging.\n"
            "- **Calendar Scheduling:** Events in **Content Calendar** are local workspace records and do not auto-publish to Instagram, Facebook, LinkedIn, or TikTok.\n"
            "- **Demo Data Flagging:** Seeded sample campaigns, audiences, competitors, and strategies carry `is_demo: true` (gated by `DEMO_MODE`) and are clearly badged separately from user-created and imported report data."
        ),
        routes=("/settings", "/campaign-optimization", "/calendar"),
        endpoints=("GET /api/campaigns/connectors", "GET /api/health"),
    ),
)

SUGGESTED_QUESTIONS = [
    "Explain MARKETMIND AI architecture.",
    "How does the eight-agent system work?",
    "Analyze my latest campaign.",
    "How can I improve my ROAS?",
    "How do I generate Instagram Reels content?",
    "Explain all platform modules.",
    "How do I upload a campaign report?",
    "Explain the campaign optimization workflow.",
]

COPILOT_IDENTITY = {
    "name": "MARKETMIND Copilot",
    "subtitle": "Your AI Marketing & Platform Intelligence Assistant",
    "greeting": (
        "Hello! I'm MARKETMIND Copilot. I can help you understand the platform, "
        "analyze your marketing activities, explain campaign performance and guide you "
        "through every feature of MARKETMIND AI."
    ),
    "suggested_questions": SUGGESTED_QUESTIONS,
}

_STOPWORDS = {
    "the", "is", "are", "was", "were", "a", "an", "and", "or", "in", "on", "to", "for",
    "of", "with", "how", "what", "why", "which", "when", "where", "do", "does", "can",
    "i", "my", "me", "we", "our", "you", "your", "it", "this", "that", "about", "explain",
    "tell", "show", "give", "please", "all",
}


def _tokenize(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9_]+", (text or "").lower()) if len(t) > 1 and t not in _STOPWORDS]


def detect_intents(query: str) -> set[str]:
    q = (query or "").lower()
    intents: set[str] = set()
    if any(w in q for w in ("my campaign", "latest campaign", "compare my", "highest roas", "highest cpc", "my roas", "my cpc", "my ctr", "my data", "my report", "latest uploaded", "summarize my", "improve my campaign", "workspace")):
        intents.add("workspace_data")
    if any(w in q for w in ("uploaded report", "latest report", "summarize my latest uploaded")):
        intents.add("report_summary")
    if any(w in q for w in ("architecture", "tech stack", "fastapi", "react", "database", "tables", "alembic", "schema", "endpoints", "limitation")):
        intents.add("architecture")
    if any(w in q for w in ("agent", "orchestrator", "research agent", "strategy agent", "audience agent", "content agent", "analytics agent", "prediction agent", "optimization agent")):
        intents.add("agents")
    if any(w in q for w in ("14 module", "modules", "capabilities", "create a campaign", "calendar", "competitor")):
        intents.add("modules")
    if any(w in q for w in ("roas", "roi", "ctr", "cpc", "cpm", "cpa", "cvr", "formula", "difference between")):
        intents.add("kpi")
    if any(w in q for w in ("upload", "report analyzer", "csv", "xlsx", "pdf", "column mapping", "optimization workflow", "campaign optimization")):
        intents.add("report_analyzer")
    if any(w in q for w in ("content studio", "instagram", "reels", "carousel", "tanglish", "tamil", "search ads", "hashtags", "tone")):
        intents.add("content_studio")
    if any(w in q for w in ("jwt", "auth", "security", "rbac", "role", "permission", "encrypt", "password", "refresh", "session")):
        intents.add("security_auth")
    if any(w in q for w in ("aws", "jenkins", "docker", "deploy", "ec2", "ecs", "fargate", "rds", "vpc", "ci/cd")):
        intents.add("deployment")
    if any(w in q for w in ("fail", "error", "troubleshoot", "taking time", "slow", "configure", "401", "403", "422", "500")):
        intents.add("troubleshooting")
    if not intents:
        intents.add("general")
    return intents


def retrieve_knowledge(query: str, top_k: int = 4) -> list[dict]:
    q_low = (query or "").lower()
    tokens = _tokenize(query)
    intents = detect_intents(query)
    scored: list[tuple[float, KnowledgeChunk]] = []

    for chunk in KNOWLEDGE_BASE:
        score = 0.0
        if chunk.category in intents:
            score += 3.5
        title_low = chunk.title.lower()
        body_low = chunk.content.lower()

        for kw in chunk.keywords:
            if kw in q_low:
                score += 4.0 if " " in kw else 2.2
        for tok in tokens:
            if tok in title_low:
                score += 2.0
            tf = body_low.count(tok)
            if tf > 0:
                score += 1.2 * (1.0 + math.log(tf))
        if score > 0:
            scored.append((round(score, 2), chunk))

    scored.sort(key=lambda x: x[0], reverse=True)
    if not scored:
        # Default fallback to architecture + modules overview
        defaults = [KNOWLEDGE_BASE[0], KNOWLEDGE_BASE[1]]
        return [
            {
                "id": c.id,
                "category": c.category,
                "title": c.title,
                "score": 1.0,
                "content": c.content,
                "routes": list(c.routes),
                "endpoints": list(c.endpoints),
            }
            for c in defaults[:top_k]
        ]

    return [
        {
            "id": c.id,
            "category": c.category,
            "title": c.title,
            "score": sc,
            "content": c.content,
            "routes": list(c.routes),
            "endpoints": list(c.endpoints),
        }
        for sc, c in scored[:top_k]
    ]
