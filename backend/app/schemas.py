from typing import Any, Optional
from datetime import date, datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Clean(BaseModel):
    """Trims strings before length checks, so whitespace-only values are rejected."""
    model_config = ConfigDict(str_strip_whitespace=True)


def _iso_date(v):
    if v:
        date.fromisoformat(v)
    return v


def _iso_datetime(v):
    if v:
        datetime.fromisoformat(v.replace("Z", "+00:00"))
    return v


CAMPAIGN_STATUS = "^(Draft|Active|Paused|Completed|Scheduled)$"
EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


def _strong_password(v: str) -> str:
    if len(v) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if not any(ch.isalpha() for ch in v) or not any(ch.isdigit() for ch in v):
        raise ValueError("Password must include at least one letter and one number.")
    return v


# -------- Auth --------
class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=180, pattern=EMAIL)
    password: str = Field(..., min_length=8, max_length=128)
    company_name: str = Field(..., min_length=2, max_length=160)
    industry: str = Field(default="SaaS & Technology", max_length=120)
    job_title: str = Field(default="Marketing Director", max_length=120)
    load_demo_data: bool = True

    _pw = field_validator("password")(_strong_password)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=4, max_length=180)
    password: str = Field(..., min_length=1, max_length=128)


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(..., min_length=20, max_length=512)


class LogoutRequest(BaseModel):
    refresh_token: Optional[str] = Field(default=None, max_length=512)


class ProfileUpdateRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    company_name: Optional[str] = None
    job_title: Optional[str] = None
    avatar_url: Optional[str] = None


class PasswordUpdateRequest(BaseModel):
    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8, max_length=128)

    _pw = field_validator("new_password")(_strong_password)


# -------- Workspace & Settings --------
class WorkspaceCreate(Clean):
    name: str = Field(..., min_length=2, max_length=160)
    business_name: str = Field(..., min_length=2, max_length=160)
    industry: str = Field(default="SaaS & Technology", max_length=120)
    description: str = ""
    website: str = ""
    currency: str = "USD"
    timezone: str = "UTC"
    load_demo_data: bool = False


class WorkspaceUpdate(Clean):
    name: Optional[str] = None
    business_name: Optional[str] = None
    industry: Optional[str] = None
    description: Optional[str] = None
    website: Optional[str] = None
    currency: Optional[str] = None
    timezone: Optional[str] = None


class TeamMemberCreate(Clean):
    name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., max_length=180, pattern=EMAIL)
    role: str = Field(default="Marketer", pattern="^(Admin|Manager|Marketer|Analyst|Viewer)$")
    permissions: list[str] = Field(default_factory=lambda: ["view_analytics", "edit_campaigns"])
    status: str = Field(default="Invited", pattern="^(Active|Invited)$")


class TeamMemberUpdate(BaseModel):
    role: Optional[str] = Field(default=None, pattern="^(Admin|Manager|Marketer|Analyst|Viewer)$")
    permissions: Optional[list[str]] = None
    status: Optional[str] = Field(default=None, pattern="^(Active|Invited)$")


class SettingsUpdate(BaseModel):
    ai_provider: Optional[str] = None
    ai_model: Optional[str] = None
    ai_api_key: Optional[str] = None  # empty string ignored unless clear_api_key=True
    clear_api_key: Optional[bool] = False
    ai_base_url: Optional[str] = None
    notify_campaigns: Optional[bool] = None
    notify_ai_tasks: Optional[bool] = None
    notify_performance: Optional[bool] = None
    notify_account: Optional[bool] = None
    alert_ctr_threshold: Optional[float] = None
    alert_roas_threshold: Optional[float] = None
    two_factor_enabled: Optional[bool] = None
    session_timeout_minutes: Optional[int] = None


# -------- Campaigns --------
class CampaignCreate(Clean):
    name: str = Field(..., min_length=2, max_length=200)
    description: str = ""
    objective: str = "Conversions"
    campaign_type: str = "Paid Social"
    platform: str
    target_audience: str = ""
    target_location: str = "United States"
    budget: float = Field(..., ge=0)
    daily_budget: float = Field(..., ge=0)
    start_date: str
    end_date: str
    status: str = Field(default="Draft", pattern=CAMPAIGN_STATUS)
    ad_headline: str = ""
    ad_content: str = ""
    call_to_action: str = "Learn More"
    seed_simulated_metrics: bool = False

    _dates = field_validator("start_date", "end_date")(_iso_date)


