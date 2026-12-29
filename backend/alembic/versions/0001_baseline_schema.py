"""baseline_schema

Revision ID: 0001_baseline
Revises:
Create Date: 2026-12-30 01:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0001_baseline"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=180), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("company_name", sa.String(length=160), nullable=True),
        sa.Column("job_title", sa.String(length=120), nullable=True),
        sa.Column("avatar_url", sa.String(length=500), nullable=True),
        sa.Column("role", sa.String(length=40), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("users") as batch_op:
        batch_op.create_index("ix_users_email", ["email"], unique=True)
        batch_op.create_index("ix_users_id", ["id"], unique=False)

    op.create_table(
        "workspaces",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("owner_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("business_name", sa.String(length=160), nullable=False),
        sa.Column("industry", sa.String(length=120), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("website", sa.String(length=300), nullable=True),
        sa.Column("currency", sa.String(length=10), nullable=True),
        sa.Column("timezone", sa.String(length=80), nullable=True),
        sa.Column("plan", sa.String(length=40), nullable=True),
        sa.Column("has_demo_data", sa.Boolean(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("workspaces") as batch_op:
        batch_op.create_index("ix_workspaces_id", ["id"], unique=False)
        batch_op.create_index("ix_workspaces_owner_id", ["owner_id"], unique=False)

    op.create_table(
        "agent_runs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("user_request", sa.Text(), nullable=False),
        sa.Column("objective", sa.String(length=120), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=True),
        sa.Column("selected_agents", sa.JSON(), nullable=True),
        sa.Column("final_output", sa.JSON(), nullable=True),
        sa.Column("generation_mode", sa.String(length=60), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("agent_runs") as batch_op:
        batch_op.create_index("ix_agent_runs_id", ["id"], unique=False)
        batch_op.create_index("ix_agent_runs_workspace_id", ["workspace_id"], unique=False)

    op.create_table(
        "assistant_messages",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("assistant_messages") as batch_op:
        batch_op.create_index("ix_assistant_messages_id", ["id"], unique=False)
        batch_op.create_index("ix_assistant_messages_workspace_id", ["workspace_id"], unique=False)

    op.create_table(
        "audience_segments",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("size_estimate", sa.Integer(), nullable=True),
        sa.Column("age_range", sa.String(length=40), nullable=True),
        sa.Column("gender_split", sa.JSON(), nullable=True),
        sa.Column("top_locations", sa.JSON(), nullable=True),
        sa.Column("interests", sa.JSON(), nullable=True),
        sa.Column("behaviors", sa.JSON(), nullable=True),
        sa.Column("preferred_platforms", sa.JSON(), nullable=True),
        sa.Column("engagement_rate", sa.Float(), nullable=True),
        sa.Column("conversion_propensity", sa.Float(), nullable=True),
        sa.Column("best_active_hours", sa.JSON(), nullable=True),
        sa.Column("persona_summary", sa.JSON(), nullable=True),
        sa.Column("targeting_recommendations", sa.JSON(), nullable=True),
        sa.Column("is_demo", sa.Boolean(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("audience_segments") as batch_op:
        batch_op.create_index("ix_audience_segments_id", ["id"], unique=False)
        batch_op.create_index("ix_audience_segments_workspace_id", ["workspace_id"], unique=False)

    op.create_table(
        "campaign_reports",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("filename", sa.String(length=200), nullable=False),
        sa.Column("platform", sa.String(length=40), nullable=False),
        sa.Column("period", sa.String(length=80), nullable=True),
        sa.Column("result_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("campaign_reports") as batch_op:
        batch_op.create_index("ix_campaign_reports_workspace_id", ["workspace_id"], unique=False)

    op.create_table(
        "campaigns",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("objective", sa.String(length=80), nullable=True),
        sa.Column("campaign_type", sa.String(length=80), nullable=True),
        sa.Column("platform", sa.String(length=60), nullable=False),
        sa.Column("target_audience", sa.String(length=300), nullable=True),
        sa.Column("target_location", sa.String(length=200), nullable=True),
        sa.Column("budget", sa.Float(), nullable=True),
        sa.Column("daily_budget", sa.Float(), nullable=True),
        sa.Column("start_date", sa.String(length=20), nullable=False),
        sa.Column("end_date", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=True),
        sa.Column("ad_headline", sa.String(length=200), nullable=True),
        sa.Column("ad_content", sa.Text(), nullable=True),
        sa.Column("call_to_action", sa.String(length=80), nullable=True),
        sa.Column("is_demo", sa.Boolean(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("campaigns") as batch_op:
        batch_op.create_index("ix_campaigns_id", ["id"], unique=False)
        batch_op.create_index("ix_campaigns_workspace_id", ["workspace_id"], unique=False)

    op.create_table(
        "competitors",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("industry", sa.String(length=120), nullable=True),
        sa.Column("website", sa.String(length=300), nullable=True),
        sa.Column("social_presence", sa.JSON(), nullable=True),
        sa.Column("posting_frequency", sa.String(length=80), nullable=True),
        sa.Column("engagement_rate", sa.Float(), nullable=True),
        sa.Column("estimated_share_of_voice", sa.Float(), nullable=True),
        sa.Column("content_strategy", sa.Text(), nullable=True),
        sa.Column("strengths", sa.JSON(), nullable=True),
        sa.Column("weaknesses", sa.JSON(), nullable=True),
        sa.Column("opportunities", sa.JSON(), nullable=True),
        sa.Column("threats", sa.JSON(), nullable=True),
        sa.Column("ai_insights", sa.Text(), nullable=True),
        sa.Column("is_demo", sa.Boolean(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("competitors") as batch_op:
        batch_op.create_index("ix_competitors_id", ["id"], unique=False)
        batch_op.create_index("ix_competitors_workspace_id", ["workspace_id"], unique=False)

    op.create_table(
        "generated_content",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=220), nullable=False),
        sa.Column("content_type", sa.String(length=80), nullable=False),
        sa.Column("platform", sa.String(length=60), nullable=False),
        sa.Column("product_service", sa.String(length=200), nullable=True),
        sa.Column("target_audience", sa.String(length=240), nullable=True),
        sa.Column("brand_tone", sa.String(length=60), nullable=True),
        sa.Column("language", sa.String(length=40), nullable=True),
        sa.Column("objective", sa.String(length=80), nullable=True),
        sa.Column("keywords", sa.String(length=300), nullable=True),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("variations", sa.JSON(), nullable=True),
        sa.Column("hashtags", sa.JSON(), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=True),
        sa.Column("generation_mode", sa.String(length=60), nullable=True),
        sa.Column("is_demo", sa.Boolean(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("generated_content") as batch_op:
        batch_op.create_index("ix_generated_content_id", ["id"], unique=False)
        batch_op.create_index("ix_generated_content_workspace_id", ["workspace_id"], unique=False)

    op.create_table(
        "marketing_strategies",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=220), nullable=False),
        sa.Column("inputs", sa.JSON(), nullable=False),
        sa.Column("output", sa.JSON(), nullable=False),
        sa.Column("generation_mode", sa.String(length=60), nullable=True),
        sa.Column("is_demo", sa.Boolean(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("marketing_strategies") as batch_op:
        batch_op.create_index("ix_marketing_strategies_id", ["id"], unique=False)
        batch_op.create_index("ix_marketing_strategies_workspace_id", ["workspace_id"], unique=False)

    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=True),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("is_read", sa.Boolean(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("notifications") as batch_op:
        batch_op.create_index("ix_notifications_id", ["id"], unique=False)
        batch_op.create_index("ix_notifications_workspace_id", ["workspace_id"], unique=False)

    op.create_table(
        "reports",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=220), nullable=False),
        sa.Column("report_type", sa.String(length=80), nullable=False),
        sa.Column("date_from", sa.String(length=20), nullable=True),
        sa.Column("date_to", sa.String(length=20), nullable=True),
        sa.Column("campaign_ids", sa.JSON(), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("data_snapshot", sa.JSON(), nullable=True),
        sa.Column("is_demo", sa.Boolean(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("reports") as batch_op:
        batch_op.create_index("ix_reports_id", ["id"], unique=False)
        batch_op.create_index("ix_reports_workspace_id", ["workspace_id"], unique=False)

    op.create_table(
        "team_members",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=180), nullable=False),
        sa.Column("role", sa.String(length=40), nullable=True),
        sa.Column("permissions", sa.JSON(), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=True),
        sa.Column("invited_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("team_members") as batch_op:
        batch_op.create_index("ix_team_members_id", ["id"], unique=False)
        batch_op.create_index("ix_team_members_workspace_id", ["workspace_id"], unique=False)

    op.create_table(
        "workspace_settings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("ai_provider", sa.String(length=40), nullable=True),
        sa.Column("ai_model", sa.String(length=120), nullable=True),
        sa.Column("ai_api_key", sa.String(length=500), nullable=True),
        sa.Column("ai_base_url", sa.String(length=300), nullable=True),
        sa.Column("notify_campaigns", sa.Boolean(), nullable=True),
        sa.Column("notify_ai_tasks", sa.Boolean(), nullable=True),
        sa.Column("notify_performance", sa.Boolean(), nullable=True),
        sa.Column("notify_account", sa.Boolean(), nullable=True),
        sa.Column("alert_ctr_threshold", sa.Float(), nullable=True),
        sa.Column("alert_roas_threshold", sa.Float(), nullable=True),
        sa.Column("two_factor_enabled", sa.Boolean(), nullable=True),
        sa.Column("session_timeout_minutes", sa.Integer(), nullable=True),
        sa.Column("ai_credits_used", sa.Integer(), nullable=True),
        sa.Column("ai_credits_limit", sa.Integer(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("workspace_id"),
    )
    with op.batch_alter_table("workspace_settings") as batch_op:
        batch_op.create_index("ix_workspace_settings_id", ["id"], unique=False)

    op.create_table(
        "agent_logs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("run_id", sa.Integer(), nullable=False),
        sa.Column("agent_key", sa.String(length=40), nullable=False),
        sa.Column("level", sa.String(length=20), nullable=True),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["run_id"], ["agent_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("agent_logs") as batch_op:
        batch_op.create_index("ix_agent_logs_id", ["id"], unique=False)
        batch_op.create_index("ix_agent_logs_run_id", ["run_id"], unique=False)

    op.create_table(
        "agent_tasks",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("run_id", sa.Integer(), nullable=False),
        sa.Column("agent_key", sa.String(length=40), nullable=False),
        sa.Column("agent_name", sa.String(length=100), nullable=False),
        sa.Column("sequence_order", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=True),
        sa.Column("progress", sa.Integer(), nullable=True),
        sa.Column("current_task", sa.String(length=260), nullable=True),
        sa.Column("input_context", sa.JSON(), nullable=True),
        sa.Column("output_data", sa.JSON(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("requires_approval", sa.Boolean(), nullable=True),
        sa.Column("approved", sa.Boolean(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["run_id"], ["agent_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("agent_tasks") as batch_op:
        batch_op.create_index("ix_agent_tasks_id", ["id"], unique=False)
        batch_op.create_index("ix_agent_tasks_run_id", ["run_id"], unique=False)

    op.create_table(
        "ai_recommendations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("campaign_id", sa.Integer(), nullable=True),
        sa.Column("category", sa.String(length=80), nullable=True),
        sa.Column("title", sa.String(length=220), nullable=False),
        sa.Column("problem_identified", sa.Text(), nullable=False),
        sa.Column("evidence", sa.Text(), nullable=False),
        sa.Column("suggested_improvement", sa.Text(), nullable=False),
        sa.Column("expected_impact", sa.String(length=220), nullable=False),
        sa.Column("priority", sa.String(length=20), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=True),
        sa.Column("is_demo", sa.Boolean(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["campaign_id"], ["campaigns.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("ai_recommendations") as batch_op:
        batch_op.create_index("ix_ai_recommendations_id", ["id"], unique=False)
        batch_op.create_index("ix_ai_recommendations_workspace_id", ["workspace_id"], unique=False)

    op.create_table(
        "calendar_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("campaign_id", sa.Integer(), nullable=True),
        sa.Column("content_id", sa.Integer(), nullable=True),
        sa.Column("title", sa.String(length=220), nullable=False),
        sa.Column("platform", sa.String(length=60), nullable=False),
        sa.Column("content_type", sa.String(length=80), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("scheduled_at", sa.String(length=30), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=True),
        sa.Column("note", sa.String(length=300), nullable=True),
        sa.Column("is_demo", sa.Boolean(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["campaign_id"], ["campaigns.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["content_id"], ["generated_content.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("calendar_events") as batch_op:
        batch_op.create_index("ix_calendar_events_id", ["id"], unique=False)
        batch_op.create_index("ix_calendar_events_scheduled_at", ["scheduled_at"], unique=False)
        batch_op.create_index("ix_calendar_events_workspace_id", ["workspace_id"], unique=False)

    op.create_table(
        "campaign_metrics",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("campaign_id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("date", sa.String(length=20), nullable=False),
        sa.Column("impressions", sa.Integer(), nullable=True),
        sa.Column("reach", sa.Integer(), nullable=True),
        sa.Column("clicks", sa.Integer(), nullable=True),
        sa.Column("engagements", sa.Integer(), nullable=True),
        sa.Column("conversions", sa.Integer(), nullable=True),
        sa.Column("spend", sa.Float(), nullable=True),
        sa.Column("revenue", sa.Float(), nullable=True),
        sa.Column("is_demo", sa.Boolean(), nullable=True),
        sa.ForeignKeyConstraint(["campaign_id"], ["campaigns.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("campaign_metrics") as batch_op:
        batch_op.create_index("ix_campaign_metrics_campaign_id", ["campaign_id"], unique=False)
        batch_op.create_index("ix_campaign_metrics_date", ["date"], unique=False)
        batch_op.create_index("ix_campaign_metrics_id", ["id"], unique=False)
        batch_op.create_index("ix_campaign_metrics_workspace_id", ["workspace_id"], unique=False)


def downgrade() -> None:
    for tbl in (
        "campaign_metrics",
        "calendar_events",
        "ai_recommendations",
        "agent_tasks",
        "agent_logs",
        "workspace_settings",
        "team_members",
        "reports",
        "notifications",
        "marketing_strategies",
        "generated_content",
        "competitors",
        "campaigns",
        "campaign_reports",
        "audience_segments",
        "assistant_messages",
        "agent_runs",
        "workspaces",
        "users",
    ):
        op.drop_table(tbl)
