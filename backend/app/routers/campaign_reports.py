from datetime import date
import json
import re
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.auth import (
    ROLE_ANALYST,
    ROLE_EDITOR,
    ROLE_MANAGER,
    ROLE_VIEWER,
    get_current_user,
    resolve_workspace,
    resolve_workspace_access,
)
from app.database import get_db
from app.models import (
    CampaignReport,
    CampaignReportRecommendation,
    Notification,
    User,
    WorkspaceSetting,
)
from app.schemas import CampaignReportRecUpdate
from app.services.report_optimizer import (
    MAX_BYTES,
    analyse,
    preview_report,
    trigger_report_optimization_agents,
)
from app.services.reports import (
    build_csv_for_campaign_report,
    build_pdf_for_campaign_report,
)

router = APIRouter(prefix="/api/campaign-optimization", tags=["Campaign Optimization"])

_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_ISO_RANGE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})\s+(?:to|-|–|—|/)\s+(\d{4}-\d{2}-\d{2})$", re.I)


def _validate_period(period: str) -> str:
    cleaned = (period or "").strip()
    if not cleaned:
        return ""
    if len(cleaned) > 80:
        raise HTTPException(422, "Reporting period must be 80 characters or fewer.")
    if any(ord(ch) < 32 for ch in cleaned):
        raise HTTPException(422, "Reporting period contains invalid characters.")
    if _ISO_DATE_RE.match(cleaned):
        try:
            date.fromisoformat(cleaned)
        except ValueError:
            raise HTTPException(422, "Reporting period contains an invalid calendar date.")
    elif m := _ISO_RANGE_RE.match(cleaned):
        try:
            start_d = date.fromisoformat(m.group(1))
            end_d = date.fromisoformat(m.group(2))
        except ValueError:
            raise HTTPException(422, "Reporting period contains an invalid calendar date.")
        if end_d < start_d:
            raise HTTPException(422, "Reporting period start date must be on or before end date.")
    return cleaned


def _validate_platform(platform: str) -> str:
    cleaned = (platform or "").strip() or "Generic"
    if len(cleaned) > 40:
        raise HTTPException(422, "Platform must be 40 characters or fewer.")
    if any(ord(ch) < 32 for ch in cleaned):
        raise HTTPException(422, "Platform contains invalid characters.")
    return cleaned


def _parse_column_mapping(raw_mapping: str) -> Optional[dict[str, str]]:
    text = (raw_mapping or "").strip()
    if not text:
        return None
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        raise HTTPException(422, "Column mapping must be valid JSON.")
    if not isinstance(obj, dict):
        raise HTTPException(422, "Column mapping must be a JSON object.")
    return {str(k): str(v) for k, v in obj.items() if v is not None and str(v).strip()}


def _serialize_rec(rec: CampaignReportRecommendation) -> dict:
    return {
        "id": rec.id,
        "report_id": rec.report_id,
        "campaign_name": rec.campaign_name,
        "identified_issue": rec.identified_issue,
        "supporting_kpi_values": rec.supporting_kpi_values or {},
        "explanation": rec.explanation or "",
        "recommended_action": rec.recommended_action,
        "expected_impact": rec.expected_impact or "",
        "confidence_level": rec.confidence_level or "Medium",
        "priority": rec.priority or "Medium",
        "supporting_evidence": rec.supporting_evidence or "",
        "agent_source": rec.agent_source or "Optimization Agent",
        "approval_status": rec.approval_status or "Pending",
        "implementation_status": rec.implementation_status or "Not Started",
        "notes": rec.notes or "",
        "actual_outcome": rec.actual_outcome or "",
        "created_at": rec.created_at.isoformat() if rec.created_at else None,
        "updated_at": rec.updated_at.isoformat() if rec.updated_at else None,
    }


def _out(r: CampaignReport) -> dict:
    parsed = json.loads(r.result_json)
    detailed = [_serialize_rec(rec) for rec in (r.recommendations or [])]
    if not detailed and parsed.get("detailed_recommendations"):
        detailed = parsed["detailed_recommendations"]
    return {
        "id": r.id,
        "filename": r.filename,
        "file_format": r.file_format or parsed.get("file_format", "CSV"),
        "file_size": r.file_size or parsed.get("file_size", 0),
        "platform": r.platform,
        "period": r.period,
        "column_mapping": r.column_mapping_json or parsed.get("column_mapping", {}),
        "ai_summary": r.ai_summary or "",
        "agent_run_id": r.agent_run_id,
        "data_source": "imported_report",
        "is_demo": False,
        "created_at": r.created_at.isoformat() if r.created_at else None,
        **parsed,
        "detailed_recommendations": detailed,
    }


