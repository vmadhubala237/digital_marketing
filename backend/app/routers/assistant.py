from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth import get_current_user, resolve_workspace
from app.database import get_db
from app.models import AssistantMessage, User, WorkspaceSetting
from app.schemas import AssistantChatRequest
from app.services.ai_service import generate_assistant_reply
from app.services.analytics import aggregate_analytics

router = APIRouter(prefix="/api/assistant", tags=["Global AI Assistant"])


@router.get("/history")
def get_history(
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id)
    rows = (
        db.query(AssistantMessage)
        .filter(AssistantMessage.workspace_id == ws.id)
        .order_by(AssistantMessage.id.desc())
        .limit(60)
        .all()
    )
    return [
        {
            "id": m.id,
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
    ws = resolve_workspace(db, user, workspace_id)
    ws_s = db.query(WorkspaceSetting).filter(WorkspaceSetting.workspace_id == ws.id).first()

    analytics = aggregate_analytics(db, ws.id, campaign_id=payload.campaign_id)
    context = {
        "workspace_name": ws.business_name,
        "industry": ws.industry,
        "current_page": payload.current_page,
        "has_demo_data": analytics["has_demo_data"],
        "kpis": analytics["kpis"],
        "campaigns": analytics["top_campaigns"][:6],
    }

    user_msg = AssistantMessage(workspace_id=ws.id, role="user", content=payload.message.strip())
    db.add(user_msg)
    db.flush()

    reply_text, actions, mode = generate_assistant_reply(payload.message.strip(), context, ws_s)
    bot_msg = AssistantMessage(
        workspace_id=ws.id,
        role="assistant",
        content=reply_text,
        metadata_json={"suggestions": actions, "generation_mode": mode},
    )
    db.add(bot_msg)
    if ws_s:
        ws_s.ai_credits_used = (ws_s.ai_credits_used or 0) + 2
    db.commit()
    db.refresh(bot_msg)

    return {
        "id": bot_msg.id,
        "role": "assistant",
        "content": bot_msg.content,
        "metadata": bot_msg.metadata_json,
        "created_at": bot_msg.created_at.isoformat() if bot_msg.created_at else None,
    }


@router.delete("/history")
def clear_history(
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id)
    db.query(AssistantMessage).filter(AssistantMessage.workspace_id == ws.id).delete()
    db.commit()
    return {"cleared": True}
