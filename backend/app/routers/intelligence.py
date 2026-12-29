from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth import ROLE_EDITOR, ROLE_VIEWER, get_current_user, resolve_workspace
from app.database import get_db
from app.models import AudienceSegment, Competitor, User
from app.schemas import AudienceSegmentCreate, CompetitorCreate, CompetitorUpdate

router = APIRouter(prefix="/api/intelligence", tags=["Audience & Competitor Intelligence"])


# ---------- Audience Intelligence ----------
@router.get("/audience")
def list_audience_segments(
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_VIEWER)
    rows = db.query(AudienceSegment).filter(AudienceSegment.workspace_id == ws.id).order_by(AudienceSegment.id.asc()).all()
    segments = [
        {
            "id": s.id,
            "name": s.name,
            "description": s.description,
            "size_estimate": s.size_estimate,
            "age_range": s.age_range,
            "gender_split": s.gender_split or {},
            "top_locations": s.top_locations or [],
            "interests": s.interests or [],
            "behaviors": s.behaviors or [],
            "preferred_platforms": s.preferred_platforms or [],
            "engagement_rate": s.engagement_rate,
            "conversion_propensity": s.conversion_propensity,
            "best_active_hours": s.best_active_hours or [],
            "persona_summary": s.persona_summary or {},
            "targeting_recommendations": s.targeting_recommendations or [],
            "is_demo": s.is_demo,
        }
        for s in rows
    ]
    # Share of estimated reach per recorded segment age range
    total = sum(s["size_estimate"] for s in segments)
    by_age: dict[str, int] = {}
    for s in segments:
        by_age[s["age_range"]] = by_age.get(s["age_range"], 0) + s["size_estimate"]
    age_dist = [{"group": g, "share": round(n * 100 / total, 1)} for g, n in sorted(by_age.items())] if total else []

    geo_agg: dict[str, float] = {}
    interest_counts: dict[str, int] = {}
    for s in segments:
        for loc in s["top_locations"]:
            geo_agg[loc.get("region", "Other")] = geo_agg.get(loc.get("region", "Other"), 0) + float(loc.get("share", 0))
        for intr in s["interests"]:
            interest_counts[intr] = interest_counts.get(intr, 0) + 1
    geo_dist = [
        {"region": k, "share": round(v / max(len(segments), 1), 1)}
        for k, v in sorted(geo_agg.items(), key=lambda x: x[1], reverse=True)
    ][:6]

    return {
        "segments": segments,
        "total_estimated_reach": sum(s["size_estimate"] for s in segments),
        "age_distribution": age_dist,
        "geo_distribution": geo_dist,
        "top_interests": [{"interest": k, "segments": v} for k, v in sorted(interest_counts.items(), key=lambda x: x[1], reverse=True)[:10]],
        "is_simulated": any(s["is_demo"] for s in segments),
    }


@router.post("/audience")
def create_audience_segment(
    payload: AudienceSegmentCreate,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_EDITOR)
    row = AudienceSegment(
        workspace_id=ws.id,
        name=payload.name.strip(),
        description=payload.description.strip(),
        size_estimate=payload.size_estimate,
        age_range=payload.age_range,
        gender_split=payload.gender_split,
        top_locations=payload.top_locations or [{"region": "Primary Market", "share": 100}],
        interests=payload.interests,
        behaviors=payload.behaviors,
        preferred_platforms=payload.preferred_platforms or ["Search Ads", "Instagram"],
        engagement_rate=payload.engagement_rate,
        conversion_propensity=payload.conversion_propensity,
        best_active_hours=[
            {"hour": "09:00", "score": 78}, {"hour": "12:00", "score": 72},
            {"hour": "15:00", "score": 81}, {"hour": "19:00", "score": 86},
        ],
        persona_summary={
            "name": f"{payload.name} Persona",
            "goal": f"Achieve faster results matching {ws.business_name}'s value proposition.",
            "objection": "Needs proof and clear ROI before purchasing.",
        },
        targeting_recommendations=[
            f"Run interest + intent tests across {', '.join(payload.preferred_platforms or ['Search Ads'])}.",
            "Exclude existing converters to optimize acquisition cost.",
        ],
        is_demo=False,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "name": row.name}


