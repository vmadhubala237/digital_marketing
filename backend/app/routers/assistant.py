from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.auth import ROLE_EDITOR, ROLE_VIEWER, get_current_user, resolve_workspace
from app.database import get_db
from app.models import AssistantMessage, User, WorkspaceSetting
from app.schemas import AssistantChatRequest
from app.services.copilot_kb import COPILOT_IDENTITY, retrieve_knowledge
from app.services.copilot_service import generate_copilot_reply

router = APIRouter(prefix="/api/assistant", tags=["Global AI Assistant"])


@router.get("/config")
def get_copilot_config():
    return COPILOT_IDENTITY


@router.get("/knowledge")
def search_project_knowledge(
    q: str = Query(..., min_length=1),
    user: User = Depends(get_current_user),
):
    return {"query": q, "chunks": retrieve_knowledge(q, top_k=4)}


@router.get("/sessions")
def list_sessions(
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_VIEWER)
    rows = (
        db.query(
            AssistantMessage.session_id,
            func.min(AssistantMessage.created_at).label("started_at"),
            func.max(AssistantMessage.id).label("last_id"),
            func.count(AssistantMessage.id).label("message_count"),
        )
        .filter(AssistantMessage.workspace_id == ws.id)
        .group_by(AssistantMessage.session_id)
        .order_by(func.max(AssistantMessage.id).desc())
        .limit(20)
        .all()
    )
    out = []
    for row in rows:
        first_user = (
            db.query(AssistantMessage)
            .filter(
                AssistantMessage.workspace_id == ws.id,
                AssistantMessage.session_id == row.session_id,
                AssistantMessage.role == "user",
            )
            .order_by(AssistantMessage.id.asc())
            .first()
        )
        out.append({
            "session_id": row.session_id,
            "title": (first_user.content[:60] if first_user else "Conversation"),
            "message_count": int(row.message_count),
            "started_at": row.started_at.isoformat() if row.started_at else None,
        })
    return out


@router.get("/history")
def get_history(
    workspace_id: int = Query(...),
    session_id: str = Query("default"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_VIEWER)
    rows = (
        db.query(AssistantMessage)
        .filter(AssistantMessage.workspace_id == ws.id, AssistantMessage.session_id == session_id)
        .order_by(AssistantMessage.id.desc())
        .limit(60)
        .all()
    )
    return [
        {
            "id": m.id,
            "session_id": m.session_id,
            "role": m.role,
            "content": m.content,
            "metadata": m.metadata_json or {},
            "created_at": m.created_at.isoformat() if m.created_at else None,
        }
        for m in reversed(rows)
    ]


@router.post("/chat")
def chat_with_assistant(
    payload: AssistantChatRequest,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_VIEWER)
    ws_s = db.query(WorkspaceSetting).filter(WorkspaceSetting.workspace_id == ws.id).first()
    sid = payload.session_id.strip() or "default"

    res = generate_copilot_reply(
        db=db,
        workspace=ws,
        ws_settings=ws_s,
        user_message=payload.message.strip(),
        session_id=sid,
        campaign_id=payload.campaign_id,
        current_page=payload.current_page,
    )

    user_msg = AssistantMessage(
        workspace_id=ws.id,
        session_id=sid,
        role="user",
        content=payload.message.strip(),
    )
    db.add(user_msg)
    db.flush()

    bot_msg = AssistantMessage(
        workspace_id=ws.id,
        session_id=sid,
        role="assistant",
        content=res["reply"],
        metadata_json={
            "suggestions": res["suggestions"],
            "generation_mode": res["generation_mode"],
            "intents": res["intents"],
            "sources": res["sources"],
        },
    )
    db.add(bot_msg)
    if ws_s:
        ws_s.ai_credits_used = (ws_s.ai_credits_used or 0) + 2
    db.commit()
    db.refresh(bot_msg)

    return {
        "id": bot_msg.id,
        "session_id": bot_msg.session_id,
        "role": "assistant",
        "content": bot_msg.content,
        "metadata": bot_msg.metadata_json,
        "created_at": bot_msg.created_at.isoformat() if bot_msg.created_at else None,
    }


@router.delete("/history")
def clear_history(
    workspace_id: int = Query(...),
    session_id: str = Query("default"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_EDITOR)
    db.query(AssistantMessage).filter(
        AssistantMessage.workspace_id == ws.id,
        AssistantMessage.session_id == session_id,
    ).delete()
    db.commit()
    return {"cleared": True, "session_id": session_id}
