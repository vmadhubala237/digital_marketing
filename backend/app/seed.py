from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from app.auth import hash_password
from app.models import (
    AIRecommendation,
    AgentLog,
    AgentRun,
    AgentTask,
    AudienceSegment,
    CalendarEvent,
    Campaign,
    CampaignMetric,
    Competitor,
    GeneratedContent,
    MarketingStrategy,
    Notification,
    Report,
    TeamMember,
    User,
    Workspace,
    WorkspaceSetting,
)
from app.services.analytics import generate_simulated_series_for_campaign
from app.services.optimizer import generate_recommendations_for_workspace
from app.services.ai_service import generate_marketing_strategy


def seed_workspace_demo_data(db: Session, workspace: Workspace):
    today = datetime.now(timezone.utc).date()

    # Clear existing demo rows first to avoid duplicates
    clear_workspace_demo_data(db, workspace.id, mark_flag=False)

    campaign_defs = [
        {
            "name": "Q4 High-Intent Search Capture",
            "description": "Search campaigns targeting bottom-funnel software buyers comparing marketing analytics solutions.",
            "objective": "Conversions",
            "campaign_type": "Search",
            "platform": "Search Ads",
            "target_audience": "VP Marketing & Growth Leads",
            "target_location": "United States & Canada",
            "budget": 12000.0,
            "daily_budget": 400.0,
            "start_date": (today - timedelta(days=30)).isoformat(),
            "end_date": (today + timedelta(days=15)).isoformat(),
            "status": "Active",
            "ad_headline": "Turn Ad Data Into Autonomous Growth",
            "ad_content": "Unify strategy, content, and KPI optimization inside one AI-native marketing command center.",
            "call_to_action": "Start Free Trial",
        },
        {
            "name": "Instagram Reels Product Discovery",
            "description": "Short-form vertical video showcasing before/after campaign workflows for DTC & SaaS founders.",
            "objective": "Engagement",
            "campaign_type": "Paid Social",
            "platform": "Instagram",
            "target_audience": "Startup Founders & Digital Marketers (24–38)",
            "target_location": "United States, UK, India",
            "budget": 8500.0,
            "daily_budget": 280.0,
            "start_date": (today - timedelta(days=28)).isoformat(),
            "end_date": (today + timedelta(days=20)).isoformat(),
            "status": "Active",
            "ad_headline": "Cut Campaign Planning From Days to Minutes",
            "ad_content": "See how 8 specialized AI agents coordinate your research, copy, and optimization loop.",
            "call_to_action": "Watch Demo",
        },
        {
            "name": "LinkedIn ABM Executive Pipeline",
            "description": "Account-based carousel & lead-gen campaign targeting B2B marketing directors at 50–500 person firms.",
            "objective": "Leads",
            "campaign_type": "Paid Social",
            "platform": "LinkedIn",
            "target_audience": "B2B Marketing Directors & CMOs",
            "target_location": "North America & Europe",
            "budget": 9500.0,
            "daily_budget": 310.0,
            "start_date": (today - timedelta(days=26)).isoformat(),
            "end_date": (today + timedelta(days=25)).isoformat(),
            "status": "Active",
            "ad_headline": "The Modern CMO's AI Co-Pilot",
            "ad_content": "Replace fragmented spreadsheets with transparent multi-agent campaign intelligence.",
            "call_to_action": "Book Briefing",
        },
        {
            "name": "YouTube Explainer Retargeting",
            "description": "Mid-funnel product walkthrough ads served to website visitors who viewed pricing or features.",
            "objective": "Traffic",
            "campaign_type": "Video",
            "platform": "YouTube",
            "target_audience": "30-Day Pricing Page Visitors",
            "target_location": "Global English Markets",
            "budget": 6000.0,
            "daily_budget": 200.0,
            "start_date": (today - timedelta(days=25)).isoformat(),
            "end_date": (today + timedelta(days=10)).isoformat(),
            "status": "Paused",
            "ad_headline": "See How Teams Optimize ROAS Faster",
            "ad_content": "Two-minute walkthrough of MarketMind AI's Analytics and Optimization Engine.",
            "call_to_action": "Learn More",
        },
        {
            "name": "Lifecycle Email Nurture Wave",
            "description": "Automated onboarding & feature adoption sequence converting trial sign-ups to annual plans.",
            "objective": "Sales",
            "campaign_type": "Email",
            "platform": "Email",
            "target_audience": "Active Trial Accounts",
            "target_location": "Global",
            "budget": 1800.0,
            "daily_budget": 60.0,
            "start_date": (today - timedelta(days=30)).isoformat(),
            "end_date": (today + timedelta(days=30)).isoformat(),
            "status": "Active",
            "ad_headline": "Unlock Your Weekly AI Optimization Brief",
            "ad_content": "Personalized KPI breakdown and 3 quick wins ready for your review.",
            "call_to_action": "Open Dashboard",
        },
        {
            "name": "Facebook Lookalike Scale Test",
            "description": "Prospecting test against 2% converter lookalike segments with comparison carousels.",
            "objective": "Conversions",
            "campaign_type": "Paid Social",
            "platform": "Facebook",
            "target_audience": "2% Converter Lookalikes",
            "target_location": "United States",
            "budget": 5200.0,
            "daily_budget": 175.0,
            "start_date": (today - timedelta(days=45)).isoformat(),
            "end_date": (today - timedelta(days=10)).isoformat(),
            "status": "Completed",
            "ad_headline": "Smarter Campaigns Without Guesswork",
            "ad_content": "Track every click, CPA, and ROAS shift in one unified workspace.",
            "call_to_action": "Get Started",
        },
        {
            "name": "Spring Launch Teaser Sequence",
            "description": "Upcoming product release teaser campaign awaiting creative sign-off.",
            "objective": "Awareness",
            "campaign_type": "Content",
            "platform": "TikTok",
            "target_audience": "Creator-led Growth Teams",
            "target_location": "Global",
            "budget": 4500.0,
            "daily_budget": 150.0,
            "start_date": (today + timedelta(days=7)).isoformat(),
            "end_date": (today + timedelta(days=37)).isoformat(),
            "status": "Draft",
            "ad_headline": "Something Autonomous Is Launching",
            "ad_content": "Draft teaser copy queued for final brand tone check.",
            "call_to_action": "Join Waitlist",
        },
    ]

    created_campaigns = []
    for cd in campaign_defs:
        c = Campaign(workspace_id=workspace.id, is_demo=True, **cd)
        db.add(c)
        db.flush()
        created_campaigns.append(c)
        series = generate_simulated_series_for_campaign(c, days=30, is_demo=True)
        for row in series:
            db.add(row)

    # Audience Segments
    audience_defs = [
        {
            "name": "Growth-Stage SaaS Marketers",
            "description": "Hands-on demand gen and growth leads managing multi-channel budgets ($10k–$100k/mo).",
            "size_estimate": 142000,
            "age_range": "26-40",
            "gender_split": {"Female": 47, "Male": 50, "Other/Unknown": 3},
            "top_locations": [
                {"region": "United States", "share": 46},
                {"region": "United Kingdom", "share": 18},
                {"region": "India", "share": 16},
                {"region": "Canada", "share": 11},
                {"region": "Germany", "share": 9},
            ],
            "interests": ["Performance Marketing", "Marketing Automation", "SaaS Growth", "Analytics Dashboards", "AI Tools"],
            "behaviors": ["Compares vendors via G2/reviews", "Engages with KPI tear-downs", "Prefers free trial sandboxes"],
            "preferred_platforms": ["LinkedIn", "Search Ads", "Instagram"],
            "engagement_rate": 4.2,
            "conversion_propensity": 7.8,
            "best_active_hours": [
                {"hour": "08:00", "score": 52}, {"hour": "10:00", "score": 88},
                {"hour": "12:00", "score": 74}, {"hour": "15:00", "score": 81},
                {"hour": "18:00", "score": 69}, {"hour": "20:00", "score": 61},
            ],
            "persona_summary": {
                "name": "Maya Chen — Head of Growth",
                "goal": "Lift ROAS while cutting weekly reporting & content bottlenecks.",
                "objection": "Wants transparent metrics and human approval over budget changes.",
            },
            "targeting_recommendations": [
                "Target job titles around Demand Gen, Growth Lead, and Paid Acquisition.",
                "Lead with quantified workflow speed and transparent KPI math.",
            ],
        },
        {
            "name": "DTC & E-Commerce Founders",
            "description": "Lean founder-led brands scaling paid social and content calendars without large agencies.",
            "size_estimate": 218000,
            "age_range": "23-38",
            "gender_split": {"Female": 54, "Male": 43, "Other/Unknown": 3},
            "top_locations": [
                {"region": "United States", "share": 52},
                {"region": "India", "share": 21},
                {"region": "Australia", "share": 11},
                {"region": "United Kingdom", "share": 10},
                {"region": "Other", "share": 6},
            ],
            "interests": ["Instagram Reels", "Shopify Growth", "Copywriting", "ROAS Optimization", "Brand Building"],
            "behaviors": ["Mobile-first browsing", "Saves tactical carousel posts", "Fast decision cycle on clear ROI"],
            "preferred_platforms": ["Instagram", "TikTok", "Facebook"],
            "engagement_rate": 5.1,
            "conversion_propensity": 6.4,
            "best_active_hours": [
                {"hour": "08:00", "score": 44}, {"hour": "10:00", "score": 63},
                {"hour": "12:00", "score": 78}, {"hour": "15:00", "score": 66},
                {"hour": "18:00", "score": 89}, {"hour": "20:00", "score": 94},
            ],
            "persona_summary": {
                "name": "Rohan Kapoor — Brand Founder",
                "goal": "Produce high-converting ad creative and calendar plans without hiring a 5-person team.",
                "objection": "Skeptical of generic AI copy that sounds off-brand.",
            },
            "targeting_recommendations": [
                "Run 30-second Reels showing real campaign-to-calendar conversion.",
                "Emphasize brand tone controls and multi-variation ad testing.",
            ],
        },
        {
            "name": "Enterprise Marketing Executives",
            "description": "Senior CMOs and VPs evaluating governance, multi-workspace collaboration, and reporting rigor.",
            "size_estimate": 54000,
            "age_range": "35-55",
            "gender_split": {"Female": 42, "Male": 56, "Other/Unknown": 2},
            "top_locations": [
                {"region": "United States", "share": 49},
                {"region": "United Kingdom", "share": 20},
                {"region": "Germany", "share": 13},
                {"region": "Singapore", "share": 10},
                {"region": "Canada", "share": 8},
            ],
            "interests": ["Revenue Attribution", "AI Governance", "Marketing Strategy", "Board Reporting"],
            "behaviors": ["Downloads PDF executive summaries", "Books structured walkthroughs"],
            "preferred_platforms": ["LinkedIn", "Search Ads", "Email"],
            "engagement_rate": 2.8,
            "conversion_propensity": 8.6,
            "best_active_hours": [
                {"hour": "08:00", "score": 84}, {"hour": "10:00", "score": 91},
                {"hour": "12:00", "score": 62}, {"hour": "15:00", "score": 75},
                {"hour": "18:00", "score": 48}, {"hour": "20:00", "score": 31},
            ],
            "persona_summary": {
                "name": "Elena Rostova — VP Marketing",
                "goal": "Standardize attribution and cross-channel optimization across teams.",
                "objection": "Requires audit logs and human-in-the-loop approvals.",
            },
            "targeting_recommendations": [
                "Promote approval workflows, audit logs, and board-ready PDF reporting.",
                "Use LinkedIn thought-leadership paired with Email follow-up sequences.",
            ],
        },
    ]
    for ad in audience_defs:
        db.add(AudienceSegment(workspace_id=workspace.id, is_demo=True, **ad))

    # Competitors (clearly flagged as simulated demo benchmarks)
    competitor_defs = [
        {
            "name": "PulseMetric Studio",
            "industry": workspace.industry,
            "website": "https://example.com/pulsemetric",
            "social_presence": {"Instagram": "48K followers (demo)", "LinkedIn": "62K followers (demo)", "YouTube": "19K subs (demo)"},
            "posting_frequency": "5 posts/week",
            "engagement_rate": 3.4,
            "estimated_share_of_voice": 31.0,
            "content_strategy": "Heavy focus on weekly benchmark carousels and gated industry reports; limited short-form video.",
            "strengths": ["Strong SEO authority", "Consistent B2B LinkedIn cadence", "Broad template library"],
            "weaknesses": ["No multi-agent workflow transparency", "Slow onboarding UX", "Weak short-form video hooks"],
            "opportunities": ["Capture short-form discovery traffic", "Position around autonomous human-approved optimization"],
            "threats": ["Expanding enterprise sales team", "Aggressive annual discounting"],
            "ai_insights": "Simulated benchmark suggests PulseMetric leads in static LinkedIn authority but leaves short-form creative agility wide open.",
        },
        {
            "name": "AdVantage Flow",
            "industry": workspace.industry,
            "website": "https://example.com/advantageflow",
            "social_presence": {"Instagram": "74K followers (demo)", "LinkedIn": "28K followers (demo)", "YouTube": "41K subs (demo)"},
            "posting_frequency": "7 posts/week",
            "engagement_rate": 4.6,
            "estimated_share_of_voice": 26.0,
            "content_strategy": "Creator-led tutorials and fast Reel teardowns driving top-of-funnel awareness.",
            "strengths": ["High video engagement velocity", "Modern visual identity", "Active creator community"],
            "weaknesses": ["Thin executive reporting", "No unified strategy-to-calendar pipeline", "Surface-level KPI diagnostics"],
            "opportunities": ["Win mid-market buyers who outgrow lightweight creative tools"],
            "threats": ["Strong organic community referrals"],
            "ai_insights": "Simulated benchmark highlights video strength but weaker analytical rigor — emphasize MARKETMIND AI's KPI accuracy.",
        },
        {
            "name": "NovaReach Suite",
            "industry": workspace.industry,
            "website": "https://example.com/novareach",
            "social_presence": {"Instagram": "22K followers (demo)", "LinkedIn": "89K followers (demo)", "YouTube": "12K subs (demo)"},
            "posting_frequency": "3 posts/week",
            "engagement_rate": 2.1,
            "estimated_share_of_voice": 22.0,
            "content_strategy": "Enterprise webinar replays and executive case studies published bi-weekly.",
            "strengths": ["High enterprise trust", "Deep CRM reporting integrations"],
            "weaknesses": ["Rigid legacy UI", "Long sales cycle", "Low social engagement rate"],
            "opportunities": ["Offer faster self-serve setup and cleaner SaaS UX"],
            "threats": ["Multi-year enterprise lock-in contracts"],
            "ai_insights": "Simulated benchmark indicates strong enterprise positioning but sluggish agility for growth teams.",
        },
    ]
    for cd in competitor_defs:
        db.add(Competitor(workspace_id=workspace.id, is_demo=True, **cd))

    # Saved Marketing Strategy
    sample_inputs = {
        "business_name": workspace.business_name,
        "industry": workspace.industry,
        "product_name": f"{workspace.business_name} Growth Suite",
        "product_description": "End-to-end digital marketing workspace combining AI strategy, content creation, analytics, and multi-agent optimization.",
        "target_audience": "Growth marketers, founders, and B2B marketing directors",
        "target_location": "United States, UK & India",
        "marketing_objective": "Lead Generation & Conversions",
        "campaign_budget": 15000,
        "campaign_duration": "30 Days",
        "preferred_platforms": ["Search Ads", "Instagram", "LinkedIn", "Email"],
        "brand_tone": "Confident & Analytical",
        "content_language": "English",
        "competitor_info": "PulseMetric Studio, AdVantage Flow",
    }
    strat_out, strat_mode = generate_marketing_strategy(sample_inputs, None)
    db.add(MarketingStrategy(
        workspace_id=workspace.id,
        title=f"{workspace.business_name} – 30-Day Full-Funnel Growth Plan (Demo)",
        inputs=sample_inputs,
        output=strat_out,
        generation_mode=strat_mode,
        is_demo=True,
    ))

    # Sample Generated Content
    c1 = GeneratedContent(
        workspace_id=workspace.id,
        title="Instagram Reel – 3 KPI Mistakes Founders Make",
        content_type="Instagram Reel Scripts",
        platform="Instagram",
        product_service=workspace.business_name,
        target_audience="Startup Founders",
        brand_tone="Sharp & Helpful",
        language="English",
        objective="Engagement",
        keywords="ROAS, CPA, marketing analytics",
        body="HOOK (0–3s): \"Most teams stare at clicks while quietly losing ROAS.\"\n\nBODY:\n1. Separate brand search from cold prospecting.\n2. Track CPA alongside creative fatigue every 10 days.\n3. Let AI surface anomalies — then approve changes manually.\n\nCTA: Save this checklist for your next Monday review.",
        variations=["Alternative Hook: \"3 numbers that matter more than impressions.\""],
        hashtags=["#DigitalMarketing", "#ROAS", "#GrowthStrategy", "#MarketingAI"],
        status="Ready",
        generation_mode="local_engine",
        is_demo=True,
    )
    c2 = GeneratedContent(
        workspace_id=workspace.id,
        title="Search Ad Pack – Autonomous Marketing Intelligence",
        content_type="Google-Style Advertisement Copy",
        platform="Search Ads",
        product_service=workspace.business_name,
        target_audience="VP Marketing & Growth Leads",
        brand_tone="Confident & Analytical",
        language="English",
        objective="Conversions",
        keywords="AI marketing platform, campaign optimization, analytics",
        body="Headline 1: Turn Campaign Data Into Growth\nHeadline 2: AI Strategy & KPI Command Center\nHeadline 3: Human-Approved Budget Insights\nDescription 1: Plan strategy, generate ads, and optimize ROAS inside one workspace.\nDescription 2: Start exploring realistic analytics and 8 coordinated AI agents today.",
        variations=[],
        hashtags=[],
        status="Ready",
        generation_mode="local_engine",
        is_demo=True,
    )
    db.add_all([c1, c2])
    db.flush()

    # Content Calendar Events
    cal_defs = [
        ("Weekly KPI Breakdown Carousel", "Instagram", "Carousel", "Visual walkthrough comparing CTR, CPC, and ROAS.", -2, "10:00", "Draft", created_campaigns[1].id, c1.id),
        ("Q4 Search Copy A/B Launch", "Search Ads", "Ad Copy", "Deploy 3 responsive headline tests (local schedule only).", 0, "09:30", "Scheduled", created_campaigns[0].id, c2.id),
        ("Founder Reel: 3 KPI Mistakes", "Instagram", "Reel", "35-second vertical video script scheduled for peak window.", 1, "18:30", "Scheduled", created_campaigns[1].id, c1.id),
        ("Executive ABM Case Study Post", "LinkedIn", "Post", "Data-backed breakdown of human-in-the-loop AI optimization.", 3, "10:15", "Scheduled", created_campaigns[2].id, None),
        ("Trial Conversion Email Wave #2", "Email", "Email", "Highlight weekly optimization brief inside onboarding.", 4, "11:00", "Scheduled", created_campaigns[4].id, None),
        ("Competitor Benchmark Thread", "LinkedIn", "Carousel", "Summary of Q4 positioning gaps.", 6, "09:00", "Draft", created_campaigns[2].id, None),
        ("Product Walkthrough Snippet", "YouTube", "Video", "60-second Shorts cutdown of Analytics dashboard.", 8, "16:00", "Scheduled", created_campaigns[3].id, None),
        ("Mid-Month Strategy Check-In", "Email", "Newsletter", "Send executive summary PDF to internal stakeholders.", 11, "08:30", "Draft", None, None),
    ]
    for title, plat, ctype, desc, offset_d, hm, status, cid, cnt_id in cal_defs:
        dt_str = f"{(today + timedelta(days=offset_d)).isoformat()}T{hm}"
        db.add(CalendarEvent(
            workspace_id=workspace.id,
            campaign_id=cid,
            content_id=cnt_id,
            title=title,
            platform=plat,
            content_type=ctype,
            description=desc,
            scheduled_at=dt_str,
            status=status,
            is_demo=True,
        ))

    db.commit()

    # Optimization recommendations generated from actual seeded campaign data
    generate_recommendations_for_workspace(db, workspace.id, replace_pending=True)

    # Sample Agent Run
    run = AgentRun(
        workspace_id=workspace.id,
        user_request="Audit active Q4 campaigns and recommend a safer ROAS reallocation plan.",
        objective="Performance Audit & Optimization",
        status="Completed",
        selected_agents=["orchestrator", "research", "strategy", "audience", "content", "analytics", "prediction", "optimization"],
        generation_mode="local_engine",
        final_output={
            "executive_summary": "Initial demo audit completed across 8 coordinated agents. Review Optimization Engine for pending human-approved actions.",
        },
        completed_at=datetime.now(timezone.utc),
    )
    db.add(run)
    db.flush()
    for idx, (k, nm, msg) in enumerate([
        ("orchestrator", "Master Orchestrator Agent", "Routed Q4 audit request across 7 specialist agents."),
        ("research", "Research Agent", "Reviewed 3 simulated competitor benchmarks and market gaps."),
        ("strategy", "Strategy Agent", "Confirmed full-funnel allocation across Search, Instagram, LinkedIn & Email."),
        ("audience", "Audience Agent", "Scored 3 estimated audience segments by conversion propensity."),
        ("content", "Content Agent", "Prepared fresh ad hook variations targeting top segment."),
        ("analytics", "Analytics Agent", "Aggregated 30-day simulated KPIs across 6 active/completed campaigns."),
        ("prediction", "Prediction Agent", "Projected directional 30-day conversion range with uncertainty note."),
        ("optimization", "Optimization Agent", "Surfaced human-review recommendations with zero auto-spend edits."),
    ], start=1):
        db.add(AgentTask(
            run_id=run.id, agent_key=k, agent_name=nm, sequence_order=idx,
            status="Completed", progress=100, current_task=msg,
            output_data={"summary": msg}, completed_at=datetime.now(timezone.utc),
        ))
        db.add(AgentLog(run_id=run.id, agent_key=k, level="SUCCESS", message=msg))

    # Notifications
    db.add_all([
        Notification(
            workspace_id=workspace.id,
            category="System",
            title="Simulated Demo Dataset Loaded",
            message="Explore realistic demo campaigns, audiences, competitors, and calendar items. You can clear demo data anytime in Settings.",
        ),
        Notification(
            workspace_id=workspace.id,
            category="AI",
            title="Pending Optimization Recommendations Ready",
            message="Review data-backed budget and creative recommendations inside the AI Optimization Engine.",
        ),
    ])

    workspace.has_demo_data = True
    db.commit()


