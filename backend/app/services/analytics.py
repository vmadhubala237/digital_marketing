from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from sqlalchemy.orm import Session
from app.models import Campaign, CampaignMetric


def safe_div(num: float, den: float, mult: float = 1.0, digits: int = 2) -> float:
    if not den or den == 0:
        return 0.0
    return round((num / den) * mult, digits)


def compute_kpis_from_totals(
    impressions: int,
    reach: int,
    clicks: int,
    engagements: int,
    conversions: int,
    spend: float,
    revenue: float,
) -> dict[str, Any]:
    return {
        "impressions": int(impressions),
        "reach": int(reach),
        "clicks": int(clicks),
        "engagements": int(engagements),
        "conversions": int(conversions),
        "spend": round(spend, 2),
        "revenue": round(revenue, 2),
        "engagement_rate": safe_div(engagements, max(reach, impressions) if reach == 0 else reach, 100.0, 2),
        "ctr": safe_div(clicks, impressions, 100.0, 2),
        "cpc": safe_div(spend, clicks, 1.0, 2),
        "cpm": safe_div(spend, impressions, 1000.0, 2),
        "cpa": safe_div(spend, conversions, 1.0, 2),
        "conversion_rate": safe_div(conversions, clicks, 100.0, 2),
        "roas": safe_div(revenue, spend, 1.0, 2),
        "roi": safe_div(revenue - spend, spend, 100.0, 2),
    }


def compute_health_score(kpis: dict[str, Any], budget_util: float, status: str) -> dict[str, Any]:
    if status == "Draft":
        return {"score": 0, "label": "Draft", "color": "slate"}
    if kpis["impressions"] == 0:
        return {"score": 50, "label": "Awaiting Data", "color": "slate"}
    score = 50
    if kpis["ctr"] >= 2.5:
        score += 18
    elif kpis["ctr"] >= 1.5:
        score += 10
    elif kpis["ctr"] < 0.9:
        score -= 12

    if kpis["roas"] >= 3.5:
        score += 22
    elif kpis["roas"] >= 2.2:
        score += 12
    elif kpis["roas"] < 1.2:
        score -= 18

    if kpis["conversion_rate"] >= 4.0:
        score += 10
    elif kpis["conversion_rate"] < 1.5:
        score -= 8

    if budget_util > 98:
        score -= 5
    score = max(10, min(99, score))
    if score >= 80:
        label, color = "Excellent", "teal"
    elif score >= 62:
        label, color = "Healthy", "emerald"
    elif score >= 45:
        label, color = "Needs Review", "amber"
    else:
        label, color = "At Risk", "rose"
    return {"score": score, "label": label, "color": color}


def filter_campaigns_and_metrics(
    db: Session,
    workspace_id: int,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    platform: Optional[str] = None,
    campaign_id: Optional[int] = None,
    campaign_ids_in: Optional[list[int]] = None,
):
    c_query = db.query(Campaign).filter(Campaign.workspace_id == workspace_id)
    if platform and platform.lower() != "all":
        c_query = c_query.filter(Campaign.platform == platform)
    if campaign_id:
        c_query = c_query.filter(Campaign.id == campaign_id)
    if campaign_ids_in:
        c_query = c_query.filter(Campaign.id.in_(campaign_ids_in))
    campaigns = c_query.order_by(Campaign.id.desc()).all()
    campaign_ids = [c.id for c in campaigns]

    if not campaign_ids:
        return [], []

    m_query = db.query(CampaignMetric).filter(
        CampaignMetric.workspace_id == workspace_id,
        CampaignMetric.campaign_id.in_(campaign_ids),
    )
    if date_from:
        m_query = m_query.filter(CampaignMetric.date >= date_from)
    if date_to:
        m_query = m_query.filter(CampaignMetric.date <= date_to)
    metrics = m_query.order_by(CampaignMetric.date.asc()).all()
    return campaigns, metrics


