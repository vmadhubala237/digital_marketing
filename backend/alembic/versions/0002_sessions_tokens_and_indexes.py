"""sessions_tokens_and_indexes

Revision ID: 0002_sessions_indexes
Revises: 0001_baseline
Create Date: 2026-12-30 01:05:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision: str = "0002_sessions_indexes"
down_revision: Union[str, Sequence[str], None] = "0001_baseline"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _existing_tables() -> set[str]:
    return set(inspect(op.get_bind()).get_table_names())


def _existing_indexes(table_name: str) -> set[str]:
    return {ix["name"] for ix in inspect(op.get_bind()).get_indexes(table_name)}


def _safe_create_index(index_name: str, table_name: str, columns: list[str], unique: bool = False) -> None:
    if index_name not in _existing_indexes(table_name):
        op.create_index(index_name, table_name, columns, unique=unique)


def upgrade() -> None:
    tables = _existing_tables()

    if "user_sessions" not in tables:
        op.create_table(
            "user_sessions",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("jti", sa.String(length=64), nullable=False),
            sa.Column("refresh_token_hash", sa.String(length=128), nullable=False),
            sa.Column("user_agent", sa.String(length=255), nullable=True),
            sa.Column("ip_address", sa.String(length=64), nullable=True),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
    _safe_create_index("ix_user_sessions_id", "user_sessions", ["id"])
    _safe_create_index("ix_user_sessions_jti", "user_sessions", ["jti"], unique=True)
    _safe_create_index("ix_user_sessions_refresh_token_hash", "user_sessions", ["refresh_token_hash"], unique=True)
    _safe_create_index("ix_user_sessions_user_id", "user_sessions", ["user_id"])

    if "revoked_tokens" not in tables:
        op.create_table(
            "revoked_tokens",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("jti", sa.String(length=64), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
    _safe_create_index("ix_revoked_tokens_id", "revoked_tokens", ["id"])
    _safe_create_index("ix_revoked_tokens_jti", "revoked_tokens", ["jti"], unique=True)

    _safe_create_index("ix_team_members_ws_email", "team_members", ["workspace_id", "email"])
    _safe_create_index("ix_campaigns_ws_status_platform", "campaigns", ["workspace_id", "status", "platform"])
    _safe_create_index("ix_campaign_metrics_ws_camp_date", "campaign_metrics", ["workspace_id", "campaign_id", "date"])
    _safe_create_index("ix_calendar_events_ws_scheduled", "calendar_events", ["workspace_id", "scheduled_at"])
    _safe_create_index("ix_ai_recommendations_ws_status", "ai_recommendations", ["workspace_id", "status"])
    _safe_create_index("ix_agent_runs_ws_status", "agent_runs", ["workspace_id", "status"])
    _safe_create_index("ix_campaign_reports_ws_created", "campaign_reports", ["workspace_id", "created_at"])


def downgrade() -> None:
    for idx, tbl in (
        ("ix_campaign_reports_ws_created", "campaign_reports"),
        ("ix_agent_runs_ws_status", "agent_runs"),
        ("ix_ai_recommendations_ws_status", "ai_recommendations"),
        ("ix_calendar_events_ws_scheduled", "calendar_events"),
        ("ix_campaign_metrics_ws_camp_date", "campaign_metrics"),
        ("ix_campaigns_ws_status_platform", "campaigns"),
        ("ix_team_members_ws_email", "team_members"),
    ):
        if idx in _existing_indexes(tbl):
            op.drop_index(idx, table_name=tbl)

    tables = _existing_tables()
    if "revoked_tokens" in tables:
        op.drop_table("revoked_tokens")
    if "user_sessions" in tables:
        op.drop_table("user_sessions")
