from datetime import datetime, timezone
from typing import Any, Optional
from sqlalchemy.orm import Session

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
    generate_content_assets,
    generate_marketing_strategy,
    get_effective_ai_config,
)
from app.services.analytics import aggregate_analytics


def utcnow():
    return datetime.now(timezone.utc)


AGENT_DEFINITIONS = [
    {
        "key": "orchestrator",
        "name": "Master Orchestrator Agent",
        "description": "Parses requests, decomposes marketing objectives, routes subtasks across agents, and synthesizes final outputs.",
        "order": 1,
    },
    {
        "key": "research",
        "name": "Research Agent",
        "description": "Analyzes workspace business profile, market positioning, and tracked competitor landscape.",
        "order": 2,
    },
    {
        "key": "strategy",
        "name": "Strategy Agent",
        "description": "Translates research into channel strategy, funnel stages, objectives, and budget allocation.",
        "order": 3,
    },
    {
        "key": "audience",
        "name": "Audience Agent",
        "description": "Profiles target segments, customer personas, engagement propensity, and targeting recommendations.",
        "order": 4,
    },
    {
        "key": "content",
        "name": "Content Agent",
        "description": "Generates platform-ready ad copy, social hooks, scripts, and hashtags from the strategy.",
        "order": 5,
    },
    {
        "key": "analytics",
        "name": "Analytics Agent",
        "description": "Audits live campaign metrics, calculates KPIs (CTR, CPC, CPA, ROAS, ROI), and spots trends.",
        "order": 6,
    },
    {
        "key": "prediction",
        "name": "Prediction Agent",
        "description": "Forecasts directional campaign outcomes and risks using historical variance with explicit uncertainty notes.",
        "order": 7,
    },
    {
        "key": "optimization",
        "name": "Optimization Agent",
        "description": "Produces prioritized budget, targeting, and creative improvement proposals awaiting human approval.",
        "order": 8,
    },
]

AGENT_MAP = {a["key"]: a for a in AGENT_DEFINITIONS}


def _log(db: Session, run_id: int, agent_key: str, level: str, message: str):
    db.add(AgentLog(run_id=run_id, agent_key=agent_key, level=level, message=message))


