import time
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth import create_access_token, get_current_user, hash_password, verify_password
from app.database import get_db
from app.models import TeamMember, User, Workspace, WorkspaceSetting
from app.schemas import LoginRequest, PasswordUpdateRequest, ProfileUpdateRequest, RegisterRequest
from app.seed import seed_workspace_demo_data

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def serialize_user(user: User) -> dict:
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "company_name": user.company_name,
        "job_title": user.job_title,
        "avatar_url": user.avatar_url,
        "role": user.role,
        "created_at": user.created_at.isoformat() if user.created_at else None,
        "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
    }


def serialize_workspaces(db: Session, user_id: int) -> list[dict]:
    rows = db.query(Workspace).filter(Workspace.owner_id == user_id).order_by(Workspace.id.asc()).all()
    return [
        {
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
        }
        for w in rows
    ]


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register_business_account(payload: RegisterRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if "@" not in email or "." not in email:
        raise HTTPException(status_code=400, detail="Please enter a valid business email address.")
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    user = User(
        full_name=payload.full_name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
        company_name=payload.company_name.strip(),
        job_title=payload.job_title.strip() or "Marketing Director",
        role="Admin",
        last_login_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.flush()

    ws = Workspace(
        owner_id=user.id,
        name=f"{payload.company_name.strip()} — Main Workspace",
        business_name=payload.company_name.strip(),
        industry=payload.industry.strip() or "SaaS & Technology",
        description=f"Primary digital marketing workspace for {payload.company_name.strip()}.",
    )
    db.add(ws)
    db.flush()
    db.add(WorkspaceSetting(workspace_id=ws.id, ai_provider="none"))
    db.add(TeamMember(
        workspace_id=ws.id,
        name=user.full_name,
        email=user.email,
        role="Admin",
        permissions=["all"],
        status="Active",
    ))
    db.commit()

    if payload.load_demo_data:
        seed_workspace_demo_data(db, ws)

    token = create_access_token(user.id, user.email)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": serialize_user(user),
        "workspaces": serialize_workspaces(db, user.id),
    }


_failed: dict[str, list[float]] = {}  # per-process brute-force brake


@router.post("/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    recent = [t for t in _failed.get(email, []) if time.time() - t < 300]
    if len(recent) >= 10:
        raise HTTPException(status_code=429, detail="Too many failed attempts. Try again in 5 minutes.")
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        _failed[email] = recent + [time.time()]
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    _failed.pop(email, None)
    user.last_login_at = datetime.now(timezone.utc)
    db.commit()

    token = create_access_token(user.id, user.email)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": serialize_user(user),
        "workspaces": serialize_workspaces(db, user.id),
    }


@router.get("/me")
def get_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {
        "user": serialize_user(user),
        "workspaces": serialize_workspaces(db, user.id),
    }


@router.put("/profile")
def update_profile(
    payload: ProfileUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user.full_name = payload.full_name.strip()
    if payload.company_name is not None:
        user.company_name = payload.company_name.strip()
    if payload.job_title is not None:
        user.job_title = payload.job_title.strip()
    if payload.avatar_url is not None:
        user.avatar_url = payload.avatar_url.strip()
    db.commit()
    db.refresh(user)
    return {"user": serialize_user(user)}


@router.put("/password")
def update_password(
    payload: PasswordUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    user.password_hash = hash_password(payload.new_password)
    db.commit()
    return {"message": "Password updated successfully."}


@router.post("/logout")
def logout():
    return {"message": "Signed out cleanly."}
