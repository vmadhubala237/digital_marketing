from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.auth import ROLE_EDITOR, ROLE_VIEWER, get_current_user, resolve_workspace
from app.database import get_db
from app.models import Campaign, CampaignMetric, Notification, User
from app.schemas import CampaignCreate, CampaignMetricCreate, CampaignUpdate
from app.services.ad_connectors import list_connector_statuses
from app.services.analytics import (
    compute_kpis_from_totals,
    generate_simulated_series_for_campaign,
    serialize_campaign_with_metrics,
)

router = APIRouter(prefix="/api/campaigns", tags=["Campaign Manager"])


@router.get("")
def list_campaigns(
    workspace_id: int = Query(...),
    status_filter: Optional[str] = Query(None, alias="status"),
    platform: Optional[str] = Query(None),
    q: Optional[str] = Query(None),
    sort_by: str = Query("created_desc"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_VIEWER)
    query = db.query(Campaign).filter(Campaign.workspace_id == ws.id)
    if status_filter and status_filter.lower() != "all":
        query = query.filter(Campaign.status == status_filter)
    if platform and platform.lower() != "all":
        query = query.filter(Campaign.platform == platform)
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(Campaign.name.ilike(term) | Campaign.description.ilike(term) | Campaign.platform.ilike(term))
    rows = query.all()

    result = []
    for c in rows:
        metrics = db.query(CampaignMetric).filter(CampaignMetric.campaign_id == c.id).all()
        result.append(serialize_campaign_with_metrics(c, metrics))

    sort_key = {
        "name_asc": lambda x: x["name"].lower(),
        "budget_desc": lambda x: x["budget"],
        "spend_desc": lambda x: x["metrics"]["spend"],
        "roas_desc": lambda x: x["metrics"]["roas"],
        "ctr_desc": lambda x: x["metrics"]["ctr"],
        "conversions_desc": lambda x: x["metrics"]["conversions"],
        "created_desc": lambda x: x["id"],
    }.get(sort_by, lambda x: x["id"])
    reverse = sort_by != "name_asc"
    result.sort(key=sort_key, reverse=reverse)
    return result


@router.post("", status_code=status.HTTP_201_CREATED)
def create_campaign(
    payload: CampaignCreate,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_EDITOR)
    if payload.end_date < payload.start_date:
        raise HTTPException(status_code=400, detail="End date must be on or after start date.")
    c = Campaign(
        workspace_id=ws.id,
        name=payload.name.strip(),
        description=payload.description.strip(),
        objective=payload.objective,
        campaign_type=payload.campaign_type,
        platform=payload.platform,
        target_audience=payload.target_audience.strip(),
        target_location=payload.target_location.strip(),
        budget=payload.budget,
        daily_budget=payload.daily_budget,
        start_date=payload.start_date,
        end_date=payload.end_date,
        status=payload.status,
        ad_headline=payload.ad_headline.strip(),
        ad_content=payload.ad_content.strip(),
        call_to_action=payload.call_to_action.strip(),
        is_demo=False,
    )
    db.add(c)
    db.flush()

    metrics_rows = []
    if payload.seed_simulated_metrics and c.status != "Draft":
        metrics_rows = generate_simulated_series_for_campaign(c, days=21, is_demo=True)
        for m in metrics_rows:
            db.add(m)

    db.add(Notification(
        workspace_id=ws.id,
        category="Campaign",
        title=f"Campaign created: {c.name}",
        message=f"{c.platform} campaign saved with status '{c.status}' and budget ${c.budget:,.2f}.",
    ))
    db.commit()
    db.refresh(c)
    return serialize_campaign_with_metrics(c, metrics_rows)


@router.get("/connectors")
def get_ad_connectors(
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_VIEWER)
    return {"connectors": list_connector_statuses()}


@router.get("/compare")
def compare_campaigns(
    workspace_id: int = Query(...),
    ids: str = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_VIEWER)
    id_list = [int(x) for x in ids.split(",") if x.strip().isdigit()]
    if not id_list:
        raise HTTPException(status_code=400, detail="Provide at least one valid campaign ID.")
    rows = db.query(Campaign).filter(Campaign.workspace_id == ws.id, Campaign.id.in_(id_list)).all()
    out = []
    for c in rows:
        metrics = db.query(CampaignMetric).filter(CampaignMetric.campaign_id == c.id).all()
        out.append(serialize_campaign_with_metrics(c, metrics))
    return out


@router.get("/{campaign_id}")
def get_campaign_detail(
    campaign_id: int,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_VIEWER)
    c = db.query(Campaign).filter(Campaign.id == campaign_id, Campaign.workspace_id == ws.id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    metrics = (
        db.query(CampaignMetric)
        .filter(CampaignMetric.campaign_id == c.id)
        .order_by(CampaignMetric.date.asc())
        .all()
    )
    summary = serialize_campaign_with_metrics(c, metrics)
    daily = [
        {
            "date": m.date,
            **compute_kpis_from_totals(m.impressions, m.reach, m.clicks, m.engagements, m.conversions, m.spend, m.revenue),
            "is_demo": m.is_demo,
        }
        for m in metrics
    ]
    return {**summary, "daily_metrics": daily}


@router.put("/{campaign_id}")
def update_campaign(
    campaign_id: int,
    payload: CampaignUpdate,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_EDITOR)
    c = db.query(Campaign).filter(Campaign.id == campaign_id, Campaign.workspace_id == ws.id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    for field in (
        "name", "description", "objective", "campaign_type", "platform",
        "target_audience", "target_location", "budget", "daily_budget",
        "start_date", "end_date", "status", "ad_headline", "ad_content", "call_to_action",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(c, field, val.strip() if isinstance(val, str) else val)
    if c.end_date < c.start_date:
        db.rollback()
        raise HTTPException(status_code=400, detail="End date must be on or after start date.")
    db.commit()
    db.refresh(c)
    metrics = db.query(CampaignMetric).filter(CampaignMetric.campaign_id == c.id).all()
    return serialize_campaign_with_metrics(c, metrics)


@router.post("/{campaign_id}/toggle-status")
def toggle_campaign_status(
    campaign_id: int,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_EDITOR)
    c = db.query(Campaign).filter(Campaign.id == campaign_id, Campaign.workspace_id == ws.id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    c.status = "Paused" if c.status == "Active" else "Active"
    db.add(Notification(
        workspace_id=ws.id,
        category="Campaign",
        title=f"Campaign {c.status}: {c.name}",
        message=f"Status updated locally to '{c.status}'.",
    ))
    db.commit()
    db.refresh(c)
    metrics = db.query(CampaignMetric).filter(CampaignMetric.campaign_id == c.id).all()
    return serialize_campaign_with_metrics(c, metrics)


@router.post("/{campaign_id}/metrics")
def add_campaign_metric(
    campaign_id: int,
    payload: CampaignMetricCreate,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_EDITOR)
    c = db.query(Campaign).filter(Campaign.id == campaign_id, Campaign.workspace_id == ws.id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    row = CampaignMetric(
        campaign_id=c.id,
        workspace_id=ws.id,
        date=payload.date,
        impressions=payload.impressions,
        reach=payload.reach,
        clicks=payload.clicks,
        engagements=payload.engagements,
        conversions=payload.conversions,
        spend=payload.spend,
        revenue=payload.revenue,
        is_demo=False,
    )
    db.add(row)
    db.commit()
    return {"message": "Performance metric logged.", "id": row.id}


@router.delete("/{campaign_id}")
def delete_campaign(
    campaign_id: int,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_EDITOR)
    c = db.query(Campaign).filter(Campaign.id == campaign_id, Campaign.workspace_id == ws.id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    name = c.name
    db.delete(c)
    db.add(Notification(
        workspace_id=ws.id,
        category="Campaign",
        title=f"Campaign deleted: {name}",
        message="Campaign and associated metrics were permanently removed.",
    ))
    db.commit()
    return {"deleted": True, "id": campaign_id}
