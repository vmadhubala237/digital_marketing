import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.auth import (
    bearer_scheme,
    create_access_token,
    create_refresh_token,
    decode_access_token,
    get_current_user,
    hash_password,
    hash_refresh_token,
    list_accessible_workspaces,
    needs_rehash,
    verify_password,
)
from app.config import settings
from app.database import get_db
from app.models import RevokedToken, TeamMember, User, UserSession, Workspace, WorkspaceSetting
from app.schemas import (
    LoginRequest,
    LogoutRequest,
    PasswordUpdateRequest,
    ProfileUpdateRequest,
    RefreshTokenRequest,
    RegisterRequest,
)
from app.security import get_client_ip, rate_limiter
from app.seed import seed_workspace_demo_data

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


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


def serialize_workspaces(db: Session, user: User) -> list[dict]:
    items = list_accessible_workspaces(db, user)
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
            "workspace_role": role,
        }
        for w, role in items
    ]


def _issue_session_tokens(
    db: Session,
    user: User,
    request: Optional[Request] = None,
) -> tuple[str, str, UserSession]:
    raw_refresh, refresh_hash = create_refresh_token()
    jti = uuid.uuid4().hex
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    user_agent = (request.headers.get("user-agent", "")[:255]) if request else ""
    ip_addr = get_client_ip(request)[:64]

    session = UserSession(
        user_id=user.id,
        jti=jti,
        refresh_token_hash=refresh_hash,
        user_agent=user_agent,
        ip_address=ip_addr,
        expires_at=expires_at,
        last_used_at=now,
    )
    db.add(session)
    db.flush()
    access_token = create_access_token(
        user_id=user.id,
        email=user.email,
        session_id=session.id,
        jti=jti,
    )
    return access_token, raw_refresh, session


@router.get("/config")
def auth_config():
    return {"demo_mode": settings.DEMO_MODE}


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register_business_account(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request)
    rate_limiter.check(
        f"register:ip:{ip}",
        settings.REGISTER_RATE_LIMIT_MAX,
        settings.REGISTER_RATE_LIMIT_WINDOW_SECONDS,
        "Too many registration attempts. Please try again later.",
    )
    rate_limiter.record(f"register:ip:{ip}", settings.REGISTER_RATE_LIMIT_WINDOW_SECONDS)

    email = payload.email.strip().lower()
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

    access_token, refresh_token, _ = _issue_session_tokens(db, user, request)
    db.commit()

    if payload.load_demo_data and settings.DEMO_MODE:
        seed_workspace_demo_data(db, ws)

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        "user": serialize_user(user),
        "workspaces": serialize_workspaces(db, user),
    }


@router.post("/login")
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    ip = get_client_ip(request)
    rate_limiter.check(
        f"login:email:{email}",
        settings.LOGIN_RATE_LIMIT_MAX,
        settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS,
        "Too many failed attempts. Try again in 5 minutes.",
    )
    rate_limiter.check(
        f"login:ip:{ip}",
        settings.LOGIN_RATE_LIMIT_MAX * 2,
        settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS,
        "Too many login attempts from this address. Try again later.",
    )

    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        rate_limiter.record(f"login:email:{email}", settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS)
        rate_limiter.record(f"login:ip:{ip}", settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS)
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=401, detail="User account is disabled.")

    rate_limiter.clear(f"login:email:{email}")
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)
    user.last_login_at = datetime.now(timezone.utc)

    access_token, refresh_token, _ = _issue_session_tokens(db, user, request)
    db.commit()

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        "user": serialize_user(user),
        "workspaces": serialize_workspaces(db, user),
    }


