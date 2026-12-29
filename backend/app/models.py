from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from app.database import Base


def utcnow():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(120), nullable=False)
    email = Column(String(180), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    company_name = Column(String(160), default="")
    job_title = Column(String(120), default="Marketing Director")
    avatar_url = Column(String(500), default="")
    role = Column(String(40), default="Admin")
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    last_login_at = Column(DateTime(timezone=True), nullable=True)

    workspaces = relationship("Workspace", back_populates="owner", cascade="all, delete-orphan")
    sessions = relationship("UserSession", back_populates="user", cascade="all, delete-orphan")


class Workspace(Base):
    __tablename__ = "workspaces"

    id = Column(Integer, primary_key=True, index=True)
    owner_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(160), nullable=False)
    business_name = Column(String(160), nullable=False)
    industry = Column(String(120), default="SaaS & Technology")
    description = Column(Text, default="")
    website = Column(String(300), default="")
    currency = Column(String(10), default="USD")
    timezone = Column(String(80), default="UTC")
    plan = Column(String(40), default="Growth Pro")
    has_demo_data = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    owner = relationship("User", back_populates="workspaces")
    campaigns = relationship("Campaign", back_populates="workspace", cascade="all, delete-orphan")
    settings = relationship("WorkspaceSetting", back_populates="workspace", uselist=False, cascade="all, delete-orphan")
    team_members = relationship("TeamMember", cascade="all, delete-orphan")
    strategies = relationship("MarketingStrategy", cascade="all, delete-orphan")
    generated_contents = relationship("GeneratedContent", cascade="all, delete-orphan")
    calendar_events = relationship("CalendarEvent", cascade="all, delete-orphan")
    audience_segments = relationship("AudienceSegment", cascade="all, delete-orphan")
    competitors = relationship("Competitor", cascade="all, delete-orphan")
    recommendations = relationship("AIRecommendation", cascade="all, delete-orphan")
    agent_runs = relationship("AgentRun", cascade="all, delete-orphan")
    reports = relationship("Report", cascade="all, delete-orphan")
    notifications = relationship("Notification", cascade="all, delete-orphan")
    assistant_messages = relationship("AssistantMessage", cascade="all, delete-orphan")
    campaign_reports = relationship("CampaignReport", cascade="all, delete-orphan")


class WorkspaceSetting(Base):
    __tablename__ = "workspace_settings"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id", ondelete="CASCADE"), unique=True, nullable=False)

    # AI Provider config (API keys stored only in DB locally; never returned in plaintext)
    ai_provider = Column(String(40), default="none")  # none | openai | gemini | openai_compatible
    ai_model = Column(String(120), default="")
    ai_api_key = Column(String(500), default="")
    ai_base_url = Column(String(300), default="")

    # Notifications preferences
    notify_campaigns = Column(Boolean, default=True)
    notify_ai_tasks = Column(Boolean, default=True)
    notify_performance = Column(Boolean, default=True)
    notify_account = Column(Boolean, default=True)
    alert_ctr_threshold = Column(Float, default=1.0)
    alert_roas_threshold = Column(Float, default=2.0)

    # Security / Session
    two_factor_enabled = Column(Boolean, default=False)
    session_timeout_minutes = Column(Integer, default=1440)

    # Subscription usage counters
    ai_credits_used = Column(Integer, default=0)
    ai_credits_limit = Column(Integer, default=5000)

    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    workspace = relationship("Workspace", back_populates="settings")


class TeamMember(Base):
    __tablename__ = "team_members"
    __table_args__ = (
        Index("ix_team_members_ws_email", "workspace_id", "email"),
    )

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(120), nullable=False)
    email = Column(String(180), nullable=False)
    role = Column(String(40), default="Marketer")  # Admin | Manager | Marketer | Analyst | Viewer
    permissions = Column(JSON, default=list)
    status = Column(String(30), default="Invited")  # Active | Invited
    invited_at = Column(DateTime(timezone=True), default=utcnow)


