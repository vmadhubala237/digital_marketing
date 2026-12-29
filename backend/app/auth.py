import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import RevokedToken, TeamMember, User, UserSession, Workspace

bearer_scheme = HTTPBearer(auto_error=False)

PBKDF2_ITERATIONS = 310_000
LEGACY_PBKDF2_ITERATIONS = 120_000

ROLE_ADMIN = ("Admin",)
ROLE_MANAGER = ("Admin", "Manager")
ROLE_EDITOR = ("Admin", "Manager", "Marketer")
ROLE_ANALYST = ("Admin", "Manager", "Marketer", "Analyst")
ROLE_VIEWER = ("Admin", "Manager", "Marketer", "Analyst", "Viewer")


def hash_password(password: str, iterations: int = PBKDF2_ITERATIONS) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), iterations)
    return f"pbkdf2_sha256${iterations}${salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        parts = stored_hash.split("$")
        if parts[0] != "pbkdf2_sha256":
            return False
        if len(parts) == 3:
            _, salt, expected_hex = parts
            iterations = LEGACY_PBKDF2_ITERATIONS
        elif len(parts) == 4:
            _, iter_str, salt, expected_hex = parts
            iterations = int(iter_str)
            if iterations < 10_000:
                return False
        else:
            return False
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), iterations)
        return hmac.compare_digest(dk.hex(), expected_hex)
    except Exception:
        return False


def needs_rehash(stored_hash: str) -> bool:
    parts = (stored_hash or "").split("$")
    if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
        return True
    try:
        return int(parts[1]) < PBKDF2_ITERATIONS
    except ValueError:
        return True


def hash_refresh_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_refresh_token() -> tuple[str, str]:
    raw = secrets.token_urlsafe(48)
    return raw, hash_refresh_token(raw)


def create_access_token(
    user_id: int,
    email: str,
    expires_minutes: Optional[int] = None,
    session_id: Optional[int] = None,
    jti: Optional[str] = None,
) -> str:
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=expires_minutes or settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload: dict[str, object] = {
        "sub": str(user_id),
        "email": email,
        "type": "access",
        "jti": jti or uuid.uuid4().hex,
        "iat": int(now.timestamp()),
        "exp": expire,
    }
    if session_id is not None:
        payload["sid"] = session_id
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> dict:
    payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    if payload.get("type", "access") != "access":
        raise jwt.InvalidTokenError("Invalid token type.")
    return payload


def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in.",
        )
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = int(payload.get("sub"))
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session token. Please sign in again.",
        )

    jti = payload.get("jti")
    if jti and db.query(RevokedToken.id).filter(RevokedToken.jti == str(jti)).first():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has been revoked. Please sign in again.",
        )

    sid = payload.get("sid")
    if sid is not None:
        session = (
            db.query(UserSession)
            .filter(UserSession.id == int(sid), UserSession.user_id == user_id)
            .first()
        )
        if not session or session.revoked_at is not None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Session has expired or been revoked. Please sign in again.",
            )

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is disabled.",
        )

    request.state.auth_payload = payload
    return user


def resolve_workspace_access(
    db: Session,
    user: User,
    workspace_id: Optional[int] = None,
) -> tuple[Workspace, str]:
    """Return (Workspace, effective_role) for workspace owner or Active TeamMember."""
    if workspace_id is not None:
        ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
        if not ws:
            raise HTTPException(status_code=404, detail="Workspace not found.")
        if ws.owner_id == user.id:
            return ws, "Admin"
        member = (
            db.query(TeamMember)
            .filter(
                TeamMember.workspace_id == ws.id,
                func.lower(TeamMember.email) == user.email.lower(),
                TeamMember.status == "Active",
            )
            .first()
        )
        if not member:
            raise HTTPException(status_code=404, detail="Workspace not found.")
        return ws, member.role

    owned = db.query(Workspace).filter(Workspace.owner_id == user.id).order_by(Workspace.id.asc()).first()
    if owned:
        return owned, "Admin"
    member = (
        db.query(TeamMember)
        .filter(
            func.lower(TeamMember.email) == user.email.lower(),
            TeamMember.status == "Active",
        )
        .order_by(TeamMember.id.asc())
        .first()
    )
    if member:
        ws = db.query(Workspace).filter(Workspace.id == member.workspace_id).first()
        if ws:
            return ws, member.role
    raise HTTPException(status_code=404, detail="No workspace found for this account.")


def resolve_workspace(
    db: Session,
    user: User,
    workspace_id: Optional[int] = None,
    allowed_roles: tuple[str, ...] = ROLE_VIEWER,
) -> Workspace:
    ws, role = resolve_workspace_access(db, user, workspace_id)
    if role not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Insufficient workspace permissions for role '{role}'.",
        )
    return ws


def list_accessible_workspaces(db: Session, user: User) -> list[tuple[Workspace, str]]:
    owned = db.query(Workspace).filter(Workspace.owner_id == user.id).order_by(Workspace.id.asc()).all()
    seen_ids = {w.id for w in owned}
    result: list[tuple[Workspace, str]] = [(w, "Admin") for w in owned]

    memberships = (
        db.query(TeamMember)
        .filter(
            func.lower(TeamMember.email) == user.email.lower(),
            TeamMember.status == "Active",
        )
        .order_by(TeamMember.workspace_id.asc())
        .all()
    )
    for m in memberships:
        if m.workspace_id in seen_ids:
            continue
        ws = db.query(Workspace).filter(Workspace.id == m.workspace_id).first()
        if ws:
            seen_ids.add(ws.id)
            result.append((ws, m.role))
    return result
