from typing import Optional
from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.auth import ROLE_VIEWER, get_current_user, resolve_workspace
from app.database import get_db
from app.models import User
from app.services.analytics import aggregate_analytics
from app.services.reports import build_csv_from_analytics

router = APIRouter(prefix="/api/analytics", tags=["Marketing Analytics"])


@router.get("")
def get_analytics(
    workspace_id: int = Query(...),
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    platform: Optional[str] = Query(None),
    campaign_id: Optional[int] = Query(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_VIEWER)
    data = aggregate_analytics(db, ws.id, date_from, date_to, platform, campaign_id)
    k = data["kpis"]
    summary = (
        f"Across {k['total_campaigns']} campaign(s), {ws.business_name} generated {k['impressions']:,} impressions, "
        f"{k['clicks']:,} clicks ({k['ctr']}% CTR), and {k['conversions']:,} conversions ({k['conversion_rate']}% CVR) "
        f"on ${k['spend']:,.2f} spend — achieving {k['roas']}x ROAS and {k['roi']}% ROI."
        + (" (Includes simulated demo data.)" if data["has_demo_data"] else "")
    )
    return {**data, "summary": summary, "currency": ws.currency}


@router.get("/export/csv")
def export_analytics_csv(
    workspace_id: int = Query(...),
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    platform: Optional[str] = Query(None),
    campaign_id: Optional[int] = Query(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_VIEWER)
    data = aggregate_analytics(db, ws.id, date_from, date_to, platform, campaign_id)
    csv_text = build_csv_from_analytics(data)
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="marketmind-analytics.csv"'},
    )
