"""Project-aware + workspace-grounded MARKETMIND Copilot service."""
import json
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models import (
    AIRecommendation,
    AgentRun,
    AssistantMessage,
    CampaignReport,
    Workspace,
    WorkspaceSetting,
)
from app.services.ai_service import call_external_llm, get_effective_ai_config
from app.services.analytics import aggregate_analytics
from app.services.copilot_kb import detect_intents, retrieve_knowledge


def _gather_workspace_context(
    db: Session,
    workspace: Workspace,
    campaign_id: Optional[int] = None,
    current_page: str = "overview",
) -> dict[str, Any]:
    analytics = aggregate_analytics(db, workspace.id, campaign_id=campaign_id)
    campaigns = analytics.get("campaigns", [])
    latest_report = (
        db.query(CampaignReport)
        .filter(CampaignReport.workspace_id == workspace.id)
        .order_by(CampaignReport.id.desc())
        .first()
    )
    latest_run = (
        db.query(AgentRun)
        .filter(AgentRun.workspace_id == workspace.id)
        .order_by(AgentRun.id.desc())
        .first()
    )
    pending_recs = (
        db.query(AIRecommendation)
        .filter(AIRecommendation.workspace_id == workspace.id, AIRecommendation.status == "Pending")
        .count()
    )

    with_impr = [c for c in campaigns if c["metrics"]["impressions"] > 0]
    highest_roas = max(with_impr, key=lambda c: c["metrics"]["roas"], default=None)
    highest_cpc = max((c for c in with_impr if c["metrics"]["clicks"] > 0), key=lambda c: c["metrics"]["cpc"], default=None)
    lowest_ctr = min(with_impr, key=lambda c: c["metrics"]["ctr"], default=None)
    latest_camp = campaigns[0] if campaigns else None

    report_summary = None
    if latest_report:
        parsed_rep = json.loads(latest_report.result_json)
        recs = latest_report.recommendations or []
        report_summary = {
            "id": latest_report.id,
            "filename": latest_report.filename,
            "platform": latest_report.platform,
            "period": latest_report.period or "Not given",
            "currency": parsed_rep.get("currency"),
            "totals": parsed_rep.get("totals", {}),
            "campaign_count": len(parsed_rep.get("campaigns", [])),
            "recommendations_count": len(recs),
            "pending_recommendations": sum(1 for r in recs if r.approval_status == "Pending"),
            "ai_summary": latest_report.ai_summary or "",
        }

    return {
        "workspace_name": workspace.business_name,
        "industry": workspace.industry,
        "currency": workspace.currency,
        "current_page": current_page,
        "has_demo_data": analytics["has_demo_data"],
        "data_origin": analytics.get("data_origin", "workspace_data"),
        "kpis": analytics["kpis"],
        "campaigns_count": len(campaigns),
        "campaigns": [
            {
                "id": c["id"],
                "name": c["name"],
                "platform": c["platform"],
                "status": c["status"],
                "is_demo": c["is_demo"],
                "metrics": c["metrics"],
            }
            for c in campaigns[:8]
        ],
        "latest_campaign": latest_camp,
        "highest_roas_campaign": highest_roas,
        "highest_cpc_campaign": highest_cpc,
        "lowest_ctr_campaign": lowest_ctr,
        "latest_uploaded_report": report_summary,
        "latest_agent_run": (
            {"id": latest_run.id, "status": latest_run.status, "objective": latest_run.objective}
            if latest_run else None
        ),
        "pending_optimization_recommendations": pending_recs,
    }


def _route_suggestions(kb_chunks: list[dict], intents: set[str]) -> list[str]:
    route_labels = {
        "/": "Overview Dashboard",
        "/studio": "Open AI Marketing Studio",
        "/campaigns": "Open Campaign Manager",
        "/campaign-optimization": "Open Ad Report Analyzer",
        "/content": "Open AI Content Studio",
        "/calendar": "Open Content Calendar",
        "/audience": "Open Audience Intelligence",
        "/competitors": "Open Competitor Research",
        "/analytics": "Open Marketing Analytics",
        "/optimization": "Open Optimization Engine",
        "/agents": "Open Agent Command Center",
        "/reports": "Open Reports",
        "/settings": "Open Settings",
    }
    out: list[str] = []
    for ch in kb_chunks:
        for r in ch.get("routes", []):
            lbl = route_labels.get(r)
            if lbl and lbl not in out:
                out.append(lbl)
    if "workspace_data" in intents and "Open Marketing Analytics" not in out:
        out.insert(0, "Open Marketing Analytics")
    if "report_summary" in intents and "Open Ad Report Analyzer" not in out:
        out.insert(0, "Open Ad Report Analyzer")
    return out[:3] or ["Open Ad Report Analyzer", "Open AI Content Studio", "Open Agent Command Center"]