class Campaign(Base):
    __tablename__ = "campaigns"
    __table_args__ = (
        Index("ix_campaigns_ws_status_platform", "workspace_id", "status", "platform"),
    )

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    description = Column(Text, default="")
    objective = Column(String(80), default="Conversions")  # Awareness | Traffic | Engagement | Leads | Conversions | Sales
    campaign_type = Column(String(80), default="Paid Social")  # Search | Display | Paid Social | Video | Email | Content
    platform = Column(String(60), nullable=False)  # Instagram | Facebook | YouTube | Search Ads | LinkedIn | Email | TikTok
    target_audience = Column(String(300), default="")
    target_location = Column(String(200), default="United States")
    budget = Column(Float, default=1000.0)
    daily_budget = Column(Float, default=50.0)
    start_date = Column(String(20), nullable=False)
    end_date = Column(String(20), nullable=False)
    status = Column(String(30), default="Draft")  # Active | Draft | Paused | Completed
    ad_headline = Column(String(200), default="")
    ad_content = Column(Text, default="")
    call_to_action = Column(String(80), default="Learn More")
    is_demo = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    workspace = relationship("Workspace", back_populates="campaigns")
    daily_metrics = relationship("CampaignMetric", back_populates="campaign", cascade="all, delete-orphan")


class CampaignMetric(Base):
    __tablename__ = "campaign_metrics"
    __table_args__ = (
        Index("ix_campaign_metrics_ws_camp_date", "workspace_id", "campaign_id", "date"),
    )

    id = Column(Integer, primary_key=True, index=True)
    campaign_id = Column(Integer, ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    date = Column(String(20), nullable=False, index=True)
    impressions = Column(Integer, default=0)
    reach = Column(Integer, default=0)
    clicks = Column(Integer, default=0)
    engagements = Column(Integer, default=0)
    conversions = Column(Integer, default=0)
    spend = Column(Float, default=0.0)
    revenue = Column(Float, default=0.0)
    is_demo = Column(Boolean, default=False)

    campaign = relationship("Campaign", back_populates="daily_metrics")


class MarketingStrategy(Base):
    __tablename__ = "marketing_strategies"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(220), nullable=False)
    inputs = Column(JSON, nullable=False)
    output = Column(JSON, nullable=False)
    generation_mode = Column(String(60), default="local_engine")  # live_llm | local_engine
    is_demo = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class GeneratedContent(Base):
    __tablename__ = "generated_content"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(220), nullable=False)
    content_type = Column(String(80), nullable=False)
    platform = Column(String(60), nullable=False)
    product_service = Column(String(200), default="")
    target_audience = Column(String(240), default="")
    brand_tone = Column(String(60), default="Professional")
    language = Column(String(40), default="English")
    objective = Column(String(80), default="Engagement")
    keywords = Column(String(300), default="")
    body = Column(Text, nullable=False)
    variations = Column(JSON, default=list)
    hashtags = Column(JSON, default=list)
    extra_fields = Column(JSON, default=dict)
    structured_variations = Column(JSON, default=list)
    status = Column(String(30), default="Draft")  # Draft | Ready | Scheduled
    generation_mode = Column(String(60), default="local_engine")
    is_demo = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class CalendarEvent(Base):
    __tablename__ = "calendar_events"
    __table_args__ = (
        Index("ix_calendar_events_ws_scheduled", "workspace_id", "scheduled_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    campaign_id = Column(Integer, ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True)
    content_id = Column(Integer, ForeignKey("generated_content.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(220), nullable=False)
    platform = Column(String(60), nullable=False)
    content_type = Column(String(80), default="Post")
    description = Column(Text, default="")
    scheduled_at = Column(String(30), nullable=False, index=True)  # ISO datetime YYYY-MM-DDTHH:MM
    status = Column(String(30), default="Scheduled")  # Draft | Scheduled | Published | Failed
    note = Column(String(300), default="Local schedule only (no external publishing integration connected)")
    is_demo = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class AudienceSegment(Base):
    __tablename__ = "audience_segments"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(160), nullable=False)
    description = Column(Text, default="")
    size_estimate = Column(Integer, default=0)
    age_range = Column(String(40), default="25-44")
    gender_split = Column(JSON, default=dict)  # {"Female": 48, "Male": 49, "Other/Unknown": 3}
    top_locations = Column(JSON, default=list)
    interests = Column(JSON, default=list)
    behaviors = Column(JSON, default=list)
    preferred_platforms = Column(JSON, default=list)
    engagement_rate = Column(Float, default=0.0)
    conversion_propensity = Column(Float, default=0.0)
    best_active_hours = Column(JSON, default=list)
    persona_summary = Column(JSON, default=dict)
    targeting_recommendations = Column(JSON, default=list)
    is_demo = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class Competitor(Base):
    __tablename__ = "competitors"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(160), nullable=False)
    industry = Column(String(120), default="")
    website = Column(String(300), default="")
    social_presence = Column(JSON, default=dict)  # {"Instagram": "...", "YouTube": "...", ...}
    posting_frequency = Column(String(80), default="4-5 posts/week")
    engagement_rate = Column(Float, default=0.0)
    estimated_share_of_voice = Column(Float, default=0.0)
    content_strategy = Column(Text, default="")
    strengths = Column(JSON, default=list)
    weaknesses = Column(JSON, default=list)
    opportunities = Column(JSON, default=list)
    threats = Column(JSON, default=list)
    ai_insights = Column(Text, default="")
    is_demo = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class AIRecommendation(Base):
    __tablename__ = "ai_recommendations"
    __table_args__ = (
        Index("ix_ai_recommendations_ws_status", "workspace_id", "status"),
    )

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    campaign_id = Column(Integer, ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True)
    category = Column(String(80), default="Budget Allocation")
    title = Column(String(220), nullable=False)
    problem_identified = Column(Text, nullable=False)
    evidence = Column(Text, nullable=False)
    suggested_improvement = Column(Text, nullable=False)
    expected_impact = Column(String(220), nullable=False)
    confidence_level = Column(String(40), default="Medium (70%)")
    actual_outcome = Column(Text, default="")
    priority = Column(String(20), default="Medium")  # High | Medium | Low
    status = Column(String(30), default="Pending")  # Pending | Accepted | Rejected | Implemented
    is_demo = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class AgentRun(Base):
    __tablename__ = "agent_runs"
    __table_args__ = (
        Index("ix_agent_runs_ws_status", "workspace_id", "status"),
    )

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    user_request = Column(Text, nullable=False)
    objective = Column(String(120), default="Full Marketing Workflow")
    status = Column(String(30), default="Running")  # Idle | Running | Completed | Failed | Waiting for Approval
    selected_agents = Column(JSON, default=list)
    final_output = Column(JSON, nullable=True)
    generation_mode = Column(String(60), default="local_engine")
    created_at = Column(DateTime(timezone=True), default=utcnow)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    tasks = relationship("AgentTask", back_populates="run", cascade="all, delete-orphan", order_by="AgentTask.sequence_order")
    logs = relationship("AgentLog", back_populates="run", cascade="all, delete-orphan", order_by="AgentLog.id")


class AgentTask(Base):
    __tablename__ = "agent_tasks"

    id = Column(Integer, primary_key=True, index=True)
    run_id = Column(Integer, ForeignKey("agent_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    agent_key = Column(String(40), nullable=False)
    agent_name = Column(String(100), nullable=False)
    sequence_order = Column(Integer, default=0)
    status = Column(String(30), default="Idle")  # Idle | Running | Completed | Failed | Waiting for Approval
    progress = Column(Integer, default=0)
    current_task = Column(String(260), default="")
    input_context = Column(JSON, default=dict)
    output_data = Column(JSON, nullable=True)
    error_message = Column(Text, nullable=True)
    requires_approval = Column(Boolean, default=False)
    approved = Column(Boolean, nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    run = relationship("AgentRun", back_populates="tasks")


class AgentLog(Base):
    __tablename__ = "agent_logs"

    id = Column(Integer, primary_key=True, index=True)
    run_id = Column(Integer, ForeignKey("agent_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    agent_key = Column(String(40), nullable=False)
    level = Column(String(20), default="INFO")  # INFO | SUCCESS | WARNING | ERROR
    message = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    run = relationship("AgentRun", back_populates="logs")


class Report(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(220), nullable=False)
    report_type = Column(String(80), nullable=False)
    date_from = Column(String(20), default="")
    date_to = Column(String(20), default="")
    campaign_ids = Column(JSON, default=list)
    summary = Column(Text, default="")
    data_snapshot = Column(JSON, default=dict)
    is_demo = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    category = Column(String(40), default="System")  # Campaign | AI | Alert | Account | System
    title = Column(String(180), nullable=False)
    message = Column(Text, nullable=False)
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class AssistantMessage(Base):
    __tablename__ = "assistant_messages"
    __table_args__ = (
        Index("ix_assistant_messages_ws_session", "workspace_id", "session_id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    session_id = Column(String(64), default="default", nullable=False)
    role = Column(String(20), nullable=False)  # user | assistant
    content = Column(Text, nullable=False)
    metadata_json = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class CampaignReport(Base):
    __tablename__ = "campaign_reports"
    __table_args__ = (
        Index("ix_campaign_reports_ws_created", "workspace_id", "created_at"),
    )
    id = Column(Integer, primary_key=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    filename = Column(String(200), nullable=False)
    file_format = Column(String(20), default="CSV")
    file_size = Column(Integer, default=0)
    platform = Column(String(40), nullable=False)
    period = Column(String(80), default="")
    column_mapping_json = Column(JSON, default=dict)
    ai_summary = Column(Text, default="")
    agent_run_id = Column(Integer, ForeignKey("agent_runs.id", ondelete="SET NULL"), nullable=True)
    result_json = Column(Text, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    recommendations = relationship(
        "CampaignReportRecommendation",
        back_populates="report",
        cascade="all, delete-orphan",
        order_by="CampaignReportRecommendation.id",
    )


class CampaignReportRecommendation(Base):
    __tablename__ = "campaign_report_recommendations"
    __table_args__ = (
        Index("ix_cr_recs_report_ws", "report_id", "workspace_id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    report_id = Column(Integer, ForeignKey("campaign_reports.id", ondelete="CASCADE"), nullable=False, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    campaign_name = Column(String(200), nullable=False)
    identified_issue = Column(String(160), nullable=False)
    supporting_kpi_values = Column(JSON, default=dict)
    explanation = Column(Text, default="")
    recommended_action = Column(Text, nullable=False)
    expected_impact = Column(String(300), default="")
    confidence_level = Column(String(60), default="Medium")
    priority = Column(String(20), default="Medium")  # High | Medium | Low
    supporting_evidence = Column(Text, default="")
    agent_source = Column(String(80), default="Optimization Agent")
    approval_status = Column(String(30), default="Pending")  # Pending | Approved | Rejected
    implementation_status = Column(String(30), default="Not Started")  # Not Started | In Progress | Implemented
    notes = Column(Text, default="")
    actual_outcome = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    report = relationship("CampaignReport", back_populates="recommendations")


class UserSession(Base):
    __tablename__ = "user_sessions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    jti = Column(String(64), unique=True, nullable=False, index=True)
    refresh_token_hash = Column(String(128), unique=True, nullable=False, index=True)
    user_agent = Column(String(255), default="")
    ip_address = Column(String(64), default="")
    expires_at = Column(DateTime(timezone=True), nullable=False)
    revoked_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    last_used_at = Column(DateTime(timezone=True), nullable=True)

    user = relationship("User", back_populates="sessions")


class RevokedToken(Base):
    __tablename__ = "revoked_tokens"

    id = Column(Integer, primary_key=True, index=True)
    jti = Column(String(64), unique=True, nullable=False, index=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    revoked_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