@router.delete("/audience/{segment_id}")
def delete_audience_segment(
    segment_id: int,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_EDITOR)
    row = db.query(AudienceSegment).filter(AudienceSegment.id == segment_id, AudienceSegment.workspace_id == ws.id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Audience segment not found.")
    db.delete(row)
    db.commit()
    return {"deleted": True}


# ---------- Competitor Research ----------
def _serialize_comp(c: Competitor) -> dict:
    return {
        "id": c.id,
        "name": c.name,
        "industry": c.industry,
        "website": c.website,
        "social_presence": c.social_presence or {},
        "posting_frequency": c.posting_frequency,
        "engagement_rate": c.engagement_rate,
        "estimated_share_of_voice": c.estimated_share_of_voice,
        "content_strategy": c.content_strategy,
        "strengths": c.strengths or [],
        "weaknesses": c.weaknesses or [],
        "opportunities": c.opportunities or [],
        "threats": c.threats or [],
        "ai_insights": c.ai_insights,
        "is_demo": c.is_demo,
    }


def _generate_competitor_insight(name: str, strengths: list[str], weaknesses: list[str], eng: float) -> str:
    s_txt = strengths[0] if strengths else "established presence"
    w_txt = weaknesses[0] if weaknesses else "messaging gaps"
    return (
        f"Based on recorded inputs for {name} (engagement rate {eng}%): counter their primary strength ({s_txt}) "
        f"by focusing campaigns directly on addressing '{w_txt}' with clearer value proof and sharper creative."
    )


@router.get("/competitors")
def list_competitors(
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_VIEWER)
    rows = db.query(Competitor).filter(Competitor.workspace_id == ws.id).order_by(Competitor.id.desc()).all()
    return [_serialize_comp(r) for r in rows]


@router.post("/competitors")
def create_competitor(
    payload: CompetitorCreate,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_EDITOR)
    insight = _generate_competitor_insight(payload.name, payload.strengths, payload.weaknesses, payload.engagement_rate)
    row = Competitor(
        workspace_id=ws.id,
        name=payload.name.strip(),
        industry=payload.industry.strip() or ws.industry,
        website=payload.website.strip(),
        social_presence=payload.social_presence,
        posting_frequency=payload.posting_frequency,
        engagement_rate=payload.engagement_rate,
        estimated_share_of_voice=payload.estimated_share_of_voice,
        content_strategy=payload.content_strategy.strip(),
        strengths=payload.strengths,
        weaknesses=payload.weaknesses,
        opportunities=payload.opportunities,
        threats=payload.threats,
        ai_insights=insight,
        is_demo=False,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _serialize_comp(row)


@router.put("/competitors/{comp_id}")
def update_competitor(
    comp_id: int,
    payload: CompetitorUpdate,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_EDITOR)
    row = db.query(Competitor).filter(Competitor.id == comp_id, Competitor.workspace_id == ws.id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Competitor not found.")
    for field in (
        "name", "industry", "website", "social_presence", "posting_frequency",
        "engagement_rate", "estimated_share_of_voice", "content_strategy",
        "strengths", "weaknesses", "opportunities", "threats",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(row, field, val)
    row.ai_insights = _generate_competitor_insight(row.name, row.strengths or [], row.weaknesses or [], row.engagement_rate)
    db.commit()
    db.refresh(row)
    return _serialize_comp(row)


@router.delete("/competitors/{comp_id}")
def delete_competitor(
    comp_id: int,
    workspace_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = resolve_workspace(db, user, workspace_id, allowed_roles=ROLE_EDITOR)
    row = db.query(Competitor).filter(Competitor.id == comp_id, Competitor.workspace_id == ws.id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Competitor not found.")
    db.delete(row)
    db.commit()
    return {"deleted": True}
