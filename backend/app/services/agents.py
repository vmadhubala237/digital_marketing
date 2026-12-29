import concurrent.futures
from datetime import datetime, timezone
import logging
import time
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session, sessionmaker

from app.models import (
    AgentLog,
    AgentRun,
    AgentTask,
    AudienceSegment,
    Competitor,
    Notification,
    Workspace,
    WorkspaceSetting,
)
from app.services.ai_service import (
    describe_ai_mode,
    generate_content_assets,
    generate_marketing_strategy,
)
from app.services.analytics import aggregate_analytics

logger = logging.getLogger("marketmind.agents")

DEFAULT_AGENT_TIMEOUT_SECONDS = 45.0
DEFAULT_AGENT_MAX_RETRIES = 1


def utcnow():
    return datetime.now(timezone.utc)


AGENT_DEFINITIONS = [
    {
        "key": "orchestrator",
        "name": "Master Orchestrator Agent",
        "description": "Parses requests, decomposes marketing objectives, routes subtasks across agents, and synthesizes final outputs.",
        "order": 1,
        "depends_on": [],
    },
    {
        "key": "research",
        "name": "Research Agent",
        "description": "Analyzes workspace business profile, market positioning, and tracked competitor landscape.",
        "order": 2,
        "depends_on": ["orchestrator"],
    },
    {
        "key": "strategy",
        "name": "Strategy Agent",
        "description": "Translates research into channel strategy, funnel stages, objectives, and budget allocation.",
        "order": 3,
        "depends_on": ["orchestrator", "research", "audience", "analytics"],
    },
    {
        "key": "audience",
        "name": "Audience Agent",
        "description": "Profiles target segments, customer personas, engagement propensity, and targeting recommendations.",
        "order": 4,
        "depends_on": ["orchestrator"],
    },
    {
        "key": "content",
        "name": "Content Agent",
        "description": "Generates platform-ready ad copy, social hooks, scripts, and hashtags from the strategy.",
        "order": 5,
        "depends_on": ["orchestrator", "strategy", "audience"],
    },
    {
        "key": "analytics",
        "name": "Analytics Agent",
        "description": "Audits live campaign metrics, calculates KPIs (CTR, CPC, CPA, ROAS, ROI), and spots trends.",
        "order": 6,
        "depends_on": ["orchestrator"],
    },
    {
        "key": "prediction",
        "name": "Prediction Agent",
        "description": "Forecasts directional campaign outcomes and risks using historical variance with explicit uncertainty notes.",
        "order": 7,
        "depends_on": ["orchestrator", "analytics"],
    },
    {
        "key": "optimization",
        "name": "Optimization Agent",
        "description": "Produces prioritized budget, targeting, and creative improvement proposals awaiting human approval.",
        "order": 8,
        "depends_on": ["orchestrator", "analytics", "prediction", "content"],
    },
]

AGENT_MAP = {a["key"]: a for a in AGENT_DEFINITIONS}
AGENT_DEPENDENCIES: dict[str, list[str]] = {a["key"]: list(a["depends_on"]) for a in AGENT_DEFINITIONS}


# ---------- Structured Agent Input / Output Contracts ----------
class AgentOutputBase(BaseModel):
    model_config = ConfigDict(extra="allow")
    summary: str = Field(..., min_length=3)


class OrchestratorOutput(AgentOutputBase):
    request_received: str
    business: str
    industry: str
    routed_pipeline: list[str]
    execution_waves: list[list[str]]
    coordination_mode: str


class ResearchOutput(AgentOutputBase):
    market_context: str
    competitor_snapshot: list[dict[str, Any]]
    key_gaps: list[str]
    data_note: str


class StrategyOutput(AgentOutputBase):
    generation_mode: str
    budget_allocation: list[dict[str, Any]]
    content_pillars: list[dict[str, Any]]
    expected_kpi_targets: dict[str, Any]


class AudienceOutput(AgentOutputBase):
    segments: list[dict[str, Any]]
    targeting_recommendations: list[str]
    data_note: str


