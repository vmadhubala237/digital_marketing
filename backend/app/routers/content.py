import json
import re
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.auth import ROLE_EDITOR, ROLE_VIEWER, get_current_user, resolve_workspace
from app.database import get_db
from app.models import GeneratedContent, User, WorkspaceSetting
from app.schemas import ContentGenerateRequest, ContentSaveRequest, ContentUpdateRequest
from app.services.content_studio_engine import (
    PLATFORM_CONTENT_TYPES,
    generate_advanced_content,
    get_content_catalog,
)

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
        "extra_fields": r.extra_fields or {},
        "structured_variations": r.structured_variations or [],
        "status": r.status,
        "generation_mode": r.generation_mode,
        "is_demo": r.is_demo,
        "created_at": r.created_at.isoformat() if r.created_at else None,
        "updated_at": r.updated_at.isoformat() if r.updated_at else None,
    }


@router.get("/catalog")
def content_catalog():
    return get_content_catalog()


@router.get("")
def list_content(
    workspace_id: int = Query(...),
    platform: Optional[str] = Query(None),
    content_type: Optional[str] = Query(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_VIEWER)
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
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_EDITOR)
    allowed_types = PLATFORM_CONTENT_TYPES.get(payload.platform)
    if allowed_types and payload.content_type not in allowed_types:
        raise HTTPException(
            status_code=422,
            detail=f"'{payload.content_type}' is not valid for {payload.platform}. Choose from: {', '.join(allowed_types)}.",
        )
    ws_s = db.query(WorkspaceSetting).filter(WorkspaceSetting.workspace_id == ws.id).first()
    asset, mode = generate_advanced_content(payload.model_dump(), ws_s)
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
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_EDITOR)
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
        extra_fields=payload.extra_fields,
        structured_variations=payload.structured_variations,
        status=payload.status,
        generation_mode=payload.generation_mode,
        is_demo=False,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _serialize(row)


@router.get("/{content_id}/export")
def export_content(
    content_id: int,
    workspace_id: int = Query(...),
    format: str = Query("md", pattern="^(md|txt|json)$"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_VIEWER)
    row = db.query(GeneratedContent).filter(GeneratedContent.id == content_id, GeneratedContent.workspace_id == ws.id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Content item not found.")

    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", row.title)[:50] or f"content_{row.id}"
    if format == "json":
        return Response(
            content=json.dumps(_serialize(row), indent=2, ensure_ascii=False),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{safe}.json"'},
        )
    tags_line = " ".join(row.hashtags or [])
    body_text = (
        f"# {row.title}\n\n"
        f"Platform: {row.platform} | Format: {row.content_type} | Language: {row.language} | Tone: {row.brand_tone}\n\n"
        f"{row.body}\n\n{tags_line}\n"
    )
    media = "text/markdown; charset=utf-8" if format == "md" else "text/plain; charset=utf-8"
    return Response(
        content=body_text,
        media_type=media,
        headers={"Content-Disposition": f'attachment; filename="{safe}.{format}"'},
    )


@router.put("/{content_id}")
def update_content(
    content_id: int,
    payload: ContentUpdateRequest,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_EDITOR)
    row = db.query(GeneratedContent).filter(GeneratedContent.id == content_id, GeneratedContent.workspace_id == ws.id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Content item not found.")
    for field in ("title", "body", "status", "hashtags", "variations", "structured_variations"):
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
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_EDITOR)
    row = db.query(GeneratedContent).filter(GeneratedContent.id == content_id, GeneratedContent.workspace_id == ws.id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Content item not found.")
    db.delete(row)
    db.commit()
    return {"deleted": True}