@router.post("/refresh")
def refresh_session(payload: RefreshTokenRequest, request: Request, db: Session = Depends(get_db)):
    token_hash = hash_refresh_token(payload.refresh_token.strip())
    session = db.query(UserSession).filter(UserSession.refresh_token_hash == token_hash).first()
    if not session:
        raise HTTPException(status_code=401, detail="Invalid refresh token.")

    now = datetime.now(timezone.utc)
    if session.revoked_at is not None:
        # Refresh token reuse detected -> revoke all active sessions for safety
        db.query(UserSession).filter(
            UserSession.user_id == session.user_id,
            UserSession.revoked_at.is_(None),
        ).update({"revoked_at": now})
        db.commit()
        raise HTTPException(status_code=401, detail="Refresh token has already been revoked. Please sign in again.")

    if _as_utc(session.expires_at) <= now:
        session.revoked_at = now
        db.commit()
        raise HTTPException(status_code=401, detail="Refresh token has expired. Please sign in again.")

    user = db.query(User).filter(User.id == session.user_id).first()
    if not user or not user.is_active:
        session.revoked_at = now
        db.commit()
        raise HTTPException(status_code=401, detail="User account is unavailable.")

    # Rotate refresh token & bind a new jti while revoking old jti
    if session.jti and not db.query(RevokedToken.id).filter(RevokedToken.jti == session.jti).first():
        db.add(RevokedToken(
            jti=session.jti,
            expires_at=now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
        ))

    session.revoked_at = now
    access_token, new_refresh, _ = _issue_session_tokens(db, user, request)
    db.commit()

    return {
        "access_token": access_token,
        "refresh_token": new_refresh,
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        "user": serialize_user(user),
        "workspaces": serialize_workspaces(db, user),
    }


@router.get("/me")
def get_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {
        "user": serialize_user(user),
        "workspaces": serialize_workspaces(db, user),
    }


@router.get("/sessions")
def list_sessions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    rows = (
        db.query(UserSession)
        .filter(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .order_by(UserSession.id.desc())
        .all()
    )
    return [
        {
            "id": s.id,
            "ip_address": s.ip_address,
            "user_agent": s.user_agent,
            "created_at": s.created_at.isoformat() if s.created_at else None,
            "expires_at": s.expires_at.isoformat() if s.expires_at else None,
            "active": _as_utc(s.expires_at) > now,
        }
        for s in rows
        if _as_utc(s.expires_at) > now
    ]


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
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    now = datetime.now(timezone.utc)
    user.password_hash = hash_password(payload.new_password)

    # Revoke all prior sessions and issue a fresh session for the active caller
    db.query(UserSession).filter(
        UserSession.user_id == user.id,
        UserSession.revoked_at.is_(None),
    ).update({"revoked_at": now})

    auth_payload = getattr(request.state, "auth_payload", {}) or {}
    if auth_payload.get("jti"):
        jti = str(auth_payload["jti"])
        if not db.query(RevokedToken.id).filter(RevokedToken.jti == jti).first():
            db.add(RevokedToken(
                jti=jti,
                expires_at=now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
            ))

    access_token, refresh_token, _ = _issue_session_tokens(db, user, request)
    db.commit()
    return {
        "message": "Password updated successfully.",
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
    }


@router.post("/logout")
def logout(
    payload: Optional[LogoutRequest] = None,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    if credentials and credentials.credentials:
        try:
            claims = decode_access_token(credentials.credentials)
            jti = claims.get("jti")
            sid = claims.get("sid")
            if jti and not db.query(RevokedToken.id).filter(RevokedToken.jti == str(jti)).first():
                db.add(RevokedToken(
                    jti=str(jti),
                    expires_at=now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
                ))
            if sid is not None:
                db.query(UserSession).filter(
                    UserSession.id == int(sid),
                    UserSession.revoked_at.is_(None),
                ).update({"revoked_at": now})
        except Exception:
            pass

    if payload and payload.refresh_token:
        r_hash = hash_refresh_token(payload.refresh_token.strip())
        db.query(UserSession).filter(
            UserSession.refresh_token_hash == r_hash,
            UserSession.revoked_at.is_(None),
        ).update({"revoked_at": now})

    db.commit()
    return {"message": "Signed out cleanly."}


@router.post("/logout-all")
def logout_all(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    db.query(UserSession).filter(
        UserSession.user_id == user.id,
        UserSession.revoked_at.is_(None),
    ).update({"revoked_at": now})
    auth_payload = getattr(request.state, "auth_payload", {}) or {}
    if auth_payload.get("jti"):
        jti = str(auth_payload["jti"])
        if not db.query(RevokedToken.id).filter(RevokedToken.jti == jti).first():
            db.add(RevokedToken(
                jti=jti,
                expires_at=now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
            ))
    db.commit()
    return {"message": "All active sessions revoked."}