def serialize_campaign_with_metrics(campaign: Campaign, metrics: list[CampaignMetric]) -> dict[str, Any]:
    imp = sum(m.impressions for m in metrics)
    reach = sum(m.reach for m in metrics)
    clicks = sum(m.clicks for m in metrics)
    eng = sum(m.engagements for m in metrics)
    conv = sum(m.conversions for m in metrics)
    spend = sum(m.spend for m in metrics)
    rev = sum(m.revenue for m in metrics)
    kpis = compute_kpis_from_totals(imp, reach, clicks, eng, conv, spend, rev)
    budget_util = safe_div(spend, campaign.budget, 100.0, 1) if campaign.budget > 0 else 0.0
    health = compute_health_score(kpis, budget_util, campaign.status)
    return {
        "id": campaign.id,
        "workspace_id": campaign.workspace_id,
        "name": campaign.name,
        "description": campaign.description,
        "objective": campaign.objective,
        "campaign_type": campaign.campaign_type,
        "platform": campaign.platform,
        "target_audience": campaign.target_audience,
        "target_location": campaign.target_location,
        "budget": round(campaign.budget, 2),
        "daily_budget": round(campaign.daily_budget, 2),
        "start_date": campaign.start_date,
        "end_date": campaign.end_date,
        "status": campaign.status,
        "ad_headline": campaign.ad_headline,
        "ad_content": campaign.ad_content,
        "call_to_action": campaign.call_to_action,
        "is_demo": campaign.is_demo,
        "created_at": campaign.created_at.isoformat() if campaign.created_at else None,
        "updated_at": campaign.updated_at.isoformat() if campaign.updated_at else None,
        "budget_utilization": min(budget_util, 999.0),
        "health": health,
        "metrics": kpis,
    }


