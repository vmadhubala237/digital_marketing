from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth import ROLE_VIEWER, get_current_user, resolve_workspace
from app.database import get_db
from app.models import AIRecommendation, CalendarEvent, Notification, User
from app.services.analytics import aggregate_analytics

router = APIRouter(prefix="/api/dashboard", tags=["Overview Dashboard"])


@router.get("")
def get_overview_dashboard(
    workspace_id: int = Query(...),
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    platform: Optional[str] = Query(None),
    campaign_id: Optional[int] = Query(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_VIEWER)
    agg = aggregate_analytics(db, ws.id, date_from, date_to, platform, campaign_id)

    recs = (
        db.query(AIRecommendation)
        .filter(AIRecommendation.workspace_id == ws.id, AIRecommendation.status == "Pending")
        .order_by(AIRecommendation.id.desc())
        .limit(4)
        .all()
    )
    notifs = (
        db.query(Notification)
        .filter(Notification.workspace_id == ws.id)
        .order_by(Notification.id.desc())
        .limit(6)
        .all()
    )
    upcoming = (
        db.query(CalendarEvent)
        .filter(CalendarEvent.workspace_id == ws.id,
                CalendarEvent.scheduled_at >= datetime.now().strftime("%Y-%m-%dT00:00"))
        .order_by(CalendarEvent.scheduled_at.asc())
        .limit(5)
        .all()
    )

    health_summary = {
        "excellent": sum(1 for c in agg["campaigns"] if c["health"]["label"] == "Excellent"),
        "healthy": sum(1 for c in agg["campaigns"] if c["health"]["label"] == "Healthy"),
        "needs_review": sum(1 for c in agg["campaigns"] if c["health"]["label"] == "Needs Review"),
        "at_risk": sum(1 for c in agg["campaigns"] if c["health"]["label"] == "At Risk"),
        "draft": sum(1 for c in agg["campaigns"] if c["status"] == "Draft"),
    }

    return {
        "workspace_name": ws.business_name,
        "currency": ws.currency,
        **agg,
        "health_summary": health_summary,
        "ai_recommendations": [
            {
                "id": r.id,
                "category": r.category,
                "title": r.title,
                "expected_impact": r.expected_impact,
                "priority": r.priority,
                "status": r.status,
            }
            for r in recs
        ],
        "recent_activities": [
            {
                "id": n.id,
                "category": n.category,
                "title": n.title,
                "message": n.message,
                "created_at": n.created_at.isoformat() if n.created_at else None,
            }
            for n in notifs
        ],
        "upcoming_calendar": [
            {
                "id": e.id,
                "title": e.title,
                "platform": e.platform,
                "scheduled_at": e.scheduled_at,
                "status": e.status,
            }
            for e in upcoming
        ],
    }