class CampaignUpdate(Clean):
    name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    description: Optional[str] = None
    objective: Optional[str] = None
    campaign_type: Optional[str] = None
    platform: Optional[str] = None
    target_audience: Optional[str] = None
    target_location: Optional[str] = None
    budget: Optional[float] = Field(default=None, ge=0)
    daily_budget: Optional[float] = Field(default=None, ge=0)
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    status: Optional[str] = Field(default=None, pattern=CAMPAIGN_STATUS)
    ad_headline: Optional[str] = None
    ad_content: Optional[str] = None
    call_to_action: Optional[str] = None

    _dates = field_validator("start_date", "end_date")(_iso_date)


class CampaignMetricCreate(BaseModel):
    date: str
    impressions: int = Field(ge=0)
    reach: int = Field(ge=0)
    clicks: int = Field(ge=0)
    engagements: int = Field(ge=0)
    conversions: int = Field(ge=0)
    spend: float = Field(ge=0)
    revenue: float = Field(ge=0)

    _date = field_validator("date")(lambda v: date.fromisoformat(v).isoformat())

    @model_validator(mode="after")
    def funnel_is_possible(self):
        if self.reach > self.impressions or self.clicks > self.impressions:
            raise ValueError("Reach and clicks cannot exceed impressions.")
        if self.conversions > self.clicks:
            raise ValueError("Conversions cannot exceed clicks.")
        return self


# -------- AI Marketing Studio --------
class StrategyGenerateRequest(Clean):
    business_name: str = Field(..., min_length=1)
    industry: str = Field(..., min_length=1)
    product_name: str = Field(..., min_length=1)
    product_description: str = Field(..., min_length=5)
    target_audience: str = Field(..., min_length=2)
    target_location: str = "Global"
    marketing_objective: str = "Lead Generation & Conversions"
    campaign_budget: float = Field(..., gt=0)
    campaign_duration: str = "30 Days"
    preferred_platforms: list[str] = Field(default_factory=lambda: ["Instagram", "Search Ads", "LinkedIn"])
    brand_tone: str = "Confident & Analytical"
    content_language: str = "English"
    competitor_info: str = ""


class StrategyUpdateRequest(BaseModel):
    title: Optional[str] = None
    output: Optional[dict[str, Any]] = None


# -------- AI Content Studio --------
class ContentGenerateRequest(Clean):
    product_service: str = Field(..., min_length=1, max_length=200)
    content_type: str = Field(..., min_length=1, max_length=80)
    target_audience: str = Field(default="Target customers", min_length=1, max_length=240)
    platform: str = Field(default="Instagram", max_length=60)
    brand_tone: str = Field(default="Professional", max_length=60)
    secondary_tones: list[str] = Field(default_factory=list)
    language: str = Field(default="English")
    content_length: str = Field(default="Medium", pattern="^(Short|Medium|Long)$")
    marketing_objective: str = Field(default="Engagement", max_length=80)
    keywords: str = ""
    variations_count: int = Field(default=3, ge=1, le=5)
    extra_fields: dict[str, Any] = Field(default_factory=dict)

    @field_validator("language")
    @classmethod
    def valid_language(cls, v: str) -> str:
        norm = (v or "English").strip().lower()
        mapping = {"english": "English", "tanglish": "Tanglish", "tamil": "Tamil"}
        if norm not in mapping:
            raise ValueError("Language must be English, Tanglish, or Tamil.")
        return mapping[norm]


class ContentSaveRequest(Clean):
    title: str = Field(..., min_length=1)
    content_type: str
    platform: str
    product_service: str = ""
    target_audience: str = ""
    brand_tone: str = "Professional"
    language: str = "English"
    objective: str = "Engagement"
    keywords: str = ""
    body: str = Field(..., min_length=1)
    variations: list[str] = Field(default_factory=list)
    hashtags: list[str] = Field(default_factory=list)
    extra_fields: dict[str, Any] = Field(default_factory=dict)
    structured_variations: list[dict[str, Any]] = Field(default_factory=list)
    status: str = "Draft"
    generation_mode: str = "local_engine"


class ContentUpdateRequest(BaseModel):
    title: Optional[str] = None
    body: Optional[str] = None
    status: Optional[str] = None
    hashtags: Optional[list[str]] = None
    variations: Optional[list[str]] = None
    structured_variations: Optional[list[dict[str, Any]]] = None


# -------- Calendar --------
class CalendarEventCreate(Clean):
    title: str = Field(..., min_length=1, max_length=220)
    platform: str
    content_type: str = "Post"
    description: str = ""
    scheduled_at: str
    status: str = "Scheduled"
    campaign_id: Optional[int] = None
    content_id: Optional[int] = None

    _when = field_validator("scheduled_at")(_iso_datetime)


