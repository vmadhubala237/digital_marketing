from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth import ROLE_EDITOR, ROLE_MANAGER, ROLE_VIEWER, get_current_user, resolve_workspace
from app.database import get_db
from app.models import AIRecommendation, Campaign, Notification, User
from app.schemas import RecommendationStatusUpdate
from app.services.optimizer import generate_recommendations_for_workspace

router = APIRouter(prefix="/api/optimization", tags=["AI Optimization Engine"])


def _serialize(r: AIRecommendation, camp_map: dict[int, str]) -> dict:
    return {
        "id": r.id,
        "campaign_id": r.campaign_id,
        "campaign_name": camp_map.get(r.campaign_id) if r.campaign_id else "Workspace-wide",
        "category": r.category,
        "title": r.title,
        "problem_identified": r.problem_identified,
        "evidence": r.evidence,
        "suggested_improvement": r.suggested_improvement,
        "expected_impact": r.expected_impact,
        "confidence_level": r.confidence_level or "Medium (70%)",
        "actual_outcome": r.actual_outcome or "",
        "priority": r.priority,
        "status": r.status,
        "is_demo": r.is_demo,
        "created_at": r.created_at.isoformat() if r.created_at else None,
        "updated_at": r.updated_at.isoformat() if r.updated_at else None,
    }


@router.get("")
def list_recommendations(
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_VIEWER)
    camps = {c.id: c.name for c in db.query(Campaign).filter(Campaign.workspace_id == ws.id).all()}
    rows = db.query(AIRecommendation).filter(AIRecommendation.workspace_id == ws.id).order_by(AIRecommendation.id.desc()).all()
    return [_serialize(r, camps) for r in rows]


@router.post("/generate")
def regenerate_recommendations(
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_EDITOR)
    generate_recommendations_for_workspace(db, ws.id, replace_pending=True)
    return list_recommendations(workspace_id=ws.id, user=user, db=db)


@router.put("/{rec_id}/status")
def update_recommendation_status(
    rec_id: int,
    payload: RecommendationStatusUpdate,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_MANAGER)
    row = db.query(AIRecommendation).filter(AIRecommendation.id == rec_id, AIRecommendation.workspace_id == ws.id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Recommendation not found.")
    row.status = payload.status
    if payload.actual_outcome is not None:
        row.actual_outcome = payload.actual_outcome.strip()
    db.add(Notification(
        workspace_id=ws.id,
        category="AI",
        title=f"Recommendation {payload.status}",
        message=f"'{row.title}' marked as {payload.status}. No external ad budgets were auto-modified.",
    ))
    db.commit()
    db.refresh(row)
    camps = {c.id: c.name for c in db.query(Campaign).filter(Campaign.workspace_id == ws.id).all()}
    return _serialize(row, camps)
