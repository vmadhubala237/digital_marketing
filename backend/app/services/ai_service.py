import json
import re
from typing import Any, Optional
import httpx
from app.config import settings
from app.models import WorkspaceSetting


def get_effective_ai_config(ws_settings: Optional[WorkspaceSetting]) -> dict[str, str]:
    if ws_settings and ws_settings.ai_provider and ws_settings.ai_provider != "none":
        provider = ws_settings.ai_provider.lower()
        api_key = ws_settings.ai_api_key or ""
        model = ws_settings.ai_model or ""
        base_url = ws_settings.ai_base_url or ""
        if api_key:
            return {
                "provider": provider,
                "api_key": api_key,
                "model": model or ("gpt-4o-mini" if provider == "openai" else "gemini-2.0-flash"),
                "base_url": base_url,
            }
    # Fallback to environment config
    env_p = settings.AI_PROVIDER.lower()
    if env_p == "openai" and settings.OPENAI_API_KEY:
        return {"provider": "openai", "api_key": settings.OPENAI_API_KEY, "model": settings.OPENAI_MODEL, "base_url": ""}
    if env_p == "gemini" and settings.GEMINI_API_KEY:
        return {"provider": "gemini", "api_key": settings.GEMINI_API_KEY, "model": settings.GEMINI_MODEL, "base_url": ""}
    if env_p == "openai_compatible" and settings.OPENAI_COMPATIBLE_API_KEY and settings.OPENAI_COMPATIBLE_BASE_URL:
        return {
            "provider": "openai_compatible",
            "api_key": settings.OPENAI_COMPATIBLE_API_KEY,
            "model": settings.OPENAI_COMPATIBLE_MODEL or "gpt-4o-mini",
            "base_url": settings.OPENAI_COMPATIBLE_BASE_URL,
        }
    return {"provider": "none", "api_key": "", "model": "", "base_url": ""}


def call_external_llm(config: dict[str, str], system_prompt: str, user_prompt: str, expect_json: bool = False) -> Optional[str]:
    provider = config.get("provider", "none")
    api_key = config.get("api_key", "")
    model = config.get("model", "")
    if provider == "none" or not api_key:
        return None

    try:
        with httpx.Client(timeout=40.0) as client:
            if provider in ("openai", "openai_compatible"):
                base = config.get("base_url", "").rstrip("/") or "https://api.openai.com/v1"
                url = f"{base}/chat/completions"
                payload: dict[str, Any] = {
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": 0.7,
                }
                if expect_json and provider == "openai":
                    payload["response_format"] = {"type": "json_object"}
                resp = client.post(
                    url,
                    headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                    json=payload,
                )
                resp.raise_for_status()
                return resp.json()["choices"][0]["message"]["content"]

            if provider == "gemini":
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
                payload = {
                    "systemInstruction": {"parts": [{"text": system_prompt}]},
                    "contents": [{"parts": [{"text": user_prompt}]}],
                    "generationConfig": {"temperature": 0.7},
                }
                if expect_json:
                    payload["generationConfig"]["responseMimeType"] = "application/json"
                resp = client.post(url, json=payload)
                resp.raise_for_status()
                return resp.json()["candidates"][0]["content"]["parts"][0]["text"]
    except Exception:
        return None
    return None


def _extract_json(text: str) -> Optional[dict[str, Any]]:
    try:
        return json.loads(text)
    except Exception:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except Exception:
                return None
    return None


def _keyword_list(keywords: str, product: str) -> list[str]:
    items = [k.strip() for k in re.split(r"[,;\n]+", keywords or "") if k.strip()]
    if not items:
        words = [w for w in re.findall(r"[A-Za-z0-9]+", product) if len(w) > 3]
        items = words[:4] or ["growth", "marketing", "results"]
    return items