def aggregate_analytics(
    db: Session,
    workspace_id: int,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    platform: Optional[str] = None,
    campaign_id: Optional[int] = None,
    campaign_ids_in: Optional[list[int]] = None,
) -> dict[str, Any]:
    campaigns, metrics = filter_campaigns_and_metrics(
        db, workspace_id, date_from, date_to, platform, campaign_id, campaign_ids_in
    )
    metrics_by_campaign = defaultdict(list)
    daily_buckets: dict[str, dict[str, float]] = defaultdict(
        lambda: {"impressions": 0, "reach": 0, "clicks": 0, "engagements": 0, "conversions": 0, "spend": 0.0, "revenue": 0.0}
    )
    platform_buckets: dict[str, dict[str, float]] = defaultdict(
        lambda: {"impressions": 0, "reach": 0, "clicks": 0, "engagements": 0, "conversions": 0, "spend": 0.0, "revenue": 0.0, "campaigns": 0, "budget": 0.0}
    )
    campaign_map = {c.id: c for c in campaigns}

    for c in campaigns:
        platform_buckets[c.platform]["campaigns"] += 1
        platform_buckets[c.platform]["budget"] += c.budget

    for m in metrics:
        metrics_by_campaign[m.campaign_id].append(m)
        d = daily_buckets[m.date]
        d["impressions"] += m.impressions
        d["reach"] += m.reach
        d["clicks"] += m.clicks
        d["engagements"] += m.engagements
        d["conversions"] += m.conversions
        d["spend"] += m.spend
        d["revenue"] += m.revenue

        camp = campaign_map.get(m.campaign_id)
        if camp:
            p = platform_buckets[camp.platform]
            p["impressions"] += m.impressions
            p["reach"] += m.reach
            p["clicks"] += m.clicks
            p["engagements"] += m.engagements
            p["conversions"] += m.conversions
            p["spend"] += m.spend
            p["revenue"] += m.revenue

    total_imp = sum(m.impressions for m in metrics)
    total_reach = sum(m.reach for m in metrics)
    total_clicks = sum(m.clicks for m in metrics)
    total_eng = sum(m.engagements for m in metrics)
    total_conv = sum(m.conversions for m in metrics)
    total_spend = sum(m.spend for m in metrics)
    total_rev = sum(m.revenue for m in metrics)
    total_budget = sum(c.budget for c in campaigns)

    kpis = compute_kpis_from_totals(
        total_imp, total_reach, total_clicks, total_eng, total_conv, total_spend, total_rev
    )
    kpis["total_campaigns"] = len(campaigns)
    kpis["active_campaigns"] = sum(1 for c in campaigns if c.status == "Active")
    kpis["paused_campaigns"] = sum(1 for c in campaigns if c.status == "Paused")
    kpis["draft_campaigns"] = sum(1 for c in campaigns if c.status == "Draft")
    kpis["completed_campaigns"] = sum(1 for c in campaigns if c.status == "Completed")
    kpis["total_budget"] = round(total_budget, 2)
    kpis["budget_utilization"] = safe_div(total_spend, total_budget, 100.0, 1)

    timeseries = []
    for dt in sorted(daily_buckets.keys()):
        b = daily_buckets[dt]
        day_kpi = compute_kpis_from_totals(
            int(b["impressions"]), int(b["reach"]), int(b["clicks"]),
            int(b["engagements"]), int(b["conversions"]), b["spend"], b["revenue"]
        )
        timeseries.append({"date": dt, **day_kpi})

    platform_breakdown = []
    for plat, b in sorted(platform_buckets.items(), key=lambda x: x[1]["revenue"], reverse=True):
        pk = compute_kpis_from_totals(
            int(b["impressions"]), int(b["reach"]), int(b["clicks"]),
            int(b["engagements"]), int(b["conversions"]), b["spend"], b["revenue"]
        )
        platform_breakdown.append({
            "platform": plat,
            "campaigns": int(b["campaigns"]),
            "budget": round(b["budget"], 2),
            "budget_utilization": safe_div(b["spend"], b["budget"], 100.0, 1),
            **pk,
        })

    campaign_summaries = [
        serialize_campaign_with_metrics(c, metrics_by_campaign.get(c.id, []))
        for c in campaigns
    ]
    top_campaigns = sorted(
        campaign_summaries,
        key=lambda x: (x["metrics"]["roas"], x["metrics"]["conversions"]),
        reverse=True,
    )

    funnel = [
        {"stage": "Impressions", "value": total_imp, "rate": 100.0},
        {"stage": "Reach", "value": total_reach, "rate": safe_div(total_reach, total_imp, 100.0, 1)},
        {"stage": "Engagements", "value": total_eng, "rate": safe_div(total_eng, total_reach or total_imp, 100.0, 1)},
        {"stage": "Clicks", "value": total_clicks, "rate": safe_div(total_clicks, total_imp, 100.0, 2)},
        {"stage": "Conversions", "value": total_conv, "rate": safe_div(total_conv, total_clicks, 100.0, 2)},
    ]

    has_demo = any(c.is_demo for c in campaigns) or any(m.is_demo for m in metrics)
    has_real = any(not c.is_demo for c in campaigns) or any(not m.is_demo for m in metrics)
    if has_demo and has_real:
        data_origin = "mixed"
    elif has_demo:
        data_origin = "simulated_demo"
    else:
        data_origin = "workspace_data"

    # Directional 30-day forecast grounded in recent observed series
    recent = timeseries[-7:] if timeseries else []
    avg_daily_conv = (sum(r["conversions"] for r in recent) / len(recent)) if recent else 0.0
    avg_daily_spend = (sum(r["spend"] for r in recent) / len(recent)) if recent else 0.0
    avg_daily_rev = (sum(r["revenue"] for r in recent) / len(recent)) if recent else 0.0
    forecast = {
        "horizon_days": 30,
        "projected_conversions": int(round(avg_daily_conv * 30)),
        "projected_spend": round(avg_daily_spend * 30, 2),
        "projected_revenue": round(avg_daily_rev * 30, 2),
        "projected_roas": safe_div(avg_daily_rev, avg_daily_spend, 1.0, 2),
        "confidence": "Moderate" if len(recent) >= 7 and kpis["clicks"] >= 50 else "Low (limited history)",
        "methodology": "30-day linear projection from latest observed daily averages (directional estimate only).",
    }

    return {
        "kpis": kpis,
        "timeseries": timeseries,
        "platform_breakdown": platform_breakdown,
        "campaigns": campaign_summaries,
        "top_campaigns": top_campaigns[:6],
        "funnel": funnel,
        "has_demo_data": has_demo,
        "data_origin": data_origin,
        "forecast_30d": forecast,
        "kpi_notes": {
            "roas_vs_roi": "ROAS = Revenue / Spend (gross revenue multiplier, e.g. 3.0x); ROI = ((Revenue - Spend) / Spend) * 100% (net return percentage, e.g. 200%).",
        },
    }