def _get(db: Session, user: User, workspace_id: int, report_id: int, allowed_roles=ROLE_VIEWER) -> CampaignReport:
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=allowed_roles)
    r = db.query(CampaignReport).filter_by(id=report_id, workspace_id=ws.id).first()
    if not r:
        raise HTTPException(404, "Report not found.")
    return r


def _read_upload_bytes(file: UploadFile) -> tuple[str, bytes]:
    filename = (file.filename or "").strip()
    if not filename:
        raise HTTPException(422, "Uploaded file must have a filename (.csv, .xlsx, or .pdf).")
    try:
        data = file.file.read(MAX_BYTES + 1)
    except Exception:
        raise HTTPException(400, "Could not read the uploaded file.")
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "File exceeds 5 MB.")
    return filename, data


@router.post("/reports/preview")
def preview_upload(
    workspace_id: int = Query(..., gt=0),
    column_mapping: str = Form(""),
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_ANALYST)
    filename, data = _read_upload_bytes(file)
    mapping_dict = _parse_column_mapping(column_mapping)
    try:
        return preview_report(data, filename, column_mapping=mapping_dict)
    except ValueError as e:
        raise HTTPException(422, str(e))
    except RuntimeError as e:
        raise HTTPException(503, str(e))


@router.post("/reports", status_code=201)
def upload(
    workspace_id: int = Query(..., gt=0),
    platform: str = Form("Generic"),
    period: str = Form(""),
    column_mapping: str = Form(""),
    run_ai_agents: bool = Form(True),
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_ANALYST)
    clean_platform = _validate_platform(platform)
    clean_period = _validate_period(period)
    mapping_dict = _parse_column_mapping(column_mapping)
    filename, data = _read_upload_bytes(file)

    try:
        result = analyse(data, filename, column_mapping=mapping_dict, period=clean_period)
    except ValueError as e:
        raise HTTPException(422, str(e))
    except RuntimeError as e:
        raise HTTPException(503, str(e))

    ws_settings = db.query(WorkspaceSetting).filter(WorkspaceSetting.workspace_id == ws.id).first()

    try:
        agent_run_id = None
        ai_summary = ""
        recs_to_persist = list(result.get("detailed_recommendations", []))

        if run_ai_agents:
            run, agent_recs, ai_summary = trigger_report_optimization_agents(
                db=db,
                workspace=ws,
                ws_settings=ws_settings,
                filename=filename,
                platform=clean_platform,
                period=clean_period or result.get("date_range_detected", ""),
                analysis=result,
            )
            agent_run_id = run.id
            recs_to_persist = agent_recs

        payload = json.dumps(result, allow_nan=False)
        r = CampaignReport(
            workspace_id=ws.id,
            filename=filename[:200],
            file_format=result.get("file_format", "CSV")[:20],
            file_size=int(result.get("file_size", len(data))),
            platform=clean_platform,
            period=(clean_period or result.get("date_range_detected", ""))[:80],
            column_mapping_json=result.get("column_mapping", {}),
            ai_summary=ai_summary,
            agent_run_id=agent_run_id,
            result_json=payload,
        )
        db.add(r)
        db.flush()

        for rec in recs_to_persist:
            db.add(CampaignReportRecommendation(
                report_id=r.id,
                workspace_id=ws.id,
                campaign_name=str(rec.get("campaign_name", "Campaign"))[:200],
                identified_issue=str(rec.get("identified_issue", "Optimization Opportunity"))[:160],
                supporting_kpi_values=rec.get("supporting_kpi_values", {}),
                explanation=str(rec.get("explanation", "")),
                recommended_action=str(rec.get("recommended_action", "")),
                expected_impact=str(rec.get("expected_impact", ""))[:300],
                confidence_level=str(rec.get("confidence_level", "Medium"))[:60],
                priority=rec.get("priority") if rec.get("priority") in ("High", "Medium", "Low") else "Medium",
                supporting_evidence=str(rec.get("supporting_evidence", "")),
                agent_source=str(rec.get("agent_source", "Optimization Agent"))[:80],
                approval_status="Pending",
                implementation_status="Not Started",
            ))

        db.add(Notification(
            workspace_id=ws.id,
            category="AI",
            title=f"Ad Report Analysed: {filename[:80]}",
            message=f"Extracted {len(result.get('campaigns', []))} campaign(s) and generated {len(recs_to_persist)} optimization proposal(s) awaiting review.",
        ))
        db.commit()
        db.refresh(r)
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(500, "Failed to save campaign optimization report.")

    return _out(r)