class ContentOutput(AgentOutputBase):
    generation_mode: str
    platform: str
    variations: list[str]
    hashtags: list[str]


class AnalyticsOutput(AgentOutputBase):
    kpis: dict[str, Any]
    platform_count: int
    has_demo_data: bool


class PredictionOutput(AgentOutputBase):
    forecast_30d: dict[str, Any]
    risks: list[str]
    uncertainty_note: str


class OptimizationOutput(AgentOutputBase):
    recommendations: list[str]
    auto_applied: bool = False
    safety_notice: str


AGENT_OUTPUT_CONTRACTS: dict[str, type[AgentOutputBase]] = {
    "orchestrator": OrchestratorOutput,
    "research": ResearchOutput,
    "strategy": StrategyOutput,
    "audience": AudienceOutput,
    "content": ContentOutput,
    "analytics": AnalyticsOutput,
    "prediction": PredictionOutput,
    "optimization": OptimizationOutput,
}


def validate_agent_output(agent_key: str, raw_output: dict[str, Any]) -> dict[str, Any]:
    contract = AGENT_OUTPUT_CONTRACTS.get(agent_key, AgentOutputBase)
    validated = contract.model_validate(raw_output)
    return validated.model_dump()


def build_execution_waves(selected_keys: list[str]) -> list[list[str]]:
    """Compute dependency-respecting execution waves across the selected agents."""
    selected_set = set(selected_keys)
    remaining = [k for k in (a["key"] for a in AGENT_DEFINITIONS) if k in selected_set]
    completed: set[str] = set()
    waves: list[list[str]] = []

    while remaining:
        ready = [
            k
            for k in remaining
            if all((dep not in selected_set) or (dep in completed) for dep in AGENT_DEPENDENCIES.get(k, []))
        ]
        if not ready:
            # Break theoretical cycles safely by picking the next defined key
            ready = [remaining[0]]
        waves.append(ready)
        completed.update(ready)
        remaining = [k for k in remaining if k not in completed]
    return waves


def _log(db: Session, run_id: int, agent_key: str, level: str, message: str) -> None:
    db.add(AgentLog(run_id=run_id, agent_key=agent_key, level=level, message=message))


def _build_workspace_snapshot(
    db: Session,
    workspace: Workspace,
    ws_settings: Optional[WorkspaceSetting],
) -> dict[str, Any]:
    """Read workspace context on the DB-owning thread so parallel wave threads never touch SQLite connections."""
    competitors = db.query(Competitor).filter(Competitor.workspace_id == workspace.id).all()
    segments = db.query(AudienceSegment).filter(AudienceSegment.workspace_id == workspace.id).all()
    analytics_data = aggregate_analytics(db, workspace.id)
    return {
        "workspace": {
            "id": workspace.id,
            "business_name": workspace.business_name,
            "industry": workspace.industry,
            "description": workspace.description or "",
        },
        "ws_settings": ws_settings,
        "competitors": [
            {
                "name": c.name,
                "engagement_rate": c.engagement_rate,
                "posting_frequency": c.posting_frequency,
                "strength": (c.strengths or ["Not specified"])[0],
                "weakness": (c.weaknesses or ["Not specified"])[0],
                "is_demo": c.is_demo,
            }
            for c in competitors[:6]
        ],
        "competitor_count": len(competitors),
        "segments": [
            {
                "name": s.name,
                "size_estimate": s.size_estimate,
                "age_range": s.age_range,
                "engagement_rate": s.engagement_rate,
                "conversion_propensity": s.conversion_propensity,
                "preferred_platforms": s.preferred_platforms,
                "is_demo": s.is_demo,
            }
            for s in segments[:5]
        ],
        "segment_count": len(segments),
        "analytics": analytics_data,
    }