def generate_simulated_series_for_campaign(
    campaign: Campaign,
    days: int = 30,
    is_demo: bool = True,
) -> list[CampaignMetric]:
    import hashlib
    seed_val = int(hashlib.md5(f"{campaign.name}-{campaign.platform}".encode()).hexdigest()[:8], 16)
    end_dt = datetime.now(timezone.utc).date()
    try:
        parsed_end = datetime.strptime(campaign.end_date, "%Y-%m-%d").date()
        if parsed_end < end_dt:
            end_dt = parsed_end
    except Exception:
        pass

    base_daily = max(campaign.daily_budget, campaign.budget / max(days, 1), 15.0)
    plat_mult = {
        "Search Ads": (0.85, 0.044, 0.068, 4.1),
        "Instagram": (1.35, 0.024, 0.038, 3.2),
        "Facebook": (1.2, 0.021, 0.034, 2.7),
        "YouTube": (1.55, 0.017, 0.028, 2.4),
        "LinkedIn": (0.65, 0.019, 0.052, 3.8),
        "TikTok": (1.7, 0.028, 0.032, 2.9),
        "Email": (0.5, 0.062, 0.088, 5.4),
    }.get(campaign.platform, (1.0, 0.022, 0.035, 2.8))

    imp_factor, base_ctr, base_cvr, base_roas = plat_mult
    if campaign.status == "Draft":
        return []

    rows = []
    for i in range(days):
        dt = end_dt - timedelta(days=days - 1 - i)
        wave = 0.82 + (((seed_val + i * 17) % 39) / 100.0)
        trend = 1.0 + (i / max(days, 1)) * 0.16
        spend = round(base_daily * (0.72 if campaign.status == "Paused" and i > days - 6 else 1.0) * wave, 2)
        cpm_eff = 10.5 / imp_factor
        impressions = max(120, int((spend / cpm_eff) * 1000))
        reach = int(impressions * (0.68 + ((seed_val + i) % 14) / 100.0))
        clicks = max(5, int(impressions * base_ctr * (0.85 + ((i * 11 + seed_val) % 30) / 100.0) * trend))
        engagements = max(clicks, int(reach * (base_ctr * 2.4) * (0.8 + ((i * 7) % 35) / 100.0)))
        conversions = max(0, int(round(clicks * base_cvr * (0.78 + ((i * 13 + seed_val) % 42) / 100.0) * trend)))
        revenue = round(conversions * (spend * base_roas / max(conversions, 1)) * (0.88 + ((i * 5) % 24) / 100.0), 2) if conversions > 0 else 0.0
        rows.append(
            CampaignMetric(
                campaign_id=campaign.id,
                workspace_id=campaign.workspace_id,
                date=dt.isoformat(),
                impressions=impressions,
                reach=reach,
                clicks=clicks,
                engagements=engagements,
                conversions=conversions,
                spend=spend,
                revenue=revenue,
                is_demo=is_demo,
            )
        )
    return rows
