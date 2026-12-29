from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth import (
    ROLE_ADMIN,
    ROLE_MANAGER,
    ROLE_VIEWER,
    get_current_user,
    list_accessible_workspaces,
    resolve_workspace,
)
from app.config import settings
from app.database import get_db
from app.models import (
    Campaign,
    Competitor,
    GeneratedContent,
    MarketingStrategy,
    Notification,
    Report,
    TeamMember,
    User,
    Workspace,
    WorkspaceSetting,
)
from app.schemas import (
    SettingsUpdate,
    TeamMemberCreate,
    TeamMemberUpdate,
    WorkspaceCreate,
    WorkspaceUpdate,
)
from app.security import decrypt_secret, encrypt_secret, mask_secret
from app.seed import clear_workspace_demo_data, seed_workspace_demo_data
from app.services.ai_service import get_effective_ai_config

router = APIRouter(prefix="/api/workspace", tags=["Workspace & Settings"])


def _get_or_create_settings(db: Session, workspace_id: int) -> WorkspaceSetting:
    ws_s = db.query(WorkspaceSetting).filter(WorkspaceSetting.workspace_id == workspace_id).first()
    if not ws_s:
        ws_s = WorkspaceSetting(workspace_id=workspace_id, ai_provider="none")
        db.add(ws_s)
        db.commit()
        db.refresh(ws_s)
    return ws_s


def _serialize_ws(w: Workspace) -> dict:
    return {
        "id": w.id,
        "name": w.name,
        "business_name": w.business_name,
        "industry": w.industry,
        "description": w.description,
        "website": w.website,
        "currency": w.currency,
        "timezone": w.timezone,
        "plan": w.plan,
        "has_demo_data": w.has_demo_data,
        "created_at": w.created_at.isoformat() if w.created_at else None,
    }