# ------------------------------------------------------------
# 1. MARKETING STRATEGY GENERATOR (14 required sections)
# ------------------------------------------------------------
def generate_marketing_strategy(inputs: dict[str, Any], ws_settings: Optional[WorkspaceSetting]) -> tuple[dict[str, Any], str]:
    cfg = get_effective_ai_config(ws_settings)
    if cfg["provider"] != "none":
        system = (
            "You are MARKETMIND AI's senior marketing strategist. Return ONLY valid JSON with these exact keys: "
            "market_research_summary (string), target_audience_profile (object with demographics, pain_points array, motivations array, decision_triggers array), "
            "customer_personas (array of 2-3 objects with name, role, age, goals, challenges, channels), "
            "marketing_objectives (array of strings), marketing_strategy (string), campaign_objectives (array of objects with objective, kpi, target), "
            "content_pillars (array of objects with pillar, angle, formats array, share_pct number), "
            "marketing_funnel (array of 4 objects: stage, tactic, content_type, conversion_goal), "
            "platform_recommendations (array of objects: platform, role, format_focus, priority, rationale), "
            "budget_allocation (array of objects: platform, percentage number, amount number, rationale), "
            "advertising_strategy (object with bidding_approach, creative_angles array, retargeting_plan, testing_cadence), "
            "expected_kpi_targets (object with impressions, reach, ctr_pct, cpc, conversions, cpa, estimated_roas, uncertainty_note), "
            "campaign_timeline (array of objects: phase, window, focus, deliverables array), "
            "actionable_recommendations (array of strings)."
        )
        raw = call_external_llm(cfg, system, json.dumps(inputs), expect_json=True)
        parsed = _extract_json(raw) if raw else None
        if parsed and "market_research_summary" in parsed:
            return parsed, f"live_llm:{cfg['provider']}"

    # Deterministic, input-driven Local Intelligence Engine
    biz = inputs.get("business_name", "Your Brand")
    industry = inputs.get("industry", "Digital Business")
    product = inputs.get("product_name", "Core Offering")
    desc = inputs.get("product_description", "")
    audience = inputs.get("target_audience", "Growth-focused customers")
    location = inputs.get("target_location", "Global")
    objective = inputs.get("marketing_objective", "Lead Generation & Conversions")
    budget = float(inputs.get("campaign_budget", 5000) or 5000)
    duration = inputs.get("campaign_duration", "30 Days")
    platforms = inputs.get("preferred_platforms") or ["Instagram", "Search Ads", "LinkedIn"]
    tone = inputs.get("brand_tone", "Confident & Analytical")
    language = inputs.get("content_language", "English")
    competitors = inputs.get("competitor_info", "").strip()

    # Budget weights based on objective & platforms
    weight_map = {
        "Search Ads": 32 if "lead" in objective.lower() or "convers" in objective.lower() else 20,
        "Instagram": 28 if "aware" in objective.lower() or "engage" in objective.lower() else 22,
        "LinkedIn": 28 if "b2b" in audience.lower() or "saas" in industry.lower() or "exec" in audience.lower() else 18,
        "YouTube": 22,
        "Facebook": 20,
        "TikTok": 24,
        "Email": 10,
    }
    raw_weights = [weight_map.get(p, 18) for p in platforms]
    w_sum = sum(raw_weights) or 1
    alloc = []
    running_pct = 0
    for idx, p in enumerate(platforms):
        pct = round((raw_weights[idx] / w_sum) * 100)
        if idx == len(platforms) - 1:
            pct = max(1, 100 - running_pct)
        else:
            running_pct += pct
        alloc.append({
            "platform": p,
            "percentage": pct,
            "amount": round(budget * pct / 100.0, 2),
            "rationale": (
                f"Allocated {pct}% to {p} to capture {audience} intent for {product} in {location}, "
                f"prioritizing {objective.lower()} efficiency."
            ),
        })

    # Conservative modeling (clearly marked as estimated)
    est_cpm = 11.5 if "LinkedIn" in platforms else 8.8
    est_imp = int((budget / est_cpm) * 1000)
    est_reach = int(est_imp * 0.71)
    est_ctr = 2.65 if "Search Ads" in platforms else 2.15
    est_clicks = int(est_imp * est_ctr / 100.0)
    est_cpc = round(budget / max(est_clicks, 1), 2)
    est_cvr = 3.8 if "Search Ads" in platforms else 2.9
    est_conv = max(1, int(est_clicks * est_cvr / 100.0))
    est_cpa = round(budget / max(est_conv, 1), 2)
    est_roas = round(3.1 if "b2b" in industry.lower() or "saas" in industry.lower() else 2.8, 2)

    comp_note = (
        f" Relative to competitors mentioned ({competitors}), {biz} should differentiate around transparent value proof, "
        f"faster onboarding, and a {tone.lower()} voice."
        if competitors
        else f" No specific competitors were supplied; benchmark {biz}'s share of voice against top 3 {industry} leaders in {location}."
    )

    strategy = {
        "market_research_summary": (
            f"{biz} operates in the {industry} category, bringing {product} to {audience} across {location}. "
            f"Given the objective of {objective} within a {duration} window and ${budget:,.0f} budget, demand capture should combine "
            f"high-intent search/consideration assets with thumb-stopping discovery creative.{comp_note}"
        ),
        "target_audience_profile": {
            "primary_segment": f"{audience} located in {location}",
            "demographics": f"Decision-makers and active buyers in {industry} across {location}, comfortable evaluating solutions digitally.",
            "pain_points": [
                f"Fragmented or slow results when solving challenges addressed by {product}",
                "Uncertainty around ROI, implementation speed, and credibility before committing",
                f"Overload of generic {industry} messaging that lacks concrete proof points",
            ],
            "motivations": [
                f"Achieve measurable outcomes aligned with {product}'s core promise",
                "Reduce manual effort and gain clarity quickly",
                "Partner with a trustworthy, modern brand using clear communication",
            ],
            "decision_triggers": [
                "Side-by-side proof or quantified case studies",
                "Low-friction trial, demo, or introductory offer",
                f"Targeted creative written in {language} with a {tone.lower()} voice",
            ],
        },
        "customer_personas": [
            {
                "name": f"Primary Evaluator – {industry}",
                "role": f"Core buyer inside {audience}",
                "age": "28–42",
                "goals": f"Quickly validate whether {product} delivers tangible improvement on {objective.lower()}.",
                "challenges": "Tight budget scrutiny and limited time to compare vendors.",
                "channels": platforms[:3],
            },
            {
                "name": "Growth Champion / Influencer",
                "role": f"Day-to-day user advocating for {biz}",
                "age": "24–36",
                "goals": "Adopt faster workflows and present clear wins to stakeholders.",
                "challenges": "Needs shareable proof and easy-to-digest educational content.",
                "channels": platforms[-2:] if len(platforms) >= 2 else platforms,
            },
        ],
        "marketing_objectives": [
            f"Drive {objective} for {product} across {location} within {duration}.",
            f"Achieve an estimated blended CTR above {est_ctr}% and CPA near or below ${est_cpa:,.2f}.",
            f"Build repeatable retargeting audiences from engaged {audience} visitors.",
            f"Establish differentiated brand positioning for {biz} in {industry} using a {tone.lower()} voice.",
        ],
        "marketing_strategy": (
            f"Adopt a full-funnel, message-matched campaign architecture for {biz}: lead with crisp problem-agitation hooks "
            f"tailored to {audience} ({desc[:140]}{'...' if len(desc) > 140 else ''}), reinforce trust with social proof and "
            f"product walkthroughs in the mid-funnel, and convert high-intent traffic via dedicated landing pages and retargeting. "
            f"Run weekly creative iterations in {language} across {', '.join(platforms)} while protecting at least 20% of budget for proven winners."
        ),
        "campaign_objectives": [
            {"objective": "Awareness & Discovery", "kpi": "Reach & Video/Post Engagement Rate", "target": f"{est_reach:,} estimated reach"},
            {"objective": "Consideration & Traffic", "kpi": "CTR & CPC", "target": f"{est_ctr}% CTR / ${est_cpc:.2f} CPC"},
            {"objective": "Conversion & Efficiency", "kpi": "Conversions & CPA", "target": f"{est_conv:,} conv / ${est_cpa:.2f} CPA"},
        ],
        "content_pillars": [
            {"pillar": f"Problem & Insight ({industry})", "angle": f"Highlight the exact friction {audience} faces without {product}.", "formats": ["Short Video", "Carousel", "Search Hook"], "share_pct": 30},
            {"pillar": "Product Value in Action", "angle": f"Show concrete workflows and benefits of {product}.", "formats": ["Demo Clip", "Feature Breakdown", "Comparison Post"], "share_pct": 30},
            {"pillar": "Proof, Trust & Objections", "angle": f"Answer top buyer questions for {biz} with specifics and clarity.", "formats": ["Case Study", "FAQ Post", "Testimonial Card"], "share_pct": 25},
            {"pillar": "Direct Conversion Offer", "angle": f"Low-friction CTA built around {objective}.", "formats": ["Offer Ad", "Landing Page Hero", "Retargeting Email"], "share_pct": 15},
        ],
        "marketing_funnel": [
            {"stage": "Top of Funnel (Awareness)", "tactic": f"Broad interest + lookalike discovery on {', '.join(platforms[:2])}", "content_type": "Short-form hooks & insight posts", "conversion_goal": "Engaged viewers & site visits"},
            {"stage": "Middle of Funnel (Consideration)", "tactic": f"Educate visitors on how {product} outperforms alternatives", "content_type": "Walkthroughs, comparisons & proof", "conversion_goal": "Repeat visits & lead captures"},
            {"stage": "Bottom of Funnel (Conversion)", "tactic": "High-intent retargeting & search capture", "content_type": "Direct-response copy & strong CTA", "conversion_goal": f"Qualified {objective.lower()}"},
            {"stage": "Retention & Advocacy", "tactic": "Post-conversion onboarding & referral prompts", "content_type": "Email sequences & success tips", "conversion_goal": "Repeat revenue & referrals"},
        ],
        "platform_recommendations": [
            {
                "platform": p,
                "role": "Primary Demand Capture" if p == "Search Ads" else ("B2B Authority & Leads" if p == "LinkedIn" else "Discovery & Retargeting"),
                "format_focus": (
                    "Responsive headlines + intent-matched extensions" if p == "Search Ads"
                    else ("Reels, carousels & Stories" if p == "Instagram"
                    else ("Thought-leadership carousels & Lead Gen ads" if p == "LinkedIn"
                    else ("Short vertical video & explainers" if p in ("YouTube", "TikTok")
                    else "Lifecycle sequences & segmented promos")))
                ),
                "priority": "High" if idx < 2 else "Medium",
                "rationale": f"Strong fit for reaching {audience} in {location} with a ${budget:,.0f} budget.",
            }
            for idx, p in enumerate(platforms)
        ],
        "budget_allocation": alloc,
        "advertising_strategy": {
            "bidding_approach": f"Start with controlled click/traffic optimization during week 1 to gather baseline signals, then transition winning ad sets toward CPA/conversion bidding aligned with {objective}.",
            "creative_angles": [
                f"Outcome Angle: Quantify what changes after adopting {product}.",
                f"Contrast Angle: Show the cost of staying with legacy {industry} workflows.",
                f"Speed & Simplicity Angle: Emphasize how quickly {audience} gets value from {biz}.",
            ],
            "retargeting_plan": "Segment 7-day high-intent page visitors, 30-day video/post engagers, and cart/form abandoners with escalating proof and a clear CTA.",
            "testing_cadence": "Launch 3 hook variations × 2 CTA variants per top platform; pause bottom quartile creative after sufficient impressions and reallocate to top performers.",
        },
        "expected_kpi_targets": {
            "impressions": f"{est_imp:,}",
            "reach": f"{est_reach:,}",
            "ctr_pct": f"{est_ctr}%",
            "cpc": f"${est_cpc:.2f}",
            "conversions": f"{est_conv:,}",
            "cpa": f"${est_cpa:.2f}",
            "estimated_roas": f"{est_roas}x",
            "uncertainty_note": "Directional planning estimates derived from industry heuristics and entered budget — NOT guaranteed outcomes. Actual results vary by creative quality, offer competitiveness, and market auctions.",
        },
        "campaign_timeline": [
            {"phase": "Phase 1 – Foundation & Launch", "window": "Week 1", "focus": f"Finalize tracking, creative angles, and launch pilot ads for {product}.", "deliverables": ["Audience lists", "Landing page QA", "3 ad variations/platform"]},
            {"phase": "Phase 2 – Signal & Optimization", "window": "Week 2", "focus": "Review early CTR, CPC, and bounce signals; prune weak hooks.", "deliverables": ["Creative refresh", "Bid adjustment review", "Search term cleanup"]},
            {"phase": "Phase 3 – Scale Winners", "window": "Week 3", "focus": f"Shift budget toward top-converting {location} segments and activate retargeting.", "deliverables": ["Retargeting wave", "Lookalike expansion", "Offer split test"]},
            {"phase": "Phase 4 – Conversion Push & Review", "window": "Week 4 / Closeout", "focus": f"Maximize {objective} and synthesize learnings for next cycle.", "deliverables": ["Final KPI report", "ROAS attribution check", "Next-cycle roadmap"]},
        ],
        "actionable_recommendations": [
            f"Align every ad headline directly with the landing page hero promise for {product}.",
            f"Launch a dedicated retargeting sequence for warm {audience} visitors within the first 7 days.",
            "Configure conversion tracking events before scaling spend beyond 30% of the monthly budget.",
            f"Use a consistent {tone.lower()} voice across {', '.join(platforms)} so cross-channel recall compounds.",
            "Review underperforming ad sets weekly and require human approval before making budget reallocations.",
        ],
    }
    return strategy, "local_engine"