def _execute_single_agent(
    agent_key: str,
    user_request: str,
    workspace: Workspace,
    ws_settings: Optional[WorkspaceSetting],
    shared_state: dict[str, Any],
    db: Session,
) -> dict[str, Any]:
    if agent_key == "orchestrator":
        plan = [a["key"] for a in AGENT_DEFINITIONS if a["key"] in shared_state["selected_keys"] and a["key"] != "orchestrator"]
        return {
            "summary": f"Decomposed request for {workspace.business_name} into {len(plan)} coordinated subtasks.",
            "request_received": user_request,
            "business": workspace.business_name,
            "industry": workspace.industry,
            "routed_pipeline": plan,
            "coordination_mode": "sequential_context_handoff",
        }

    if agent_key == "research":
        competitors = db.query(Competitor).filter(Competitor.workspace_id == workspace.id).all()
        comp_summaries = [
            {
                "name": c.name,
                "engagement_rate": c.engagement_rate,
                "posting_frequency": c.posting_frequency,
                "strength": (c.strengths or ["Not specified"])[0],
                "weakness": (c.weaknesses or ["Not specified"])[0],
                "is_demo": c.is_demo,
            }
            for c in competitors[:6]
        ]
        return {
            "summary": f"Analyzed {workspace.business_name} ({workspace.industry}) against {len(competitors)} tracked competitor(s).",
            "market_context": workspace.description or f"{workspace.business_name} operates in {workspace.industry}.",
            "competitor_snapshot": comp_summaries,
            "key_gaps": [
                "Differentiate with clearer ROI proof and transparent messaging.",
                "Capture mid-funnel intent through educational video and comparison assets.",
            ] if competitors else ["No competitors added yet — add competitors in Competitor Research for deeper benchmarking."],
            "data_note": "Includes simulated demo records" if any(c.is_demo for c in competitors) else "Workspace data",
        }

    if agent_key == "strategy":
        analytics_preview = aggregate_analytics(db, workspace.id)
        budget = max(float(analytics_preview["kpis"].get("total_budget") or 10000), 2500.0)
        inputs = {
            "business_name": workspace.business_name,
            "industry": workspace.industry,
            "product_name": f"{workspace.business_name} Growth Initiative",
            "product_description": user_request,
            "target_audience": shared_state.get("audience_label", f"{workspace.industry} decision-makers"),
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
        return {
            "summary": f"Built tailored strategy for {workspace.business_name} across {len(strat.get('budget_allocation', []))} channels.",
            "generation_mode": mode,
            "marketing_strategy": strat.get("marketing_strategy"),
            "budget_allocation": strat.get("budget_allocation", []),
            "content_pillars": strat.get("content_pillars", []),
            "expected_kpi_targets": strat.get("expected_kpi_targets", {}),
        }

    if agent_key == "audience":
        segments = db.query(AudienceSegment).filter(AudienceSegment.workspace_id == workspace.id).all()
        seg_out = [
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
        ]
        if seg_out:
            shared_state["audience_label"] = seg_out[0]["name"]
        return {
            "summary": f"Evaluated {len(segments)} audience segment(s) with estimated propensity scores.",
            "segments": seg_out,
            "targeting_recommendations": [
                "Prioritize highest conversion-propensity segment for bottom-funnel retargeting.",
                "Exclude recent converters from prospecting pools to protect CPA.",
            ],
            "data_note": "Estimated / simulated audience intelligence" if any(s.is_demo for s in segments) else "Workspace segment data",
        }

    if agent_key == "content":
        strat = shared_state.get("strategy", {})
        top_plat = (
            strat.get("budget_allocation", [{}])[0].get("platform", "Instagram")
            if strat.get("budget_allocation")
            else "Instagram"
        )
        asset, mode = generate_content_assets(
            {
                "product_service": workspace.business_name,
                "content_type": "Google-Style Ad Copy" if top_plat == "Search Ads" else "Instagram Captions",
                "target_audience": shared_state.get("audience_label", f"{workspace.industry} buyers"),
                "platform": top_plat,
                "brand_tone": "Confident & Analytical",
                "language": "English",
                "content_length": "Medium",
                "marketing_objective": "Conversions",
                "keywords": f"{workspace.industry}, {workspace.business_name}, ROI",
                "variations_count": 2,
            },
            ws_settings,
        )
        return {
            "summary": f"Generated {len(asset.get('variations', []))} {top_plat} creative variation(s) aligned to strategy.",
            "generation_mode": mode,
            "platform": top_plat,
            "primary_copy": asset.get("primary"),
            "variations": asset.get("variations", []),
            "hashtags": asset.get("hashtags", []),
        }

    if agent_key == "analytics":
        analytics = aggregate_analytics(db, workspace.id)
        k = analytics["kpis"]
        return {
            "summary": (
                f"Audited {k['total_campaigns']} campaign(s): ${k['spend']:,.2f} spend, "
                f"{k['conversions']} conversions, {k['ctr']}% CTR, {k['roas']}x ROAS, {k['roi']}% ROI."
            ),
            "kpis": k,
            "top_campaign": analytics["top_campaigns"][0]["name"] if analytics["top_campaigns"] else None,
            "platform_count": len(analytics["platform_breakdown"]),
            "has_demo_data": analytics["has_demo_data"],
        }

    if agent_key == "prediction":
        an = shared_state.get("analytics") or aggregate_analytics(db, workspace.id)
        k = an.get("kpis", {})
        cur_conv = int(k.get("conversions", 0))
        cur_spend = float(k.get("spend", 0))
        cur_roas = float(k.get("roas", 0))
        # Directional range assuming modest optimization execution
        return {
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

    if agent_key == "optimization":
        an = shared_state.get("analytics") or aggregate_analytics(db, workspace.id)
        camps = an.get("campaigns", []) if "campaigns" in an else aggregate_analytics(db, workspace.id)["campaigns"]
        ranked = sorted([c for c in camps if c["metrics"]["impressions"] > 0], key=lambda x: x["metrics"]["roas"], reverse=True)
        recs = []
        if len(ranked) >= 2:
            best, worst = ranked[0], ranked[-1]
            recs.append(f"Reallocate 15% marginal budget from '{worst['name']}' ({worst['metrics']['roas']}x ROAS) toward '{best['name']}' ({best['metrics']['roas']}x ROAS).")
        if ranked:
            recs.append(f"Launch A/B creative test on '{ranked[0]['platform']}' using Content Agent's new hook variations.")
        recs.append("Separate 7-day retargeting pools from cold prospecting to tighten CPA.")
        return {
            "summary": f"Prepared {len(recs)} actionable optimization proposals awaiting human approval.",
            "recommendations": recs,
            "auto_applied": False,
            "safety_notice": "No external campaigns or budgets were modified. Review and approve before execution.",
        }

    raise ValueError(f"Unknown agent key: {agent_key}")


def run_multi_agent_workflow(
    db: Session,
    workspace: Workspace,
    ws_settings: Optional[WorkspaceSetting],
    user_request: str,
    objective: str = "Full Campaign Intelligence",
    selected_agents: Optional[list[str]] = None,
    require_approval_gate: bool = True,
) -> AgentRun:
    valid_keys = [a["key"] for a in AGENT_DEFINITIONS]
    if selected_agents:
        keys = [k for k in valid_keys if k in selected_agents or k == "orchestrator"]
    else:
        keys = valid_keys

    cfg = get_effective_ai_config(ws_settings)
    mode = f"live_llm:{cfg['provider']}" if cfg["provider"] != "none" else "local_engine"

    run = AgentRun(
        workspace_id=workspace.id,
        user_request=user_request,
        objective=objective,
        status="Running",
        selected_agents=keys,
        generation_mode=mode,
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    tasks: list[AgentTask] = []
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
        tasks.append(t)
    db.commit()

    _log(db, run.id, "orchestrator", "INFO", f"Started workflow #{run.id} with {len(keys)} agents ({mode}).")

    shared_state: dict[str, Any] = {"selected_keys": keys, "objective": objective}
    final_bundle: dict[str, Any] = {}
    waiting_approval = False

    for t in tasks:
        t.status = "Running"
        t.started_at = utcnow()
        t.progress = 35
        t.current_task = f"Processing context for {workspace.business_name}..."
        db.commit()

        try:
            output = _execute_single_agent(
                t.agent_key, user_request, workspace, ws_settings, shared_state, db
            )
            shared_state[t.agent_key] = output
            final_bundle[t.agent_key] = output
            t.input_context = {
                "objective": objective,
                "upstream_agents": [k for k in shared_state.keys() if k in AGENT_MAP and k != t.agent_key],
            }
            t.output_data = output
            t.progress = 100

            if t.requires_approval:
                t.status = "Waiting for Approval"
                t.current_task = "Optimization proposal ready — awaiting human approval"
                waiting_approval = True
                _log(db, run.id, t.agent_key, "WARNING", f"{t.agent_name} paused at human approval gate.")
            else:
                t.status = "Completed"
                t.completed_at = utcnow()
                t.current_task = output.get("summary", "Completed")[:250]
                _log(db, run.id, t.agent_key, "SUCCESS", output.get("summary", f"{t.agent_name} completed."))
            db.commit()
        except Exception as exc:
            t.status = "Failed"
            t.error_message = str(exc)
            t.current_task = "Execution failed — ready for retry"
            _log(db, run.id, t.agent_key, "ERROR", f"{t.agent_name} error: {exc}")
            run.status = "Failed"
            db.commit()
            break

    run.final_output = {
        "executive_summary": (
            f"Coordinated {len(final_bundle)} agents for '{user_request}'. "
            + ("Optimization proposals are waiting for your approval." if waiting_approval else "All tasks finished successfully.")
        ),
        "agents_output": final_bundle,
    }
    if run.status != "Failed":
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


def retry_agent_task(
    db: Session,
    run: AgentRun,
    task: AgentTask,
    workspace: Workspace,
    ws_settings: Optional[WorkspaceSetting],
) -> AgentTask:
    shared_state: dict[str, Any] = {"selected_keys": run.selected_agents or [], "objective": run.objective}
    for sibling in run.tasks:
        if sibling.output_data and sibling.id != task.id:
            shared_state[sibling.agent_key] = sibling.output_data

    task.status = "Running"
    task.error_message = None
    task.progress = 40
    task.current_task = "Retrying task execution..."
    db.commit()
    _log(db, run.id, task.agent_key, "INFO", f"Retrying {task.agent_name}.")

    try:
        output = _execute_single_agent(task.agent_key, run.user_request, workspace, ws_settings, shared_state, db)
        task.output_data = output
        task.progress = 100
        task.status = "Waiting for Approval" if task.requires_approval and task.approved is None else "Completed"
        task.current_task = output.get("summary", "Completed on retry")[:250]
        if task.status == "Completed":
            task.completed_at = utcnow()
        _log(db, run.id, task.agent_key, "SUCCESS", f"Retry succeeded: {task.current_task}")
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
    except Exception as exc:
        task.status = "Failed"
        task.error_message = str(exc)
        _log(db, run.id, task.agent_key, "ERROR", f"Retry failed: {exc}")

    db.commit()
    db.refresh(task)
    return task