@router.get("")
def list_workspaces(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [{**_serialize_ws(w), "workspace_role": role} for w, role in list_accessible_workspaces(db, user)]


@router.post("")
def create_workspace(
    payload: WorkspaceCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    w = Workspace(
        owner_id=user.id,
        name=payload.name.strip(),
        business_name=payload.business_name.strip(),
        industry=payload.industry.strip(),
        description=payload.description.strip(),
        website=payload.website.strip(),
        currency=payload.currency,
        timezone=payload.timezone,
    )
    db.add(w)
    db.flush()
    db.add(WorkspaceSetting(workspace_id=w.id, ai_provider="none"))
    db.add(TeamMember(workspace_id=w.id, name=user.full_name, email=user.email, role="Admin", permissions=["all"], status="Active"))
    db.commit()
    if payload.load_demo_data and settings.DEMO_MODE:
        seed_workspace_demo_data(db, w)
    db.refresh(w)
    return _serialize_ws(w)


@router.put("/{workspace_id:int}")
def update_workspace(
    workspace_id: int,
    payload: WorkspaceUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    w = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_ADMIN)
    for field in ("name", "business_name", "industry", "description", "website", "currency", "timezone"):
        val = getattr(payload, field)
        if val is not None:
            setattr(w, field, val.strip() if isinstance(val, str) else val)
    db.commit()
    db.refresh(w)
    return _serialize_ws(w)


@router.get("/settings")
def get_settings(
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_MANAGER)
    s = _get_or_create_settings(db, ws.id)
    eff = get_effective_ai_config(s)
    has_key = bool(decrypt_secret(s.ai_api_key))
    return {
        "workspace": _serialize_ws(ws),
        "ai_provider": s.ai_provider,
        "ai_model": s.ai_model,
        "ai_base_url": s.ai_base_url,
        "ai_key_configured": has_key,
        "ai_key_hint": mask_secret(s.ai_api_key),
        "effective_mode": f"live_llm:{eff['provider']}" if eff["provider"] != "none" else "local_engine",
        "notify_campaigns": s.notify_campaigns,
        "notify_ai_tasks": s.notify_ai_tasks,
        "notify_performance": s.notify_performance,
        "notify_account": s.notify_account,
        "alert_ctr_threshold": s.alert_ctr_threshold,
        "alert_roas_threshold": s.alert_roas_threshold,
        "two_factor_enabled": s.two_factor_enabled,
        "session_timeout_minutes": s.session_timeout_minutes,
        "ai_credits_used": s.ai_credits_used,
        "ai_credits_limit": s.ai_credits_limit,
        "integrations": [
            {
                "id": "llm",
                "name": "External LLM Provider",
                "category": "AI",
                "connected": eff["provider"] != "none",
                "status": f"Configured ({eff['provider']})" if eff["provider"] != "none" else "Not Connected (Using Local Engine)",
            },
            {
                "id": "meta_social",
                "name": "Instagram / Facebook Publishing",
                "category": "Social",
                "connected": False,
                "status": "Not Connected (Local Scheduling Mode)",
            },
            {
                "id": "google_ads",
                "name": "External Paid Ads Platforms",
                "category": "Advertising",
                "connected": False,
                "status": "Intentionally Disconnected (Standalone Mode)",
            },
            {
                "id": "webhooks",
                "name": "External REST / Webhook API",
                "category": "Automation",
                "connected": False,
                "status": "Not Connected",
            },
        ],
    }


@router.put("/settings")
def update_settings(
    payload: SettingsUpdate,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_ADMIN)
    s = _get_or_create_settings(db, ws.id)
    for field in (
        "ai_provider", "ai_model", "ai_base_url",
        "notify_campaigns", "notify_ai_tasks", "notify_performance", "notify_account",
        "alert_ctr_threshold", "alert_roas_threshold",
        "two_factor_enabled", "session_timeout_minutes",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(s, field, val)
    if payload.clear_api_key:
        s.ai_api_key = ""
    elif payload.ai_api_key:
        s.ai_api_key = encrypt_secret(payload.ai_api_key.strip())
    db.commit()
    return get_settings(workspace_id=ws.id, user=user, db=db)


@router.get("/team")
def list_team(
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_MANAGER)
    members = db.query(TeamMember).filter(TeamMember.workspace_id == ws.id).order_by(TeamMember.id.asc()).all()
    return [
        {
            "id": m.id,
            "name": m.name,
            "email": m.email,
            "role": m.role,
            "permissions": m.permissions or [],
            "status": m.status,
            "invited_at": m.invited_at.isoformat() if m.invited_at else None,
        }
        for m in members
    ]


@router.post("/team")
def invite_member(
    payload: TeamMemberCreate,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_ADMIN)
    if db.query(TeamMember).filter(TeamMember.workspace_id == ws.id, TeamMember.email == payload.email.lower()).first():
        raise HTTPException(status_code=409, detail="That email is already on this team.")
    m = TeamMember(
        workspace_id=ws.id,
        name=payload.name.strip(),
        email=payload.email.strip().lower(),
        role=payload.role,
        permissions=payload.permissions,
        status=payload.status,
    )
    db.add(m)
    db.commit()
    db.refresh(m)
    return {"id": m.id, "name": m.name, "email": m.email, "role": m.role, "permissions": m.permissions, "status": m.status}


@router.put("/team/{member_id}")
def update_member(
    member_id: int,
    payload: TeamMemberUpdate,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_ADMIN)
    m = db.query(TeamMember).filter(TeamMember.id == member_id, TeamMember.workspace_id == ws.id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Team member not found.")
    if payload.role is not None:
        m.role = payload.role
    if payload.permissions is not None:
        m.permissions = payload.permissions
    if payload.status is not None:
        m.status = payload.status
    db.commit()
    return {"id": m.id, "name": m.name, "email": m.email, "role": m.role, "permissions": m.permissions, "status": m.status}


@router.delete("/team/{member_id}")
def delete_member(
    member_id: int,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_ADMIN)
    m = db.query(TeamMember).filter(TeamMember.id == member_id, TeamMember.workspace_id == ws.id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Team member not found.")
    if m.email == user.email:
        raise HTTPException(status_code=400, detail="The workspace owner cannot be removed.")
    db.delete(m)
    db.commit()
    return {"deleted": True}


@router.get("/notifications")
def list_notifications(
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_VIEWER)
    rows = db.query(Notification).filter(Notification.workspace_id == ws.id).order_by(Notification.id.desc()).limit(30).all()
    return [
        {
            "id": n.id,
            "category": n.category,
            "title": n.title,
            "message": n.message,
            "is_read": n.is_read,
            "created_at": n.created_at.isoformat() if n.created_at else None,
        }
        for n in rows
    ]


@router.post("/notifications/read-all")
def mark_all_read(
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_VIEWER)
    db.query(Notification).filter(Notification.workspace_id == ws.id).update({"is_read": True})
    db.commit()
    return {"ok": True}


@router.post("/demo-data/load")
def load_demo(
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_ADMIN)
    if not settings.DEMO_MODE:
        raise HTTPException(status_code=403, detail="Demo data seeding is disabled in this environment.")
    seed_workspace_demo_data(db, ws)
    return {"message": "Simulated demo dataset loaded.", "has_demo_data": True}


@router.post("/demo-data/clear")
def clear_demo(
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_ADMIN)
    clear_workspace_demo_data(db, ws.id, mark_flag=True)
    return {"message": "Simulated demo data cleared.", "has_demo_data": False}


@router.get("/search")
def global_search(
    workspace_id: int = Query(...),
    q: str = Query(..., min_length=1),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_VIEWER)
    term = f"%{q.strip()}%"
    results = []
    for c in db.query(Campaign).filter(Campaign.workspace_id == ws.id, Campaign.name.ilike(term)).limit(5).all():
        results.append({"type": "Campaign", "id": c.id, "title": c.name, "subtitle": f"{c.platform} • {c.status}", "route": f"/campaigns/{c.id}"})
    for s in db.query(MarketingStrategy).filter(MarketingStrategy.workspace_id == ws.id, MarketingStrategy.title.ilike(term)).limit(4).all():
        results.append({"type": "Strategy", "id": s.id, "title": s.title, "subtitle": "AI Marketing Studio", "route": "/studio"})
    for cnt in db.query(GeneratedContent).filter(GeneratedContent.workspace_id == ws.id, GeneratedContent.title.ilike(term)).limit(4).all():
        results.append({"type": "Content", "id": cnt.id, "title": cnt.title, "subtitle": f"{cnt.platform} • {cnt.content_type}", "route": "/content"})
    for comp in db.query(Competitor).filter(Competitor.workspace_id == ws.id, Competitor.name.ilike(term)).limit(4).all():
        results.append({"type": "Competitor", "id": comp.id, "title": comp.name, "subtitle": comp.industry or "Competitor", "route": "/competitors"})
    for r in db.query(Report).filter(Report.workspace_id == ws.id, Report.title.ilike(term)).limit(4).all():
        results.append({"type": "Report", "id": r.id, "title": r.title, "subtitle": r.report_type, "route": "/reports"})
    return results