def _execute_agent_from_snapshot(
    agent_key: str,
    user_request: str,
    snapshot: dict[str, Any],
    shared_state: dict[str, Any],
) -> dict[str, Any]:
    ws = snapshot["workspace"]
    ws_settings = snapshot["ws_settings"]
    selected_keys = shared_state.get("selected_keys", [])

    if agent_key == "orchestrator":
        plan = [a["key"] for a in AGENT_DEFINITIONS if a["key"] in selected_keys and a["key"] != "orchestrator"]
        waves = build_execution_waves(selected_keys)
        out = {
            "summary": f"Decomposed request for {ws['business_name']} into {len(plan)} coordinated subtasks across {len(waves)} execution waves.",
            "request_received": user_request,
            "business": ws["business_name"],
            "industry": ws["industry"],
            "routed_pipeline": plan,
            "execution_waves": waves,
            "coordination_mode": "dependency_aware_dag_handoff",
        }
        return validate_agent_output(agent_key, out)

    if agent_key == "research":
        comps = snapshot["competitors"]
        count = snapshot["competitor_count"]
        out = {
            "summary": f"Analyzed {ws['business_name']} ({ws['industry']}) against {count} tracked competitor(s).",
            "market_context": ws["description"] or f"{ws['business_name']} operates in {ws['industry']}.",
            "competitor_snapshot": comps,
            "key_gaps": [
                "Differentiate with clearer ROI proof and transparent messaging.",
                "Capture mid-funnel intent through educational video and comparison assets.",
            ] if comps else ["No competitors added yet — add competitors in Competitor Research for deeper benchmarking."],
            "data_note": "Includes simulated demo records" if any(c["is_demo"] for c in comps) else "Workspace data",
        }
        return validate_agent_output(agent_key, out)

    if agent_key == "audience":
        segs = snapshot["segments"]
        count = snapshot["segment_count"]
        out = {
            "summary": f"Evaluated {count} audience segment(s) with estimated propensity scores.",
            "segments": segs,
            "targeting_recommendations": [
                "Prioritize highest conversion-propensity segment for bottom-funnel retargeting.",
                "Exclude recent converters from prospecting pools to protect CPA.",
            ],
            "data_note": "Estimated / simulated audience intelligence" if any(s["is_demo"] for s in segs) else "Workspace segment data",
        }
        return validate_agent_output(agent_key, out)

    if agent_key == "analytics":
        analytics = snapshot["analytics"]
        k = analytics["kpis"]
        out = {
            "summary": (
                f"Audited {k['total_campaigns']} campaign(s): ${k['spend']:,.2f} spend, "
                f"{k['conversions']} conversions, {k['ctr']}% CTR, {k['roas']}x ROAS, {k['roi']}% ROI."
            ),
            "kpis": k,
            "top_campaign": analytics["top_campaigns"][0]["name"] if analytics["top_campaigns"] else None,
            "platform_count": len(analytics["platform_breakdown"]),
            "has_demo_data": analytics["has_demo_data"],
        }
        return validate_agent_output(agent_key, out)

    if agent_key == "strategy":
        analytics_preview = snapshot["analytics"]
        budget = max(float(analytics_preview["kpis"].get("total_budget") or 10000), 2500.0)
        audience_segs = shared_state.get("audience", {}).get("segments", [])
        audience_label = audience_segs[0]["name"] if audience_segs else f"{ws['industry']} decision-makers"
        inputs = {
            "business_name": ws["business_name"],
            "industry": ws["industry"],
            "product_name": f"{ws['business_name']} Growth Initiative",
            "product_description": user_request,
            "target_audience": audience_label,
            "target_location": "Primary target markets",
            "marketing_objective": shared_state.get("objective", "Conversions & ROAS"),
            "campaign_budget": budget,
            "campaign_duration": "30 Days",
            "preferred_platforms": [p["platform"] for p in analytics_preview["platform_breakdown"][:4]] or ["Search Ads", "Instagram", "LinkedIn"],
            "brand_tone": "Confident & Analytical",
            "content_language": "English",
            "competitor_info": ", ".join(c["name"] for c in shared_state.get("research", {}).get("competitor_snapshot", [])[:3]),
        }
        strat, mode = generate_marketing_strategy(inputs, ws_settings)
        out = {
            "summary": f"Built tailored strategy for {ws['business_name']} across {len(strat.get('budget_allocation', []))} channels.",
            "generation_mode": mode,
            "marketing_strategy": strat.get("marketing_strategy"),
            "budget_allocation": strat.get("budget_allocation", []),
            "content_pillars": strat.get("content_pillars", []),
            "expected_kpi_targets": strat.get("expected_kpi_targets", {}),
        }
        return validate_agent_output(agent_key, out)

    if agent_key == "prediction":
        an = shared_state.get("analytics") or snapshot["analytics"]
        k = an.get("kpis", {})
        cur_conv = int(k.get("conversions", 0))
        cur_spend = float(k.get("spend", 0))
        cur_roas = float(k.get("roas", 0))
        out = {
            "summary": f"Projected next 30-day directional range: {int(cur_conv * 1.05)}–{int(cur_conv * 1.22)} conversions.",
            "forecast_30d": {
                "projected_conversions_low": int(round(cur_conv * 1.05)),
                "projected_conversions_high": int(round(max(cur_conv * 1.22, cur_conv + 2))),
                "projected_spend": round(cur_spend * 1.08, 2),
                "projected_roas_range": f"{round(cur_roas * 0.96, 2)}x – {round(cur_roas * 1.18, 2)}x",
                "confidence": "Moderate (65%)" if cur_conv >= 20 else "Low (limited historical data)",
            },
            "risks": [
                "Creative fatigue if top ads run unchanged past 14–21 days.",
                "Auction CPC volatility during seasonal peaks.",
            ],
            "uncertainty_note": "Forecasts are directional statistical estimates based on current stored records — not guarantees.",
        }
        return validate_agent_output(agent_key, out)

    if agent_key == "content":
        strat = shared_state.get("strategy", {})
        audience_segs = shared_state.get("audience", {}).get("segments", [])
        audience_label = audience_segs[0]["name"] if audience_segs else f"{ws['industry']} buyers"
        top_plat = (
            strat.get("budget_allocation", [{}])[0].get("platform", "Instagram")
            if strat.get("budget_allocation")
            else "Instagram"
        )
        asset, mode = generate_content_assets(
            {
                "product_service": ws["business_name"],
                "content_type": "Responsive Search Ad Copy" if top_plat == "Search Ads" else "Caption",
                "target_audience": audience_label,
                "platform": top_plat,
                "brand_tone": "Professional",
                "language": "English",
                "content_length": "Medium",
                "marketing_objective": "Conversions",
                "keywords": f"{ws['industry']}, {ws['business_name']}, ROI",
                "variations_count": 2,
            },
            ws_settings,
        )
        out = {
            "summary": f"Generated {len(asset.get('variations', []))} {top_plat} creative variation(s) aligned to strategy.",
            "generation_mode": mode,
            "platform": top_plat,
            "primary_copy": asset.get("primary"),
            "variations": asset.get("variations", []),
            "hashtags": asset.get("hashtags", []),
        }
        return validate_agent_output(agent_key, out)

    if agent_key == "optimization":
        an = snapshot["analytics"]
        camps = an.get("campaigns", [])
        ranked = sorted([c for c in camps if c["metrics"]["impressions"] > 0], key=lambda x: x["metrics"]["roas"], reverse=True)
        recs = []
        if len(ranked) >= 2:
            best, worst = ranked[0], ranked[-1]
            recs.append(f"Reallocate 15% marginal budget from '{worst['name']}' ({worst['metrics']['roas']}x ROAS) toward '{best['name']}' ({best['metrics']['roas']}x ROAS).")
        if ranked:
            recs.append(f"Launch A/B creative test on '{ranked[0]['platform']}' using Content Agent's new hook variations.")
        pred_risks = shared_state.get("prediction", {}).get("risks", [])
        if pred_risks:
            recs.append(f"Mitigate forecast risk: {pred_risks[0]}")
        recs.append("Separate 7-day retargeting pools from cold prospecting to tighten CPA.")
        out = {
            "summary": f"Prepared {len(recs)} actionable optimization proposals awaiting human approval.",
            "recommendations": recs,
            "auto_applied": False,
            "safety_notice": "No external campaigns or budgets were modified. Review and approve before execution.",
        }
        return validate_agent_output(agent_key, out)

    raise ValueError(f"Unknown agent key: {agent_key}")