# ------------------------------------------------------------
# 2. AI CONTENT STUDIO GENERATOR (all 13 content types)
# ------------------------------------------------------------
def generate_content_assets(inputs: dict[str, Any], ws_settings: Optional[WorkspaceSetting]) -> tuple[dict[str, Any], str]:
    cfg = get_effective_ai_config(ws_settings)
    product = inputs.get("product_service", "Your Product")
    ctype = inputs.get("content_type", "Instagram Captions")
    audience = inputs.get("target_audience", "growth-focused teams")
    platform = inputs.get("platform", "Instagram")
    tone = inputs.get("brand_tone", "Professional")
    language = inputs.get("language", "English")
    length = inputs.get("content_length", "Medium")
    objective = inputs.get("marketing_objective", "Engagement")
    keywords = _keyword_list(inputs.get("keywords", ""), product)
    count = int(inputs.get("variations_count", 3) or 3)

    if cfg["provider"] != "none":
        system = (
            "You are MARKETMIND AI's expert copywriter. Return ONLY valid JSON with keys: "
            "title (string), primary (string), variations (array of strings), hashtags (array of strings starting with #)."
        )
        prompt = (
            f"Create {count} distinct {ctype} for {platform} in {language}.\n"
            f"Product/Service: {product}\nAudience: {audience}\nTone: {tone}\nLength: {length}\n"
            f"Objective: {objective}\nKeywords: {', '.join(keywords)}"
        )
        raw = call_external_llm(cfg, system, prompt, expect_json=True)
        parsed = _extract_json(raw) if raw else None
        if parsed and parsed.get("primary"):
            return parsed, f"live_llm:{cfg['provider']}"

    kw_str = ", ".join(keywords[:4])
    tags = [f"#{re.sub(r'[^a-zA-Z0-9]', '', k)}" for k in keywords[:6] if re.sub(r'[^a-zA-Z0-9]', '', k)]
    tags += [f"#{re.sub(r'[^a-zA-Z0-9]', '', platform)}", "#DigitalMarketing", "#GrowthStrategy"]
    tags = list(dict.fromkeys(tags))[:8]

    cta_map = {
        "Awareness": "Save this post and follow for more insights.",
        "Traffic": "Tap the link to explore how it works.",
        "Engagement": "Drop a comment — which challenge hits closest to home?",
        "Leads": "Comment 'GUIDE' or click through to grab your free playbook.",
        "Conversions": "Start today and see measurable results faster.",
        "Sales": "Claim the offer now before this campaign window closes.",
    }
    cta = cta_map.get(objective, "Explore the link to get started.")

    def build_variant(v_idx: int) -> str:
        low = ctype.lower()
        hook_styles = [
            f"Most {audience} waste hours trying to master {keywords[0]} manually.",
            f"Ready to rethink how {audience} approach {product}?",
            f"Here is the {tone.lower()} shortcut to stronger {objective.lower()} with {product}.",
            f"Stop guessing with {keywords[0]} — start executing with clarity.",
            f"Three shifts that help {audience} unlock more value from {product}.",
        ]
        hook = hook_styles[v_idx % len(hook_styles)]

        if "reel" in low or "youtube" in low or "video" in low:
            dur = "30–45s" if "reel" in low else "3–5 min"
            return (
                f"[{ctype} Script – Variant {v_idx + 1} | {dur} | Tone: {tone}]\n\n"
                f"HOOK (0–3s): \"{hook}\"\n"
                f"VISUAL: Tight close-up or bold kinetic text mentioning {product}.\n\n"
                f"BODY:\n"
                f"- Point 1: Call out the core bottleneck {audience} face around {keywords[0]}.\n"
                f"- Point 2: Show {product} in action, highlighting {kw_str}.\n"
                f"- Point 3: Share one concrete outcome tied to {objective.lower()}.\n\n"
                f"CTA (Final 5s): \"{cta}\"\n"
                f"CAPTION NOTE: Keep on-screen subtitles crisp and branded for {platform}."
            )
        if "google" in low or "ad copy" in low or "headline" in low:
            return (
                f"Headline 1: {product} for {audience.title()[:28]}\n"
                f"Headline 2: Boost {objective} with {keywords[0].title()}\n"
                f"Headline 3: Built for {tone} Results\n"
                f"Description 1: {hook} Focus on {kw_str} without complexity.\n"
                f"Description 2: Trusted workflow designed for {audience}. {cta}\n"
                f"Display Path: /{re.sub(r'[^a-z0-9]+', '-', keywords[0].lower()).strip('-') or 'offer'}"
            )
        if "email" in low:
            return (
                f"Subject: {hook}\n"
                f"Preview Text: A practical {tone.lower()} approach to {kw_str} with {product}.\n\n"
                f"Hi there,\n\n"
                f"If you're part of {audience}, you already know how competitive {keywords[0]} has become.\n\n"
                f"That's why {product} focuses on three things that matter most for {objective.lower()}:\n"
                f"1. Faster execution across {platform} and related channels\n"
                f"2. Clearer decision-making around {kw_str}\n"
                f"3. Measurable progress without bloated overhead\n\n"
                f"{cta}\n\nBest regards,\nThe {product} Team"
            )
        if "blog" in low:
            return (
                f"# {hook}\n\n"
                f"**Target Audience:** {audience} | **Focus Keywords:** {kw_str} | **Tone:** {tone}\n\n"
                f"## Why {keywords[0].title()} Matters Now\n"
                f"Modern {audience} expect sharper execution and transparent ROI. {product} addresses this gap by streamlining core workflows aligned with {objective.lower()}.\n\n"
                f"## 3 Practical Steps to Execute\n"
                f"1. **Audit your current baseline** around {kw_str}.\n"
                f"2. **Match messaging to intent** on {platform} with proof-backed copy.\n"
                f"3. **Iterate weekly** based on real conversion metrics rather than vanity numbers.\n\n"
                f"## Next Step\n{cta}"
            )
        if "hashtag" in low:
            return f"Curated {platform} Hashtag Stack (Variant {v_idx + 1}):\n\n" + " ".join(tags) + f"\n\nPair with niche {keywords[0]} community tags for targeted reach."
        if "prompt" in low or "image" in low:
            return (
                f"Creative Image Prompt (Variant {v_idx + 1}):\n"
                f"Modern editorial commercial photograph showcasing {product} for {audience}, "
                f"lighting matching a {tone.lower()} brand aesthetic, subtle midnight navy and electric teal accents, "
                f"clean composition optimized for {platform} feed aspect ratio, crisp focus, high contrast, zero clutter."
            )
        if "idea" in low or "calendar" in low:
            return (
                f"Content Concept Batch – Variant {v_idx + 1} ({platform}):\n"
                f"• Day 1 (Hook): Myth vs. Reality about {keywords[0]} for {audience}\n"
                f"• Day 3 (Proof): Quick breakdown showing how {product} drives {objective.lower()}\n"
                f"• Day 5 (Education): 3-slide carousel covering {kw_str}\n"
                f"• Day 7 (CTA): Direct offer / demo spotlight — {cta}"
            )
        # Default social / caption / product description
        extra = (
            f"\n\nKey highlights for {audience}:\n• Built around {keywords[0]}\n• Designed for {objective.lower()}\n• Clean {tone.lower()} positioning"
            if length.lower() in ("medium", "long")
            else ""
        )
        return f"{hook}\n\n{product} helps you focus on what actually moves the needle: {kw_str}.{extra}\n\n{cta}"

    variants = [build_variant(i) for i in range(count)]
    return {
        "title": f"{platform} {ctype} – {product}",
        "primary": variants[0],
        "variations": variants,
        "hashtags": tags,
        "note": ("Generated with the built-in template engine (no live AI model)."
                 + ("" if language.lower() == "english" else f" It writes English only, so {language} was NOT applied.")),
    }, "local_engine"


