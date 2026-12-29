"""feature_enhancements

Revision ID: 0004_feature_enhancements
Revises: 0003_rec_confidence_outcome
Create Date: 2026-12-30 02:10:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision: str = "0004_feature_enhancements"
down_revision: Union[str, Sequence[str], None] = "0003_rec_confidence_outcome"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _tables() -> set[str]:
    return set(inspect(op.get_bind()).get_table_names())


def _cols(table_name: str) -> set[str]:
    return {c["name"] for c in inspect(op.get_bind()).get_columns(table_name)}


def _indexes(table_name: str) -> set[str]:
    return {ix["name"] for ix in inspect(op.get_bind()).get_indexes(table_name)}


def upgrade() -> None:
    gc_cols = _cols("generated_content")
    with op.batch_alter_table("generated_content") as batch_op:
        if "extra_fields" not in gc_cols:
            batch_op.add_column(sa.Column("extra_fields", sa.JSON(), nullable=True))
        if "structured_variations" not in gc_cols:
            batch_op.add_column(sa.Column("structured_variations", sa.JSON(), nullable=True))

    am_cols = _cols("assistant_messages")
    with op.batch_alter_table("assistant_messages") as batch_op:
        if "session_id" not in am_cols:
            batch_op.add_column(sa.Column("session_id", sa.String(length=64), nullable=False, server_default="default"))
    if "ix_assistant_messages_ws_session" not in _indexes("assistant_messages"):
        op.create_index("ix_assistant_messages_ws_session", "assistant_messages", ["workspace_id", "session_id"])

    cr_cols = _cols("campaign_reports")
    with op.batch_alter_table("campaign_reports") as batch_op:
        if "file_format" not in cr_cols:
            batch_op.add_column(sa.Column("file_format", sa.String(length=20), nullable=True, server_default="CSV"))
        if "file_size" not in cr_cols:
            batch_op.add_column(sa.Column("file_size", sa.Integer(), nullable=True, server_default="0"))
        if "column_mapping_json" not in cr_cols:
            batch_op.add_column(sa.Column("column_mapping_json", sa.JSON(), nullable=True))
        if "ai_summary" not in cr_cols:
            batch_op.add_column(sa.Column("ai_summary", sa.Text(), nullable=True, server_default=""))
        if "agent_run_id" not in cr_cols:
            batch_op.add_column(sa.Column("agent_run_id", sa.Integer(), nullable=True))
            batch_op.create_foreign_key(
                "fk_campaign_reports_agent_run_id",
                "agent_runs",
                ["agent_run_id"],
                ["id"],
                ondelete="SET NULL",
            )

    if "campaign_report_recommendations" not in _tables():
        op.create_table(
            "campaign_report_recommendations",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("report_id", sa.Integer(), nullable=False),
            sa.Column("workspace_id", sa.Integer(), nullable=False),
            sa.Column("campaign_name", sa.String(length=200), nullable=False),
            sa.Column("identified_issue", sa.String(length=160), nullable=False),
            sa.Column("supporting_kpi_values", sa.JSON(), nullable=True),
            sa.Column("explanation", sa.Text(), nullable=True),
            sa.Column("recommended_action", sa.Text(), nullable=False),
            sa.Column("expected_impact", sa.String(length=300), nullable=True),
            sa.Column("confidence_level", sa.String(length=60), nullable=True),
            sa.Column("priority", sa.String(length=20), nullable=True),
            sa.Column("supporting_evidence", sa.Text(), nullable=True),
            sa.Column("agent_source", sa.String(length=80), nullable=True),
            sa.Column("approval_status", sa.String(length=30), nullable=True),
            sa.Column("implementation_status", sa.String(length=30), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("actual_outcome", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
            sa.ForeignKeyConstraint(["report_id"], ["campaign_reports.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
    for idx_name, cols in (
        ("ix_campaign_report_recommendations_id", ["id"]),
        ("ix_campaign_report_recommendations_report_id", ["report_id"]),
        ("ix_campaign_report_recommendations_workspace_id", ["workspace_id"]),
        ("ix_cr_recs_report_ws", ["report_id", "workspace_id"]),
    ):
        if idx_name not in _indexes("campaign_report_recommendations"):
            op.create_index(idx_name, "campaign_report_recommendations", cols)


def downgrade() -> None:
    if "campaign_report_recommendations" in _tables():
        op.drop_table("campaign_report_recommendations")

    cr_cols = _cols("campaign_reports")
    with op.batch_alter_table("campaign_reports") as batch_op:
        for col in ("agent_run_id", "ai_summary", "column_mapping_json", "file_size", "file_format"):
            if col in cr_cols:
                batch_op.drop_column(col)

    if "ix_assistant_messages_ws_session" in _indexes("assistant_messages"):
        op.drop_index("ix_assistant_messages_ws_session", table_name="assistant_messages")
    if "session_id" in _cols("assistant_messages"):
        with op.batch_alter_table("assistant_messages") as batch_op:
            batch_op.drop_column("session_id")

    gc_cols = _cols("generated_content")
    with op.batch_alter_table("generated_content") as batch_op:
        for col in ("structured_variations", "extra_fields"):
            if col in gc_cols:
                batch_op.drop_column(col)