def _execute_single_agent(
    agent_key: str,
    user_request: str,
    workspace: Workspace,
    ws_settings: Optional[WorkspaceSetting],
    shared_state: dict[str, Any],
    db: Session,
) -> dict[str, Any]:
    """Compatibility wrapper for single-agent execution/testing."""
    snapshot = _build_workspace_snapshot(db, workspace, ws_settings)
    return _execute_agent_from_snapshot(agent_key, user_request, snapshot, shared_state)


def _run_with_timeout_and_retry(
    agent_key: str,
    user_request: str,
    snapshot: dict[str, Any],
    shared_state_copy: dict[str, Any],
    timeout_seconds: float = DEFAULT_AGENT_TIMEOUT_SECONDS,
    max_retries: int = DEFAULT_AGENT_MAX_RETRIES,
) -> tuple[dict[str, Any], int, float]:
    """Execute one agent with timeout & transient retry; returns (output, attempts, duration_ms)."""
    last_exc: Optional[Exception] = None
    started = time.perf_counter()
    for attempt in range(1, max_retries + 2):
        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(
                    _execute_agent_from_snapshot,
                    agent_key,
                    user_request,
                    snapshot,
                    shared_state_copy,
                )
                output = future.result(timeout=timeout_seconds)
            duration_ms = round((time.perf_counter() - started) * 1000.0, 2)
            return output, attempt, duration_ms
        except concurrent.futures.TimeoutError:
            last_exc = TimeoutError(f"Agent '{agent_key}' timed out after {timeout_seconds}s.")
        except Exception as exc:
            last_exc = exc
        if attempt <= max_retries:
            time.sleep(min(0.15 * attempt, 0.5))
    assert last_exc is not None
    raise last_exc


