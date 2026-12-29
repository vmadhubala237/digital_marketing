from datetime import datetime, timezone
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.auth import ROLE_EDITOR, ROLE_MANAGER, ROLE_VIEWER, get_current_user, resolve_workspace
from app.database import get_db
from app.models import AgentLog, AgentRun, AgentTask, User, WorkspaceSetting
from app.schemas import AgentApprovalRequest, AgentRunRequest
from app.services.agents import (
    AGENT_DEFINITIONS,
    create_agent_run_record,
    execute_agent_run_background,
    retry_agent_task,
    run_multi_agent_workflow,
)

router = APIRouter(prefix="/api/agents", tags=["AI Agent Command Center"])


def _serialize_run(run: AgentRun) -> dict:
    return {
        "id": run.id,
        "user_request": run.user_request,
        "objective": run.objective,
        "status": run.status,
        "selected_agents": run.selected_agents or [],
        "final_output": run.final_output,
        "generation_mode": run.generation_mode,
        "created_at": run.created_at.isoformat() if run.created_at else None,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        "tasks": [
            {
                "id": t.id,
                "agent_key": t.agent_key,
                "agent_name": t.agent_name,
                "sequence_order": t.sequence_order,
                "status": t.status,
                "progress": t.progress,
                "current_task": t.current_task,
                "input_context": t.input_context or {},
                "output_data": t.output_data,
                "error_message": t.error_message,
                "requires_approval": t.requires_approval,
                "approved": t.approved,
                "started_at": t.started_at.isoformat() if t.started_at else None,
                "completed_at": t.completed_at.isoformat() if t.completed_at else None,
            }
            for t in run.tasks
        ],
        "logs": [
            {
                "id": l.id,
                "agent_key": l.agent_key,
                "level": l.level,
                "message": l.message,
                "created_at": l.created_at.isoformat() if l.created_at else None,
            }
            for l in run.logs
        ],
    }


@router.get("/definitions")
def list_agent_definitions():
    return AGENT_DEFINITIONS


@router.get("/runs")
def list_runs(
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_VIEWER)
    rows = db.query(AgentRun).filter(AgentRun.workspace_id == ws.id).order_by(AgentRun.id.desc()).limit(25).all()
    return [_serialize_run(r) for r in rows]


@router.get("/runs/{run_id}")
def get_run_detail(
    run_id: int,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_VIEWER)
    run = db.query(AgentRun).filter(AgentRun.id == run_id, AgentRun.workspace_id == ws.id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Agent run not found.")
    return _serialize_run(run)


@router.post("/runs")
def trigger_run(
    payload: AgentRunRequest,
    background_tasks: BackgroundTasks,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_EDITOR)
    ws_s = db.query(WorkspaceSetting).filter(WorkspaceSetting.workspace_id == ws.id).first()
    if ws_s:
        ws_s.ai_credits_used = (ws_s.ai_credits_used or 0) + 18
        db.commit()

    if payload.run_in_background:
        run, _ = create_agent_run_record(
            db=db,
            workspace=ws,
            ws_settings=ws_s,
            user_request=payload.user_request.strip(),
            objective=payload.objective,
            selected_agents=payload.selected_agents or None,
            require_approval_gate=payload.require_approval_gate,
        )
        background_tasks.add_task(execute_agent_run_background, db.get_bind(), run.id, ws.id)
        return JSONResponse(status_code=202, content=_serialize_run(run))

    run = run_multi_agent_workflow(
        db=db,
        workspace=ws,
        ws_settings=ws_s,
        user_request=payload.user_request.strip(),
        objective=payload.objective,
        selected_agents=payload.selected_agents or None,
        require_approval_gate=payload.require_approval_gate,
    )
    return _serialize_run(run)


@router.post("/tasks/{task_id}/retry")
def retry_task(
    task_id: int,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_EDITOR)
    task = db.query(AgentTask).filter(AgentTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Agent task not found.")
    run = db.query(AgentRun).filter(AgentRun.id == task.run_id, AgentRun.workspace_id == ws.id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found for workspace.")
    ws_s = db.query(WorkspaceSetting).filter(WorkspaceSetting.workspace_id == ws.id).first()
    retry_agent_task(db, run, task, ws, ws_s)
    db.refresh(run)
    return _serialize_run(run)


@router.post("/tasks/{task_id}/approve")
def approve_task(
    task_id: int,
    payload: AgentApprovalRequest,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_MANAGER)
    task = db.query(AgentTask).filter(AgentTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Agent task not found.")
    run = db.query(AgentRun).filter(AgentRun.id == task.run_id, AgentRun.workspace_id == ws.id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found.")

    if task.status != "Waiting for Approval":
        raise HTTPException(status_code=409, detail="This task is not waiting for approval.")
    task.approved = payload.approved
    task.status = "Completed" if payload.approved else "Failed"
    task.completed_at = datetime.now(timezone.utc)
    task.current_task = (
        "Human approved — ready for manual execution"
        if payload.approved
        else f"Rejected by reviewer{': ' + payload.note if payload.note else ''}"
    )
    db.add(AgentLog(
        run_id=run.id,
        agent_key=task.agent_key,
        level="SUCCESS" if payload.approved else "WARNING",
        message=task.current_task,
    ))
    if all(t.status in ("Completed", "Failed") for t in run.tasks):
        run.status = "Completed" if all(t.status == "Completed" for t in run.tasks) else "Failed"
        run.completed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(run)
    return _serialize_run(run)