def clear_workspace_demo_data(db: Session, workspace_id: int, mark_flag: bool = True):
    db.query(CampaignMetric).filter(CampaignMetric.workspace_id == workspace_id, CampaignMetric.is_demo == True).delete()
    db.query(CalendarEvent).filter(CalendarEvent.workspace_id == workspace_id, CalendarEvent.is_demo == True).delete()
    db.query(Campaign).filter(Campaign.workspace_id == workspace_id, Campaign.is_demo == True).delete()
    db.query(AudienceSegment).filter(AudienceSegment.workspace_id == workspace_id, AudienceSegment.is_demo == True).delete()
    db.query(Competitor).filter(Competitor.workspace_id == workspace_id, Competitor.is_demo == True).delete()
    db.query(MarketingStrategy).filter(MarketingStrategy.workspace_id == workspace_id, MarketingStrategy.is_demo == True).delete()
    db.query(GeneratedContent).filter(GeneratedContent.workspace_id == workspace_id, GeneratedContent.is_demo == True).delete()
    db.query(AIRecommendation).filter(AIRecommendation.workspace_id == workspace_id, AIRecommendation.is_demo == True).delete()
    db.query(Report).filter(Report.workspace_id == workspace_id, Report.is_demo == True).delete()
    if mark_flag:
        ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
        if ws:
            ws.has_demo_data = False
    db.commit()


