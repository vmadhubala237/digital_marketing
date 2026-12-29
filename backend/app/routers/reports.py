from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.auth import ROLE_ANALYST, ROLE_VIEWER, get_current_user, resolve_workspace
from app.database import get_db
from app.models import (
    AIRecommendation,
    AudienceSegment,
    Competitor,
    GeneratedContent,
    MarketingStrategy,
    Report,
    User,
)
from app.schemas import ReportGenerateRequest
from app.services.analytics import aggregate_analytics
from app.services.reports import build_csv_for_report, build_pdf_for_report

router = APIRouter(prefix="/api/reports", tags=["Reports"])


def _serialize(r: Report) -> dict:
    return {
        "id": r.id,
        "title": r.title,
        "report_type": r.report_type,
        "date_from": r.date_from,
        "date_to": r.date_to,
        "campaign_ids": r.campaign_ids or [],
        "summary": r.summary,
        "data_snapshot": r.data_snapshot or {},
        "is_demo": r.is_demo,
        "created_at": r.created_at.isoformat() if r.created_at else None,
    }


@router.get("")
def list_reports(
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_VIEWER)
    rows = db.query(Report).filter(Report.workspace_id == ws.id).order_by(Report.id.desc()).all()
    return [_serialize(r) for r in rows]


@router.post("/generate")
def generate_report(
    payload: ReportGenerateRequest,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_ANALYST)
    rtype = payload.report_type
    if payload.date_from and payload.date_to and payload.date_to < payload.date_from:
        raise HTTPException(status_code=400, detail="'Date to' must be on or after 'date from'.")
    snapshot: dict = {}
    is_demo = False
    summary = ""

    if rtype in (
        "Campaign Performance Report",
        "Weekly Marketing Report",
        "Monthly Marketing Report",
    ):
        agg = aggregate_analytics(db, ws.id, payload.date_from or None, payload.date_to or None,
                                  campaign_ids_in=payload.campaign_ids or None)
        snapshot = agg
        is_demo = agg["has_demo_data"]
        k = agg["kpis"]
        summary = (
            f"{rtype} for {ws.business_name}: {k['total_campaigns']} campaigns, ${k['spend']:,.2f} spend, "
            f"{k['impressions']:,} impressions, {k['clicks']:,} clicks ({k['ctr']}% CTR), "
            f"{k['conversions']} conversions, {k['roas']}x ROAS, {k['roi']}% ROI."
        )
    elif rtype == "AI Marketing Strategy Report":
        rows = db.query(MarketingStrategy).filter(MarketingStrategy.workspace_id == ws.id).order_by(MarketingStrategy.id.desc()).all()
        is_demo = any(r.is_demo for r in rows)
        snapshot = {
            "items": [
                {"title": r.title, "summary": (r.output or {}).get("marketing_strategy", ""), "mode": r.generation_mode}
                for r in rows
            ]
        }
        summary = f"Compiled {len(rows)} saved AI marketing strategy document(s) for {ws.business_name}."
    elif rtype == "Competitor Analysis Report":
        rows = db.query(Competitor).filter(Competitor.workspace_id == ws.id).all()
        is_demo = any(r.is_demo for r in rows)
        snapshot = {
            "items": [
                {"name": c.name, "engagement_rate": c.engagement_rate, "posting_frequency": c.posting_frequency, "content_strategy": c.content_strategy, "ai_insights": c.ai_insights}
                for c in rows
            ]
        }
        summary = f"Competitive analysis covering {len(rows)} tracked competitor(s)."
    elif rtype == "Audience Analysis Report":
        rows = db.query(AudienceSegment).filter(AudienceSegment.workspace_id == ws.id).all()
        is_demo = any(r.is_demo for r in rows)
        snapshot = {
            "items": [
                {"name": s.name, "size_estimate": s.size_estimate, "engagement_rate": s.engagement_rate, "description": s.description}
                for s in rows
            ]
        }
        summary = f"Audience segmentation report across {len(rows)} segment(s)."
    elif rtype == "Content Performance Report":
        rows = db.query(GeneratedContent).filter(GeneratedContent.workspace_id == ws.id).all()
        is_demo = any(r.is_demo for r in rows)
        snapshot = {
            "items": [
                {"title": g.title, "platform": g.platform, "content_type": g.content_type, "status": g.status, "description": g.body[:220]}
                for g in rows
            ]
        }
        summary = f"Content library snapshot covering {len(rows)} generated/saved asset(s)."
    else:
        rows = db.query(AIRecommendation).filter(AIRecommendation.workspace_id == ws.id).all()
        is_demo = any(r.is_demo for r in rows)
        snapshot = {
            "items": [
                {"title": r.title, "priority": r.priority, "status": r.status, "suggested_improvement": r.suggested_improvement}
                for r in rows
            ]
        }
        summary = f"Optimization report summarizing {len(rows)} recommendation(s) and their approval statuses."

    report = Report(
        workspace_id=ws.id,
        title=payload.title.strip(),
        report_type=rtype,
        date_from=payload.date_from,
        date_to=payload.date_to,
        campaign_ids=payload.campaign_ids,
        summary=summary,
        data_snapshot=snapshot,
        is_demo=is_demo,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return _serialize(report)


@router.get("/{report_id}/download/pdf")
def download_pdf(
    report_id: int,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_VIEWER)
    r = db.query(Report).filter(Report.id == report_id, Report.workspace_id == ws.id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Report not found.")
    pdf_bytes = build_pdf_for_report(r.title, r.report_type, ws.business_name, r.summary, r.data_snapshot or {}, r.is_demo)
    safe_name = r.title.replace(" ", "_").replace("/", "-")[:50]
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}.pdf"'},
    )


@router.get("/{report_id}/download/csv")
def download_csv(
    report_id: int,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_VIEWER)
    r = db.query(Report).filter(Report.id == report_id, Report.workspace_id == ws.id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Report not found.")
    csv_text = build_csv_for_report(r.title, r.report_type, r.data_snapshot or {})
    safe_name = r.title.replace(" ", "_").replace("/", "-")[:50]
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}.csv"'},
    )


@router.delete("/{report_id}")
def delete_report(
    report_id: int,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_ANALYST)
    r = db.query(Report).filter(Report.id == report_id, Report.workspace_id == ws.id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Report not found.")
    db.delete(r)
    db.commit()
    return {"deleted": True}
