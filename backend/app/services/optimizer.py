from sqlalchemy.orm import Session
from app.models import AIRecommendation, Campaign, Notification
from app.services.analytics import aggregate_analytics


def generate_recommendations_for_workspace(db: Session, workspace_id: int, replace_pending: bool = True) -> list[AIRecommendation]:
    data = aggregate_analytics(db, workspace_id)
    campaigns = data["campaigns"]
    kpis = data["kpis"]
    has_demo = data["has_demo_data"]

    if replace_pending:
        db.query(AIRecommendation).filter(
            AIRecommendation.workspace_id == workspace_id,
            AIRecommendation.status == "Pending",
        ).delete()

    recs: list[AIRecommendation] = []
    if not campaigns:
        return recs

    scored = [c for c in campaigns if c["metrics"]["impressions"] > 0]
    if not scored:
        rec = AIRecommendation(
            workspace_id=workspace_id,
            category="Setup & Tracking",
            title="Launch active campaign tracking to unlock performance optimization",
            problem_identified="No campaign impressions or conversion metrics are recorded yet.",
            evidence=f"Found {len(campaigns)} campaign(s) with 0 recorded impressions.",
            suggested_improvement="Activate your draft campaigns and log daily performance metrics (or load simulated demo metrics) to generate data-backed optimizations.",
            expected_impact="Enables automated CPA, CTR, and ROAS anomaly detection.",
            confidence_level="High (90%)",
            priority="High",
            status="Pending",
            is_demo=has_demo,
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
        return [rec]

    avg_roas = kpis["roas"]
    avg_ctr = kpis["ctr"]
    avg_cpa = kpis["cpa"]

    def _confidence_for(camp_dict: dict) -> str:
        m = camp_dict["metrics"]
        if m["impressions"] >= 5000 and m["clicks"] >= 100:
            return "High (85%)" if not camp_dict.get("is_demo") else "Moderate (75% · Demo)"
        if m["impressions"] >= 500 and m["clicks"] >= 15:
            return "Medium (70%)"
        return "Low (45% · Small sample)"

    # 1. Underperforming campaign detection
    underperformers = [c for c in scored if c["metrics"]["roas"] < max(avg_roas * 0.78, 1.8)]
    if underperformers:
        worst = sorted(underperformers, key=lambda x: x["metrics"]["roas"])[0]
        recs.append(AIRecommendation(
            workspace_id=workspace_id,
            campaign_id=worst["id"],
            category="Underperforming Campaign",
            title=f"Reassess creative and targeting on '{worst['name']}'",
            problem_identified=f"ROAS ({worst['metrics']['roas']}x) trails the workspace average ({avg_roas}x) with CPA at ${worst['metrics']['cpa']:.2f}.",
            evidence=f"{worst['platform']} recorded {worst['metrics']['clicks']:,} clicks, {worst['metrics']['conversions']} conversions on ${worst['metrics']['spend']:,.2f} spend (CTR {worst['metrics']['ctr']}%).",
            suggested_improvement=f"Test 2 fresh hook variations, tighten audience exclusions on {worst['platform']}, and shift 15–20% of daily budget until CPA returns near ${avg_cpa:.2f}.",
            expected_impact="Estimated +15% to +25% efficiency recovery (requires manual approval; no auto-spend changes made).",
            confidence_level=_confidence_for(worst),
            priority="High",
            status="Pending",
            is_demo=has_demo,
        ))

    # 2. Best-performing campaign scaling
    best = sorted(scored, key=lambda x: (x["metrics"]["roas"], x["metrics"]["conversions"]), reverse=True)[0]
    recs.append(AIRecommendation(
        workspace_id=workspace_id,
        campaign_id=best["id"],
        category="Budget Allocation",
        title=f"Scale winning spend toward '{best['name']}'",
        problem_identified=f"Top-converting campaign captures {best['metrics']['roas']}x ROAS but has {max(0, round(100 - best['budget_utilization'], 1))}% remaining budget capacity.",
        evidence=f"{best['platform']} generated ${best['metrics']['revenue']:,.2f} revenue from ${best['metrics']['spend']:,.2f} spend ({best['metrics']['conversions']} conversions, {best['metrics']['conversion_rate']}% CVR).",
        suggested_improvement="Consider a controlled +15% budget test on the highest-converting ad groups while monitoring marginal CPA closely.",
        expected_impact="Potential +10% to +18% incremental conversions if marginal efficiency holds.",
        confidence_level=_confidence_for(best),
        priority="High",
        status="Pending",
        is_demo=has_demo,
    ))

    # 3. Low CTR creative improvement
    low_ctr = [c for c in scored if c["metrics"]["ctr"] < 2.0]
    if low_ctr:
        target = sorted(low_ctr, key=lambda x: x["metrics"]["ctr"])[0]
        recs.append(AIRecommendation(
            workspace_id=workspace_id,
            campaign_id=target["id"],
            category="Ad Copy & Creative",
            title=f"Refresh ad headline & hook for '{target['name']}'",
            problem_identified=f"Click-through rate ({target['metrics']['ctr']}%) sits below the healthy 2.0% benchmark (workspace avg: {avg_ctr}%).",
            evidence=f"Impressions: {target['metrics']['impressions']:,} yielded only {target['metrics']['clicks']:,} clicks.",
            suggested_improvement="Run an A/B test comparing a quantified outcome headline against a pain-point question headline using AI Content Studio.",
            expected_impact="Potential +0.4% to +0.9% CTR lift and lower effective CPC.",
            confidence_level=_confidence_for(target),
            priority="Medium",
            status="Pending",
            is_demo=has_demo,
        ))

    # 4. Audience targeting optimization
    recs.append(AIRecommendation(
        workspace_id=workspace_id,
        campaign_id=best["id"],
        category="Audience Targeting",
        title="Separate high-intent retargeting from cold discovery pools",
        problem_identified="Blending warm engagers with broad audiences masks true prospecting CPA.",
        evidence=f"Blended workspace conversion rate is {kpis['conversion_rate']}% across {kpis['clicks']:,} clicks.",
        suggested_improvement="Split 7-day site visitors and 30-day video engagers into a dedicated retargeting ad set with proof-heavy creative and capped frequency.",
        expected_impact="Cleaner attribution and typically 12–22% lower CPA on retargeting.",
        confidence_level="Medium (72%)",
        priority="Medium",
        status="Pending",
        is_demo=has_demo,
    ))

    # 5. Posting time & cadence recommendation
    recs.append(AIRecommendation(
        workspace_id=workspace_id,
        category="Posting Time Optimization",
        title="Concentrate social publishing in peak engagement windows",
        problem_identified="Evenly distributed scheduling can under-index high-intent browsing hours.",
        evidence=f"Current blended engagement rate stands at {kpis['engagement_rate']}% across active channels.",
        suggested_improvement="Cluster priority posts around Tue–Thu 09:00–11:30 and 18:00–20:30 local audience time; validate via 2-week calendar test.",
        expected_impact="Projected +8% to +15% organic and early-velocity engagement lift.",
        confidence_level="Medium (60%)",
        priority="Low",
        status="Pending",
        is_demo=has_demo,
    ))

    # 6. Conversion funnel & landing page optimization
    if kpis["conversion_rate"] < 4.5:
        recs.append(AIRecommendation(
            workspace_id=workspace_id,
            category="Conversion Optimization",
            title="Reduce landing page friction to lift conversion rate",
            problem_identified=f"Click-to-conversion rate ({kpis['conversion_rate']}%) shows drop-off between ad click and final action.",
            evidence=f"{kpis['clicks']:,} clicks generated {kpis['conversions']:,} conversions (CPA ${kpis['cpa']:.2f}).",
            suggested_improvement="Match headline copy 1:1 with top-performing ads, shorten form fields to essentials, and place social proof above the fold.",
            expected_impact="Lifting CVR by +0.8 pts can save significant CPA across existing click volume.",
            confidence_level="Medium (74%)",
            priority="Medium",
            status="Pending",
            is_demo=has_demo,
        ))

    # 7. A/B testing recommendation
    recs.append(AIRecommendation(
        workspace_id=workspace_id,
        category="A/B Testing",
        title="Establish a structured weekly CTA & creative split test",
        problem_identified="Relying on a single static ad message increases creative fatigue risk over 30-day cycles.",
        evidence=f"Workspace currently tracks {len(scored)} active/historical campaign(s) with total spend of ${kpis['spend']:,.2f}.",
        suggested_improvement="Test direct value CTAs ('Start Free Trial') vs. low-commitment CTAs ('See How It Works') across equal impression budgets for 7 days.",
        expected_impact="Continuous creative learning loop protecting ROI over time.",
        confidence_level="High (80%)",
        priority="Low",
        status="Pending",
        is_demo=has_demo,
    ))

    for r in recs:
        db.add(r)
    db.add(Notification(
        workspace_id=workspace_id,
        category="AI",
        title="Optimization Engine refreshed recommendations",
        message=f"Generated {len(recs)} data-backed recommendations for human review. No budgets were modified automatically.",
    ))
    db.commit()
    for r in recs:
        db.refresh(r)
    return recs
