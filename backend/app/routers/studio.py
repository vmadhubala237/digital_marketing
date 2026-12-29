from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth import ROLE_EDITOR, ROLE_VIEWER, get_current_user, resolve_workspace
from app.database import get_db
from app.models import Campaign, MarketingStrategy, Notification, User, WorkspaceSetting
from app.schemas import StrategyGenerateRequest, StrategyUpdateRequest
from app.services.ai_service import generate_marketing_strategy

router = APIRouter(prefix="/api/studio", tags=["AI Marketing Studio"])


def _serialize(s: MarketingStrategy) -> dict:
    return {
        "id": s.id,
        "title": s.title,
        "inputs": s.inputs,
        "output": s.output,
        "generation_mode": s.generation_mode,
        "is_demo": s.is_demo,
        "created_at": s.created_at.isoformat() if s.created_at else None,
        "updated_at": s.updated_at.isoformat() if s.updated_at else None,
    }


@router.get("/strategies")
def list_strategies(
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_VIEWER)
    rows = db.query(MarketingStrategy).filter(MarketingStrategy.workspace_id == ws.id).order_by(MarketingStrategy.id.desc()).all()
    return [_serialize(r) for r in rows]


@router.post("/generate")
def generate_strategy(
    payload: StrategyGenerateRequest,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_EDITOR)
    ws_s = db.query(WorkspaceSetting).filter(WorkspaceSetting.workspace_id == ws.id).first()
    inputs = payload.model_dump()
    output, mode = generate_marketing_strategy(inputs, ws_s)
    title = f"{payload.business_name} – {payload.product_name} ({payload.campaign_duration})"
    row = MarketingStrategy(
        workspace_id=ws.id,
        title=title,
        inputs=inputs,
        output=output,
        generation_mode=mode,
        is_demo=False,
    )
    db.add(row)
    if ws_s:
        ws_s.ai_credits_used = (ws_s.ai_credits_used or 0) + 12
    db.add(Notification(
        workspace_id=ws.id,
        category="AI",
        title="New AI Marketing Strategy Generated",
        message=f"Strategy '{title}' saved using {mode}.",
    ))
    db.commit()
    db.refresh(row)
    return _serialize(row)


@router.put("/strategies/{strategy_id}")
def update_strategy(
    strategy_id: int,
    payload: StrategyUpdateRequest,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_EDITOR)
    row = db.query(MarketingStrategy).filter(MarketingStrategy.id == strategy_id, MarketingStrategy.workspace_id == ws.id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Strategy not found.")
    if payload.title is not None:
        row.title = payload.title.strip()
    if payload.output is not None:
        row.output = payload.output
    db.commit()
    db.refresh(row)
    return _serialize(row)


@router.delete("/strategies/{strategy_id}")
def delete_strategy(
    strategy_id: int,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_EDITOR)
    row = db.query(MarketingStrategy).filter(MarketingStrategy.id == strategy_id, MarketingStrategy.workspace_id == ws.id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Strategy not found.")
    db.delete(row)
    db.commit()
    return {"deleted": True}


@router.post("/strategies/{strategy_id}/convert-to-campaign")
def convert_to_campaign(
    strategy_id: int,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_EDITOR)
    row = db.query(MarketingStrategy).filter(MarketingStrategy.id == strategy_id, MarketingStrategy.workspace_id == ws.id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Strategy not found.")
    inp = row.inputs or {}
    out = row.output or {}
    alloc = out.get("budget_allocation") or []
    primary_platform = alloc[0]["platform"] if alloc else (inp.get("preferred_platforms") or ["Instagram"])[0]
    budget = float(inp.get("campaign_budget", 5000) or 5000)
    today = datetime.now(timezone.utc).date()
    c = Campaign(
        workspace_id=ws.id,
        name=f"{inp.get('product_name', row.title)} Launch Campaign",
        description=str(out.get("marketing_strategy", ""))[:600],
        objective=str(inp.get("marketing_objective", "Conversions")).split("&")[0].strip()[:60],
        campaign_type="Search" if primary_platform == "Search Ads" else "Paid Social",
        platform=primary_platform,
        target_audience=str(inp.get("target_audience", ""))[:280],
        target_location=str(inp.get("target_location", "Global"))[:180],
        budget=budget,
        daily_budget=round(budget / 30.0, 2),
        start_date=today.isoformat(),
        end_date=(today + timedelta(days=30)).isoformat(),
        status="Draft",
        ad_headline=f"Discover {inp.get('product_name', 'Our Solution')}",
        ad_content=str(out.get("market_research_summary", ""))[:500],
        call_to_action="Learn More",
        is_demo=False,
    )
    db.add(c)
    db.add(Notification(
        workspace_id=ws.id,
        category="Campaign",
        title="Strategy converted to Draft Campaign",
        message=f"Created '{c.name}' from AI Marketing Studio.",
    ))
    db.commit()
    db.refresh(c)
    return {"campaign_id": c.id, "name": c.name, "platform": c.platform, "status": c.status}
