from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth import ROLE_EDITOR, ROLE_VIEWER, get_current_user, resolve_workspace
from app.database import get_db
from app.models import CalendarEvent, Campaign, GeneratedContent, User
from app.schemas import CalendarEventCreate, CalendarEventUpdate

router = APIRouter(prefix="/api/calendar", tags=["Content Calendar"])


def _serialize(e: CalendarEvent, campaign_map: dict[int, str]) -> dict:
    return {
        "id": e.id,
        "campaign_id": e.campaign_id,
        "campaign_name": campaign_map.get(e.campaign_id) if e.campaign_id else None,
        "content_id": e.content_id,
        "title": e.title,
        "platform": e.platform,
        "content_type": e.content_type,
        "description": e.description,
        "scheduled_at": e.scheduled_at,
        "status": e.status,
        "note": e.note,
        "is_demo": e.is_demo,
    }


def _check_links(db: Session, ws_id: int, campaign_id, content_id=None):
    for model, rid, label in ((Campaign, campaign_id, "Campaign"), (GeneratedContent, content_id, "Content")):
        if rid and not db.query(model).filter(model.id == rid, model.workspace_id == ws_id).first():
            raise HTTPException(status_code=404, detail=f"{label} not found in this workspace.")


@router.get("")
def list_events(
    workspace_id: int = Query(...),
    platform: Optional[str] = Query(None),
    campaign_id: Optional[int] = Query(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_VIEWER)
    q = db.query(CalendarEvent).filter(CalendarEvent.workspace_id == ws.id)
    if platform and platform.lower() != "all":
        q = q.filter(CalendarEvent.platform == platform)
    if campaign_id:
        q = q.filter(CalendarEvent.campaign_id == campaign_id)
    camps = {c.id: c.name for c in db.query(Campaign).filter(Campaign.workspace_id == ws.id).all()}
    rows = q.order_by(CalendarEvent.scheduled_at.asc()).all()
    return [_serialize(r, camps) for r in rows]


@router.post("")
def create_event(
    payload: CalendarEventCreate,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_EDITOR)
    _check_links(db, ws.id, payload.campaign_id, payload.content_id)
    # Never mark externally published without a real integration
    safe_status = payload.status if payload.status in ("Draft", "Scheduled", "Published", "Failed") else "Scheduled"
    row = CalendarEvent(
        workspace_id=ws.id,
        campaign_id=payload.campaign_id,
        content_id=payload.content_id,
        title=payload.title.strip(),
        platform=payload.platform,
        content_type=payload.content_type,
        description=payload.description.strip(),
        scheduled_at=payload.scheduled_at,
        status=safe_status,
        note="Local schedule only — connect a real publishing API in Settings to auto-publish.",
        is_demo=False,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    camps = {c.id: c.name for c in db.query(Campaign).filter(Campaign.workspace_id == ws.id).all()}
    return _serialize(row, camps)


@router.put("/{event_id}")
def update_event(
    event_id: int,
    payload: CalendarEventUpdate,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_EDITOR)
    row = db.query(CalendarEvent).filter(CalendarEvent.id == event_id, CalendarEvent.workspace_id == ws.id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Calendar event not found.")
    _check_links(db, ws.id, payload.campaign_id)
    for field in ("title", "platform", "content_type", "description", "scheduled_at", "status", "campaign_id"):
        val = getattr(payload, field)
        if val is not None:
            setattr(row, field, val)
    db.commit()
    db.refresh(row)
    camps = {c.id: c.name for c in db.query(Campaign).filter(Campaign.workspace_id == ws.id).all()}
    return _serialize(row, camps)


@router.delete("/{event_id}")
def delete_event(
    event_id: int,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_EDITOR)
    row = db.query(CalendarEvent).filter(CalendarEvent.id == event_id, CalendarEvent.workspace_id == ws.id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Calendar event not found.")
    db.delete(row)
    db.commit()
    return {"deleted": True}