def create_agent_run_record(
    db: Session,
    workspace: Workspace,
    ws_settings: Optional[WorkspaceSetting],
    user_request: str,
    objective: str = "Full Campaign Intelligence",
    selected_agents: Optional[list[str]] = None,
    require_approval_gate: bool = True,
) -> tuple[AgentRun, list[str]]:
    valid_keys = [a["key"] for a in AGENT_DEFINITIONS]
    if selected_agents:
        keys = [k for k in valid_keys if k in selected_agents or k == "orchestrator"]
    else:
        keys = valid_keys

    ai_meta = describe_ai_mode(ws_settings)
    run = AgentRun(
        workspace_id=workspace.id,
        user_request=user_request,
        objective=objective,
        status="Running",
        selected_agents=keys,
        generation_mode=ai_meta["mode"],
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    for order, key in enumerate(keys, start=1):
        defn = AGENT_MAP[key]
        t = AgentTask(
            run_id=run.id,
            agent_key=key,
            agent_name=defn["name"],
            sequence_order=order,
            status="Idle",
            progress=0,
            current_task="Queued in orchestrator pipeline",
            requires_approval=(key == "optimization" and require_approval_gate),
        )
        db.add(t)
    _log(
        db,
        run.id,
        "orchestrator",
        "INFO",
        f"Queued workflow #{run.id} with {len(keys)} agents ({ai_meta['mode']}, model={ai_meta['model']}).",
    )
    db.commit()
    db.refresh(run)
    return run, keys


def execute_agent_run(
    db: Session,
    run: AgentRun,
    workspace: Workspace,
    ws_settings: Optional[WorkspaceSetting],
    timeout_seconds: float = DEFAULT_AGENT_TIMEOUT_SECONDS,
    max_retries: int = DEFAULT_AGENT_MAX_RETRIES,
) -> AgentRun:
    keys = list(run.selected_agents or [t.agent_key for t in run.tasks])
    waves = build_execution_waves(keys)
    snapshot = _build_workspace_snapshot(db, workspace, ws_settings)
    shared_state: dict[str, Any] = {"selected_keys": keys, "objective": run.objective}
    final_bundle: dict[str, Any] = {}
    task_map = {t.agent_key: t for t in run.tasks}
    waiting_approval = False
    failed = False

    for wave_idx, wave_keys in enumerate(waves, start=1):
        if len(wave_keys) > 1:
            _log(
                db,
                run.id,
                "orchestrator",
                "INFO",
                f"Executing wave {wave_idx} in parallel: {', '.join(wave_keys)}.",
            )
        for key in wave_keys:
            t = task_map.get(key)
            if t:
                t.status = "Running"
                t.started_at = utcnow()
                t.progress = 35
                t.current_task = f"Processing context for {workspace.business_name}..."
        db.commit()

        # Execute wave agents concurrently when wave has >1 independent tasks
        results: dict[str, tuple[Optional[dict[str, Any]], int, float, Optional[Exception]]] = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(wave_keys)) as pool:
            future_map = {
                key: pool.submit(
                    _run_with_timeout_and_retry,
                    key,
                    run.user_request,
                    snapshot,
                    dict(shared_state),
                    timeout_seconds,
                    max_retries,
                )
                for key in wave_keys
            }
            for key in wave_keys:
                try:
                    output, attempts, duration_ms = future_map[key].result()
                    results[key] = (output, attempts, duration_ms, None)
                except Exception as exc:
                    results[key] = (None, max_retries + 1, 0.0, exc)

        for key in wave_keys:
            t = task_map.get(key)
            output, attempts, duration_ms, exc = results[key]
            if exc is not None or output is None:
                failed = True
                if t:
                    t.status = "Failed"
                    t.error_message = str(exc)
                    t.current_task = "Execution failed — ready for retry"
                    t.input_context = {
                        "objective": run.objective,
                        "depends_on": [d for d in AGENT_DEPENDENCIES.get(key, []) if d in keys],
                        "attempts": attempts,
                    }
                _log(db, run.id, key, "ERROR", f"{AGENT_MAP[key]['name']} error after {attempts} attempt(s): {exc}")
                continue

            shared_state[key] = output
            final_bundle[key] = output
            if t:
                t.input_context = {
                    "objective": run.objective,
                    "depends_on": [d for d in AGENT_DEPENDENCIES.get(key, []) if d in keys],
                    "upstream_agents": [k for k in shared_state.keys() if k in AGENT_MAP and k != key],
                    "attempts": attempts,
                    "duration_ms": duration_ms,
                }
                t.output_data = output
                t.progress = 100
                if t.requires_approval:
                    t.status = "Waiting for Approval"
                    t.current_task = "Optimization proposal ready — awaiting human approval"
                    waiting_approval = True
                    _log(db, run.id, key, "WARNING", f"{t.agent_name} paused at human approval gate ({duration_ms} ms).")
                else:
                    t.status = "Completed"
                    t.completed_at = utcnow()
                    t.current_task = output.get("summary", "Completed")[:250]
                    _log(db, run.id, key, "SUCCESS", f"{output.get('summary', t.agent_name)} ({duration_ms} ms)")

        db.commit()
        if failed:
            run.status = "Failed"
            break

    run.final_output = {
        "executive_summary": (
            f"Coordinated {len(final_bundle)} agents across {len(waves)} dependency waves for '{run.user_request}'. "
            + (
                "Workflow halted on failure — retry failed task to resume."
                if failed
                else (
                    "Optimization proposals are waiting for your approval."
                    if waiting_approval
                    else "All tasks finished successfully."
                )
            )
        ),
        "execution_waves": waves,
        "agents_output": final_bundle,
    }
    if not failed:
        run.status = "Waiting for Approval" if waiting_approval else "Completed"
        if not waiting_approval:
            run.completed_at = utcnow()

    db.add(Notification(
        workspace_id=workspace.id,
        category="AI",
        title=f"Agent Workflow #{run.id}: {run.status}",
        message=run.final_output["executive_summary"],
    ))
    db.commit()
    db.refresh(run)
    return run