# ------------------------------------------------------------
# 3. GLOBAL AI MARKETING ASSISTANT
# ------------------------------------------------------------
def generate_assistant_reply(
    user_message: str,
    context: dict[str, Any],
    ws_settings: Optional[WorkspaceSetting],
) -> tuple[str, list[str], str]:
    cfg = get_effective_ai_config(ws_settings)
    if cfg["provider"] != "none":
        system = (
            "You are MARKETMIND AI's in-app Marketing Assistant. Use the provided workspace KPIs, campaigns, and context "
            "to give concise, accurate, actionable advice. Clearly note when data is simulated demo data. Do not invent fake account connections."
        )
        prompt = f"Workspace Context:\n{json.dumps(context, default=str)[:3500]}\n\nUser Question: {user_message}"
        reply = call_external_llm(cfg, system, prompt, expect_json=False)
        if reply:
            return reply, ["Generate Content", "Open Optimization Engine", "Run Multi-Agent Review"], f"live_llm:{cfg['provider']}"

    q = user_message.lower()
    ws_name = context.get("workspace_name", "your workspace")
    kpis = context.get("kpis", {})
    campaigns = context.get("campaigns", [])
    top = campaigns[0] if campaigns else None
    worst = sorted(campaigns, key=lambda x: x["metrics"]["roas"])[0] if len(campaigns) > 1 else None
    demo_note = " (based on simulated demo data)" if context.get("has_demo_data") else ""

    if "7-day" in q or "instagram" in q or "reel" in q:
        ideas = [
            f"Day 1 (Hook Reel): '3 mistakes {ws_name} audiences make before switching solutions'",
            "Day 2 (Carousel): Step-by-step framework comparing old vs. automated workflows",
            "Day 3 (Proof Post): Highlight a key KPI or customer win with crisp visuals",
            "Day 4 (Behind-the-Scenes Reel): Quick product/process walkthrough in 30 seconds",
            "Day 5 (FAQ Story + Poll): Answer the #1 objection and capture engagement signals",
            "Day 6 (Comparison Graphic): Side-by-side value checklist for decision-makers",
            "Day 7 (Direct CTA Offer): Clear invitation to book a demo or claim your offer",
        ]
        if "reel" in q and "7-day" not in q:
            return (
                f"Here are 5 Reel ideas tailored for **{ws_name}**:\n\n" + "\n".join(f"{i+1}. {x}" for i, x in enumerate(ideas[:5])) +
                "\n\nTip: Pair each Reel with a 1-line hook in the first 2 seconds and save the scripts in **AI Content Studio**.",
                ["Open AI Content Studio", "Add to Content Calendar"],
                "local_engine",
            )
        return (
            f"Here is a **7-Day Instagram Plan** tailored for **{ws_name}**{demo_note}:\n\n" + "\n".join(f"- {x}" for x in ideas) +
            "\n\nYou can send these straight into **Content Calendar** or expand scripts in **AI Content Studio**.",
            ["Open Content Calendar", "Open AI Content Studio"],
            "local_engine",
        )

    if "roas" in q or "improve" in q or "optim" in q or "underperform" in q:
        lines = [f"### ROAS & Optimization Readout for **{ws_name}**{demo_note}"]
        lines.append(f"- Blended ROAS: **{kpis.get('roas', 0)}x** | CPA: **${kpis.get('cpa', 0)}** | CTR: **{kpis.get('ctr', 0)}%**")
        if top:
            lines.append(f"- Top performer: **{top['name']}** ({top['platform']}) — **{top['metrics']['roas']}x ROAS**, {top['metrics']['conversions']} conversions.")
        if worst and worst["id"] != (top["id"] if top else None):
            lines.append(f"- Primary drag: **{worst['name']}** ({worst['platform']}) — **{worst['metrics']['roas']}x ROAS**, ${worst['metrics']['cpa']} CPA.")
            lines.append(f"\n**Recommended action:** Review creative fatigue on **{worst['name']}** and test reallocating 15–20% of marginal budget toward **{top['name']}** after approving inside **AI Optimization Engine**.")
        else:
            lines.append("\n**Recommended action:** Create at least two active campaigns to enable cross-campaign budget reallocation tests.")
        return "\n".join(lines), ["Open Optimization Engine", "Compare Campaigns"], "local_engine"

    if "engagement" in q or "decreas" in q or "why" in q:
        return (
            f"### Engagement Diagnostic for **{ws_name}**{demo_note}\n"
            f"- Current Engagement Rate: **{kpis.get('engagement_rate', 0)}%** | CTR: **{kpis.get('ctr', 0)}%**\n"
            f"- Total Impressions: **{kpis.get('impressions', 0):,}** | Clicks: **{kpis.get('clicks', 0):,}**\n\n"
            "Common causes when engagement softens:\n"
            "1. **Creative fatigue** — rotate fresh hooks every 10–14 days.\n"
            "2. **Audience saturation** — compare frequency and expand lookalike/interest pools in **Audience Intelligence**.\n"
            "3. **Posting window mismatch** — align scheduled posts with peak active hours in **Content Calendar**.\n\n"
            "Run the **Multi-Agent Review** in **AI Agent Command Center** for a full diagnostic handoff.",
            ["Run Multi-Agent Review", "Open Audience Intelligence"],
            "local_engine",
        )

    if "compare" in q or "analyze" in q or "latest" in q:
        if not campaigns:
            return (
                f"There are currently no campaigns in **{ws_name}**. Create one in **Campaign Manager** or load demo data in **Settings** to analyze live KPIs.",
                ["Go to Campaign Manager", "Open Settings"],
                "local_engine",
            )
        rows = "\n".join(
            f"- **{c['name']}** ({c['platform']}, {c['status']}): Spend ${c['metrics']['spend']:,.2f} | CTR {c['metrics']['ctr']}% | Conv {c['metrics']['conversions']} | ROAS **{c['metrics']['roas']}x**"
            for c in campaigns[:5]
        )
        return (
            f"### Campaign Snapshot for **{ws_name}**{demo_note}\n"
            f"Totals: **{kpis.get('total_campaigns', 0)} campaigns**, **${kpis.get('spend', 0):,.2f} spend**, "
            f"**{kpis.get('conversions', 0)} conversions**, **{kpis.get('roas', 0)}x ROAS**, **{kpis.get('roi', 0)}% ROI**.\n\n"
            f"**Top Campaigns:**\n{rows}",
            ["Open Marketing Analytics", "Open Campaign Manager"],
            "local_engine",
        )

    if "audience" in q or "target" in q:
        return (
            f"### Audience Targeting Guidance for **{ws_name}**\n"
            f"Based on your current campaigns (blended CTR **{kpis.get('ctr', 0)}%**, conv rate **{kpis.get('conversion_rate', 0)}%**):\n"
            "1. Separate prospecting from warm retargeting (7-day site visitors & 30-day engagers).\n"
            "2. Prioritize platforms delivering the lowest CPA before scaling broad interest groups.\n"
            "3. Inspect estimated segment propensity and peak hours inside **Audience Intelligence**.",
            ["Open Audience Intelligence", "Open AI Marketing Studio"],
            "local_engine",
        )

    if "strategy" in q or "monthly" in q:
        return (
            f"For a complete 14-section monthly strategy tailored to **{ws_name}** (including personas, funnel, budget split, timeline & KPI targets), "
            f"open **AI Marketing Studio** — your inputs drive every section and you can convert the strategy straight into a campaign.\n\n"
            f"Current workspace baseline{demo_note}: **{kpis.get('roas', 0)}x ROAS**, **{kpis.get('conversions', 0)} conversions**, **${kpis.get('spend', 0):,.2f} spend**.",
            ["Open AI Marketing Studio", "Run Multi-Agent Review"],
            "local_engine",
        )

    return (
        f"I'm synced with **{ws_name}**{demo_note}: **{kpis.get('active_campaigns', 0)} active campaigns**, "
        f"**{kpis.get('roas', 0)}x ROAS**, **{kpis.get('ctr', 0)}% CTR**, and **${kpis.get('spend', 0):,.2f} total spend**.\n\n"
        "Ask me to:\n"
        "- *Analyze my latest campaign*\n"
        "- *Suggest ways to improve my ROAS*\n"
        "- *Create a 7-day Instagram marketing campaign*\n"
        "- *Generate five Reel ideas for my product*\n"
        "- *Compare my campaigns* or *Why is my engagement decreasing?*",
        ["Analyze my latest campaign", "Suggest ways to improve my ROAS", "Generate 5 Reel ideas"],
        "local_engine",
    )