class CalendarEventUpdate(Clean):
    title: Optional[str] = None
    platform: Optional[str] = None
    content_type: Optional[str] = None
    description: Optional[str] = None
    scheduled_at: Optional[str] = None
    status: Optional[str] = None
    campaign_id: Optional[int] = None

    _when = field_validator("scheduled_at")(_iso_datetime)


# -------- Audience & Competitors --------
class AudienceSegmentCreate(Clean):
    name: str = Field(..., min_length=2, max_length=160)
    description: str = ""
    size_estimate: int = Field(default=50000, ge=0)
    age_range: str = "25-44"
    gender_split: dict[str, int] = Field(default_factory=lambda: {"Female": 46, "Male": 51, "Other/Unknown": 3})
    top_locations: list[dict[str, Any]] = Field(default_factory=list)
    interests: list[str] = Field(default_factory=list)
    behaviors: list[str] = Field(default_factory=list)
    preferred_platforms: list[str] = Field(default_factory=list)
    engagement_rate: float = Field(default=3.2, ge=0)
    conversion_propensity: float = Field(default=4.5, ge=0)


class CompetitorCreate(Clean):
    name: str = Field(..., min_length=2, max_length=160)
    industry: str = ""
    website: str = ""
    social_presence: dict[str, str] = Field(default_factory=dict)
    posting_frequency: str = "3-4 posts/week"
    engagement_rate: float = Field(default=0.0, ge=0)
    estimated_share_of_voice: float = Field(default=0.0, ge=0)
    content_strategy: str = ""
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    opportunities: list[str] = Field(default_factory=list)
    threats: list[str] = Field(default_factory=list)


class CompetitorUpdate(Clean):
    name: Optional[str] = None
    industry: Optional[str] = None
    website: Optional[str] = None
    social_presence: Optional[dict[str, str]] = None
    posting_frequency: Optional[str] = None
    engagement_rate: Optional[float] = None
    estimated_share_of_voice: Optional[float] = None
    content_strategy: Optional[str] = None
    strengths: Optional[list[str]] = None
    weaknesses: Optional[list[str]] = None
    opportunities: Optional[list[str]] = None
    threats: Optional[list[str]] = None


# -------- Optimization --------
class RecommendationStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(Pending|Accepted|Rejected|Implemented)$")
    actual_outcome: Optional[str] = Field(default=None, max_length=500)


class CampaignReportRecUpdate(Clean):
    approval_status: Optional[str] = Field(default=None, pattern="^(Pending|Approved|Rejected)$")
    implementation_status: Optional[str] = Field(default=None, pattern="^(Not Started|In Progress|Implemented)$")
    recommended_action: Optional[str] = Field(default=None, min_length=3, max_length=1500)
    expected_impact: Optional[str] = Field(default=None, max_length=300)
    priority: Optional[str] = Field(default=None, pattern="^(High|Medium|Low)$")
    notes: Optional[str] = Field(default=None, max_length=1000)
    actual_outcome: Optional[str] = Field(default=None, max_length=1000)


# -------- Agents --------
class AgentRunRequest(Clean):
    user_request: str = Field(..., min_length=3, max_length=3000)
    objective: str = Field(default="Full Campaign Intelligence", max_length=120)
    selected_agents: list[str] = Field(default_factory=list)
    require_approval_gate: bool = True
    run_in_background: bool = False


class AgentApprovalRequest(BaseModel):
    approved: bool
    note: Optional[str] = ""


# -------- Reports --------
class ReportGenerateRequest(Clean):
    title: str = Field(..., min_length=2, max_length=220)
    report_type: str
    date_from: str = ""
    date_to: str = ""
    campaign_ids: list[int] = Field(default_factory=list)

    _dates = field_validator("date_from", "date_to")(_iso_date)

    @field_validator("report_type")
    @classmethod
    def known_type(cls, v):
        if not v.endswith(" Report"):
            raise ValueError("Unknown report type.")
        allowed = {"Campaign Performance", "Weekly Marketing", "Monthly Marketing", "AI Marketing Strategy",
                   "Competitor Analysis", "Audience Analysis", "Content Performance", "Optimization", "AI Optimization"}
        if v[:-7] not in allowed:
            raise ValueError("Unknown report type.")
        return v


# -------- Global Assistant --------
class AssistantChatRequest(Clean):
    message: str = Field(..., min_length=1, max_length=2000)
    campaign_id: Optional[int] = None
    current_page: str = "overview"
    session_id: str = Field(default="default", min_length=1, max_length=64)