def _format_workspace_answer(user_message: str, ctx: dict[str, Any]) -> Optional[str]:
    q = user_message.lower()
    ws_name = ctx["workspace_name"]
    k = ctx["kpis"]
    cur = ctx.get("currency", "USD")
    demo_tag = " *(includes simulated demo data)*" if ctx.get("has_demo_data") else ""

    if "report" in q and any(w in q for w in ("latest", "uploaded", "summarize", "summary")):
        rep = ctx.get("latest_uploaded_report")
        if not rep:
            return (
                f"No uploaded ad reports were found in **{ws_name}** yet. "
                "Go to **Ad Report Analyzer (`/campaign-optimization`)** to upload a CSV, XLSX, or tabular PDF report."
            )
        t = rep["totals"]
        ctr_str = f"{t['ctr']}%" if t.get("ctr") is not None else "N/A"
        roas_str = f"{t['roas']}x" if t.get("roas") is not None else "N/A"
        roi_str = f"{t['roi']}%" if t.get("roi") is not None else "N/A"
        return (
            f"### Latest Uploaded Ad Report — `{rep['filename']}`\n"
            f"- **Platform:** {rep['platform']} | **Period:** {rep['period']} | **Campaigns:** {rep['campaign_count']}\n"
            f"- **Spend:** {t.get('spend') if t.get('spend') is not None else 'N/A'} | "
            f"**Clicks:** {t.get('clicks') if t.get('clicks') is not None else 'N/A'} | "
            f"**CTR:** {ctr_str}\n"
            f"- **CPC:** {t.get('cpc') if t.get('cpc') is not None else 'N/A'} | "
            f"**ROAS:** {roas_str} | "
            f"**ROI:** {roi_str}\n"
            f"- **Recommendations:** {rep['recommendations_count']} total ({rep['pending_recommendations']} pending human review).\n"
            + (f"\n**AI Summary:** {rep['ai_summary']}" if rep.get("ai_summary") else "")
        )

    if not ctx["campaigns"]:
        if any(w in q for w in ("my campaign", "latest campaign", "highest roas", "highest cpc", "compare my", "improve my campaign")):
            return (
                f"There are currently **0 campaigns** stored in **{ws_name}**. "
                "I cannot report campaign metrics until you create a campaign in **Campaign Manager (`/campaigns`)**, "
                "upload a report in **Ad Report Analyzer (`/campaign-optimization`)**, or load demo data in **Settings → Demo Data**."
            )
        return None

    if "highest roas" in q or "best campaign" in q:
        best = ctx.get("highest_roas_campaign")
        if not best:
            return f"Campaigns exist in **{ws_name}**, but none have recorded impressions/revenue yet to compute ROAS."
        m = best["metrics"]
        return (
            f"### Highest ROAS Campaign in **{ws_name}**{demo_tag}\n"
            f"- **Campaign:** {best['name']} ({best['platform']}, {best['status']})\n"
            f"- **ROAS:** **{m['roas']}x** | **ROI:** **{m['roi']}%**\n"
            f"- **Spend:** {cur} {m['spend']:,.2f} | **Revenue:** {cur} {m['revenue']:,.2f} | **Conversions:** {m['conversions']}\n\n"
            "You can test reallocating marginal budget toward this campaign via **AI Optimization Engine (`/optimization`)**."
        )

    if "highest cpc" in q or ("cpc" in q and ("my" in q or "which campaign" in q or "increasing" in q)):
        high = ctx.get("highest_cpc_campaign")
        if not high:
            return (
                "No campaign clicks have been recorded yet to calculate CPC. "
                "Generally, rising CPC indicates tighter auction competition, low ad relevance/CTR, or overly narrow/broad keyword targeting."
            )
        m = high["metrics"]
        return (
            f"### Highest CPC Campaign in **{ws_name}**{demo_tag}\n"
            f"- **Campaign:** {high['name']} ({high['platform']})\n"
            f"- **Observed CPC:** **{cur} {m['cpc']:.2f}** (Workspace avg CPC: {cur} {k['cpc']:.2f})\n"
            f"- **CTR:** {m['ctr']}% | **Clicks:** {m['clicks']:,} | **Spend:** {cur} {m['spend']:,.2f}\n\n"
            "**Next Steps:** Test new creative hooks in **AI Content Studio (`/content`)** and review targeting exclusions before approving budget adjustments."
        )

    if "latest campaign" in q:
        latest = ctx["latest_campaign"]
        m = latest["metrics"]
        return (
            f"### Latest Campaign — **{latest['name']}**{demo_tag}\n"
            f"- **Platform:** {latest['platform']} | **Status:** {latest['status']}\n"
            f"- **Spend:** {cur} {m['spend']:,.2f} | **Impressions:** {m['impressions']:,} | **Clicks:** {m['clicks']:,}\n"
            f"- **CTR:** {m['ctr']}% | **CPC:** {cur} {m['cpc']:.2f} | **Conversions:** {m['conversions']} | **ROAS:** **{m['roas']}x** | **ROI:** **{m['roi']}%**"
        )

    if "compare" in q:
        header = "| Campaign | Platform | Spend | CTR | CPC | ROAS | ROI |\n|---|---|---|---|---|---|---|\n"
        rows = "\n".join(
            f"| {c['name']} | {c['platform']} | {cur} {c['metrics']['spend']:,.2f} | {c['metrics']['ctr']}% | {cur} {c['metrics']['cpc']:.2f} | {c['metrics']['roas']}x | {c['metrics']['roi']}% |"
            for c in ctx["campaigns"][:6]
        )
        return f"### Campaign Comparison for **{ws_name}**{demo_tag}\n\n{header}{rows}"

    if "roas" in q or "improve" in q or "optim" in q:
        best = ctx.get("highest_roas_campaign")
        low = ctx.get("lowest_ctr_campaign")
        lines = [
            f"### ROAS & Campaign Optimization Guidance for **{ws_name}**{demo_tag}",
            f"- **Blended KPIs:** ROAS **{k['roas']}x** | ROI **{k['roi']}%** | CTR **{k['ctr']}%** | CPA **{cur} {k['cpa']:.2f}**",
        ]
        if best:
            lines.append(f"- **Top Performer:** **{best['name']}** ({best['metrics']['roas']}x ROAS, {best['metrics']['conversions']} conversions).")
        if low and (not best or low["id"] != best["id"]):
            lines.append(f"- **Lowest CTR:** **{low['name']}** ({low['metrics']['ctr']}% CTR) — refresh ad headlines and hooks.")
        lines.append(f"- **Pending Recommendations:** {ctx['pending_optimization_recommendations']} item(s) ready in **AI Optimization Engine (`/optimization`)**.")
        return "\n".join(lines)

    return None


