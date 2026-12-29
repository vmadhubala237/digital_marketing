from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth import get_current_user, resolve_workspace
from app.database import get_db
from app.models import GeneratedContent, User, WorkspaceSetting
from app.schemas import ContentGenerateRequest, ContentSaveRequest, ContentUpdateRequest
from app.services.ai_service import generate_content_assets

router = APIRouter(prefix="/api/content", tags=["AI Content Studio"])


def _serialize(r: GeneratedContent) -> dict:
    return {
        "id": r.id,
        "title": r.title,
        "content_type": r.content_type,
        "platform": r.platform,
        "product_service": r.product_service,
        "target_audience": r.target_audience,
        "brand_tone": r.brand_tone,
        "language": r.language,
        "objective": r.objective,
        "keywords": r.keywords,
        "body": r.body,
        "variations": r.variations or [],
        "hashtags": r.hashtags or [],
        "status": r.status,
        "generation_mode": r.generation_mode,
        "is_demo": r.is_demo,
        "created_at": r.created_at.isoformat() if r.created_at else None,
        "updated_at": r.updated_at.isoformat() if r.updated_at else None,
    }


@router.get("")
def list_content(
    workspace_id: int = Query(...),
    platform: Optional[str] = Query(None),
    content_type: Optional[str] = Query(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id)
    q = db.query(GeneratedContent).filter(GeneratedContent.workspace_id == ws.id)
    if platform and platform.lower() != "all":
        q = q.filter(GeneratedContent.platform == platform)
    if content_type and content_type.lower() != "all":
        q = q.filter(GeneratedContent.content_type == content_type)
    return [_serialize(r) for r in q.order_by(GeneratedContent.id.desc()).all()]


@router.post("/generate")
def generate_content(
    payload: ContentGenerateRequest,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id)
    ws_s = db.query(WorkspaceSetting).filter(WorkspaceSetting.workspace_id == ws.id).first()
    asset, mode = generate_content_assets(payload.model_dump(), ws_s)
    if ws_s:
        ws_s.ai_credits_used = (ws_s.ai_credits_used or 0) + 4
        db.commit()
    return {**asset, "generation_mode": mode}


@router.post("")
def save_content(
    payload: ContentSaveRequest,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id)
    row = GeneratedContent(
        workspace_id=ws.id,
        title=payload.title.strip(),
        content_type=payload.content_type,
        platform=payload.platform,
        product_service=payload.product_service,
        target_audience=payload.target_audience,
        brand_tone=payload.brand_tone,
        language=payload.language,
        objective=payload.objective,
        keywords=payload.keywords,
        body=payload.body,
        variations=payload.variations,
        hashtags=payload.hashtags,
        status=payload.status,
        generation_mode=payload.generation_mode,
        is_demo=False,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _serialize(row)


@router.put("/{content_id}")
def update_content(
    content_id: int,
    payload: ContentUpdateRequest,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id)
    row = db.query(GeneratedContent).filter(GeneratedContent.id == content_id, GeneratedContent.workspace_id == ws.id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Content item not found.")
    for field in ("title", "body", "status", "hashtags", "variations"):
        val = getattr(payload, field)
        if val is not None:
            setattr(row, field, val)
    db.commit()
    db.refresh(row)
    return _serialize(row)


@router.delete("/{content_id}")
def delete_content(
    content_id: int,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id)
    row = db.query(GeneratedContent).filter(GeneratedContent.id == content_id, GeneratedContent.workspace_id == ws.id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Content item not found.")
    db.delete(row)
    db.commit()
    return {"deleted": True}