def ensure_default_demo_account(db: Session):
    email = "demo@marketmind.ai"
    existing = db.query(User).filter(User.email == email).first()
    if existing:
        return existing
    user = User(
        full_name="Alex Morgan",
        email=email,
        password_hash=hash_password("MarketMind2026!"),
        company_name="Aether Cloud Labs",
        job_title="VP of Digital Marketing",
        role="Admin",
    )
    db.add(user)
    db.flush()

    ws = Workspace(
        owner_id=user.id,
        name="Aether Cloud Labs — HQ",
        business_name="Aether Cloud Labs",
        industry="SaaS & Technology",
        description="B2B workflow intelligence platform helping mid-market teams automate operations and analytics.",
        website="https://aethercloud.example.com",
        currency="USD",
        timezone="UTC",
        plan="Growth Pro",
    )
    db.add(ws)
    db.flush()

    ws_settings = WorkspaceSetting(workspace_id=ws.id, ai_provider="none")
    db.add(ws_settings)
    db.add(TeamMember(
        workspace_id=ws.id,
        name="Alex Morgan",
        email=email,
        role="Admin",
        permissions=["all"],
        status="Active",
    ))
    db.add(TeamMember(
        workspace_id=ws.id,
        name="Priya Nair",
        email="priya@aethercloud.example.com",
        role="Marketer",
        permissions=["view_analytics", "edit_campaigns", "generate_content"],
        status="Active",
    ))
    db.commit()

    seed_workspace_demo_data(db, ws)
    return user