@router.get("/reports")
def history(workspace_id: int = Query(..., gt=0), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_VIEWER)
    rows = db.query(CampaignReport).filter_by(workspace_id=ws.id).order_by(CampaignReport.id.desc()).all()
    return [_out(r) for r in rows]


@router.get("/reports/compare")
def compare_reports(
    workspace_id: int = Query(..., gt=0),
    ids: str = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_VIEWER)
    id_list = [int(x) for x in ids.split(",") if x.strip().isdigit()]
    if len(id_list) < 2:
        raise HTTPException(400, "Provide at least two valid report IDs separated by commas.")
    rows = (
        db.query(CampaignReport)
        .filter(CampaignReport.workspace_id == ws.id, CampaignReport.id.in_(id_list))
        .order_by(CampaignReport.id.desc())
        .all()
    )
    if not rows:
        raise HTTPException(404, "No matching reports found in this workspace.")
    return [_out(r) for r in rows]


@router.get("/reports/{report_id}")
def get_report(
    report_id: int,
    workspace_id: int = Query(..., gt=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _out(_get(db, user, workspace_id, report_id, allowed_roles=ROLE_VIEWER))


@router.put("/reports/{report_id}/recommendations/{rec_id}")
def update_report_recommendation(
    report_id: int,
    rec_id: int,
    payload: CampaignReportRecUpdate,
    workspace_id: int = Query(..., gt=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws, role = resolve_workspace_access(db, user, workspace_id)
    required = ROLE_MANAGER if payload.approval_status in ("Approved", "Rejected") else ROLE_EDITOR
    if role not in required:
        raise HTTPException(403, f"Insufficient workspace permissions for role '{role}'.")

    rec = (
        db.query(CampaignReportRecommendation)
        .filter_by(id=rec_id, report_id=report_id, workspace_id=ws.id)
        .first()
    )
    if not rec:
        raise HTTPException(404, "Recommendation not found for this report.")

    for field in (
        "approval_status",
        "implementation_status",
        "recommended_action",
        "expected_impact",
        "priority",
        "notes",
        "actual_outcome",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(rec, field, val.strip() if isinstance(val, str) else val)

    db.add(Notification(
        workspace_id=ws.id,
        category="AI",
        title=f"Report Recommendation Updated ({rec.approval_status})",
        message=f"{rec.campaign_name}: '{rec.identified_issue}' updated. No external ad platforms were modified automatically.",
    ))
    db.commit()
    db.refresh(rec)
    return _serialize_rec(rec)


@router.get("/reports/{report_id}/download/pdf")
def download_report_pdf(
    report_id: int,
    workspace_id: int = Query(..., gt=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_VIEWER)
    r = db.query(CampaignReport).filter_by(id=report_id, workspace_id=ws.id).first()
    if not r:
        raise HTTPException(404, "Report not found.")
    data = _out(r)
    pdf_bytes = build_pdf_for_campaign_report(
        report_meta=data,
        workspace_name=ws.business_name,
        analysis=data,
        recommendations=data.get("detailed_recommendations", []),
    )
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", r.filename.rsplit(".", 1)[0])[:50] or f"report_{r.id}"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}_optimization.pdf"'},
    )


@router.get("/reports/{report_id}/download/csv")
def download_report_csv(
    report_id: int,
    workspace_id: int = Query(..., gt=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    r = _get(db, user, workspace_id, report_id, allowed_roles=ROLE_VIEWER)
    data = _out(r)
    csv_text = build_csv_for_campaign_report(report_meta=data, analysis=data)
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", r.filename.rsplit(".", 1)[0])[:50] or f"report_{r.id}"
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}_kpis.csv"'},
    )


@router.delete("/reports/{report_id}", status_code=204)
def delete(report_id: int, workspace_id: int = Query(..., gt=0), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(_get(db, user, workspace_id, report_id, allowed_roles=ROLE_ANALYST))
    db.commit()