def generate_copilot_reply(
    db: Session,
    workspace: Workspace,
    ws_settings: Optional[WorkspaceSetting],
    user_message: str,
    session_id: str = "default",
    campaign_id: Optional[int] = None,
    current_page: str = "overview",
) -> dict[str, Any]:
    intents = detect_intents(user_message)
    kb_chunks = retrieve_knowledge(user_message, top_k=4)
    ws_ctx = _gather_workspace_context(db, workspace, campaign_id=campaign_id, current_page=current_page)

    recent_msgs = (
        db.query(AssistantMessage)
        .filter(AssistantMessage.workspace_id == workspace.id, AssistantMessage.session_id == session_id)
        .order_by(AssistantMessage.id.desc())
        .limit(6)
        .all()
    )
    history_text = "\n".join(f"{m.role.upper()}: {m.content[:400]}" for m in reversed(recent_msgs))

    cfg = get_effective_ai_config(ws_settings)
    if cfg["provider"] != "none":
        kb_text = "\n\n".join(f"[{c['title']}]\n{c['content']}" for c in kb_chunks)
        system = (
            "You are MARKETMIND Copilot, the authoritative technical and digital marketing assistant for MARKETMIND AI. "
            "Ground all technical answers in the Retrieved Project Documentation below, and ground all campaign/metric answers ONLY in the Workspace Context below. "
            "Rules: (1) Never invent endpoints, modules, or campaign numbers. (2) If campaign or report data is missing, state that clearly. "
            "(3) Clearly distinguish simulated demo data (`has_demo_data`) and proposed AWS/Jenkins architecture from verified live features. "
            "(4) Format clearly using Markdown headings, bullet points, or tables."
        )
        prompt = (
            f"### Retrieved Project Documentation\n{kb_text}\n\n"
            f"### Authenticated Workspace Context\n{json.dumps(ws_ctx, default=str)[:3200]}\n\n"
            f"### Recent Conversation\n{history_text or 'None'}\n\n"
            f"### User Question\n{user_message}"
        )
        llm_reply = call_external_llm(cfg, system, prompt, expect_json=False)
        if llm_reply:
            return {
                "reply": llm_reply,
                "generation_mode": f"live_llm:{cfg['provider']}",
                "intents": sorted(intents),
                "sources": [{"id": c["id"], "title": c["title"], "category": c["category"]} for c in kb_chunks],
                "suggestions": _route_suggestions(kb_chunks, intents),
            }

    # Authoritative RAG + Workspace Local Synthesis
    sections: list[str] = []
    if intents & {"workspace_data", "report_summary"} or any(
        phrase in user_message.lower()
        for phrase in ("my campaign", "my report", "my roas", "my cpc", "latest campaign", "compare my", "highest roas", "highest cpc")
    ):
        ws_answer = _format_workspace_answer(user_message, ws_ctx)
        if ws_answer:
            sections.append(ws_answer)

    # Add top retrieved project documentation sections unless purely a single workspace metric lookup
    include_docs = not (sections and intents == {"workspace_data"})
    if include_docs:
        for ch in kb_chunks[:2]:
            sections.append(f"### {ch['title']}\n{ch['content']}")
        if "kpi" in intents and sections and "roas" in user_message.lower() and ws_ctx["campaigns"]:
            ws_extra = _format_workspace_answer(user_message, ws_ctx)
            if ws_extra:
                sections.append(ws_extra)

    if not sections:
        sections.append(
            f"### {kb_chunks[0]['title']}\n{kb_chunks[0]['content']}"
        )

    return {
        "reply": "\n\n".join(sections),
        "generation_mode": "local_rag_engine",
        "intents": sorted(intents),
        "sources": [{"id": c["id"], "title": c["title"], "category": c["category"]} for c in kb_chunks],
        "suggestions": _route_suggestions(kb_chunks, intents),
    }