def run_multi_agent_workflow(
    db: Session,
    workspace: Workspace,
    ws_settings: Optional[WorkspaceSetting],
    user_request: str,
    objective: str = "Full Campaign Intelligence",
    selected_agents: Optional[list[str]] = None,
    require_approval_gate: bool = True,
    timeout_seconds: float = DEFAULT_AGENT_TIMEOUT_SECONDS,
    max_retries: int = DEFAULT_AGENT_MAX_RETRIES,
) -> AgentRun:
    run, _ = create_agent_run_record(
        db=db,
        workspace=workspace,
        ws_settings=ws_settings,
        user_request=user_request,
        objective=objective,
        selected_agents=selected_agents,
        require_approval_gate=require_approval_gate,
    )
    return execute_agent_run(
        db=db,
        run=run,
        workspace=workspace,
        ws_settings=ws_settings,
        timeout_seconds=timeout_seconds,
        max_retries=max_retries,
    )


def execute_agent_run_background(
    db_bind: Any,
    run_id: int,
    workspace_id: int,
) -> None:
    """Execute a queued AgentRun inside a dedicated background DB session."""
    SessionFactory = sessionmaker(autocommit=False, autoflush=False, bind=db_bind)
    db = SessionFactory()
    try:
        run = db.query(AgentRun).filter(AgentRun.id == run_id, AgentRun.workspace_id == workspace_id).first()
        ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
        if not run or not ws:
            return
        ws_s = db.query(WorkspaceSetting).filter(WorkspaceSetting.workspace_id == workspace_id).first()
        execute_agent_run(db, run, ws, ws_s)
    except Exception:
        logger.exception("Background agent workflow failed (run_id=%s)", run_id)
        db.rollback()
    finally:
        db.close()


def retry_agent_task(
    db: Session,
    run: AgentRun,
    task: AgentTask,
    workspace: Workspace,
    ws_settings: Optional[WorkspaceSetting],
    timeout_seconds: float = DEFAULT_AGENT_TIMEOUT_SECONDS,
    max_retries: int = DEFAULT_AGENT_MAX_RETRIES,
) -> AgentTask:
    shared_state: dict[str, Any] = {"selected_keys": run.selected_agents or [], "objective": run.objective}
    for sibling in run.tasks:
        if sibling.output_data and sibling.id != task.id:
            shared_state[sibling.agent_key] = sibling.output_data

    snapshot = _build_workspace_snapshot(db, workspace, ws_settings)
    task.status = "Running"
    task.error_message = None
    task.progress = 40
    task.current_task = "Retrying task execution..."
    db.commit()
    _log(db, run.id, task.agent_key, "INFO", f"Retrying {task.agent_name}.")

    try:
        output, attempts, duration_ms = _run_with_timeout_and_retry(
            task.agent_key,
            run.user_request,
            snapshot,
            shared_state,
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
        )
        task.output_data = output
        task.progress = 100
        task.input_context = {
            **(task.input_context or {}),
            "attempts": attempts,
            "duration_ms": duration_ms,
        }
        task.status = "Waiting for Approval" if task.requires_approval and task.approved is None else "Completed"
        task.current_task = output.get("summary", "Completed on retry")[:250]
        if task.status == "Completed":
            task.completed_at = utcnow()
        _log(db, run.id, task.agent_key, "SUCCESS", f"Retry succeeded ({duration_ms} ms): {task.current_task}")
        if run.final_output and isinstance(run.final_output, dict):
            updated = dict(run.final_output)
            ao = dict(updated.get("agents_output", {}))
            ao[task.agent_key] = output
            updated["agents_output"] = ao
            run.final_output = updated
        if all(t.status == "Completed" for t in run.tasks):
            run.status = "Completed"
            run.completed_at = utcnow()
        elif any(t.status == "Waiting for Approval" for t in run.tasks):
            run.status = "Waiting for Approval"
        elif all(t.status in ("Completed", "Waiting for Approval") for t in run.tasks):
            run.status = "Waiting for Approval"
    except Exception as exc:
        task.status = "Failed"
        task.error_message = str(exc)
        _log(db, run.id, task.agent_key, "ERROR", f"Retry failed: {exc}")

    db.commit()
    db.refresh(task)
    return task
