"""Platform-aware, content-type-aware, multilingual (English, Tanglish, Tamil) AI Content Studio engine."""
import json
import re
from typing import Any, Optional

from app.models import WorkspaceSetting
from app.services.ai_service import call_external_llm, get_effective_ai_config

SUPPORTED_PLATFORMS = [
    "Search Ads",
    "Instagram",
    "Facebook",
    "YouTube",
    "LinkedIn",
    "TikTok",
    "Email",
    "Blog / Web",
]

PLATFORM_CONTENT_TYPES: dict[str, list[str]] = {
    "Instagram": [
        "Reels Script",
        "Single Image Post",
        "Carousel Content",
        "Caption",
        "Hashtags",
        "Story Content",
    ],
    "Facebook": [
        "Facebook Post",
        "Ad Copy",
        "Promotional Caption",
        "Carousel Content",
        "Video Script",
        "Hashtags",
    ],
    "YouTube": [
        "Video Script",
        "Shorts Script",
        "Video Title",
        "Video Description",
        "Thumbnail Text",
        "Tags",
        "Community Post",
    ],
    "LinkedIn": [
        "Professional Post",
        "Carousel Content",
        "Thought Leadership Article",
        "Company Announcement",
        "Promotional Post",
        "Hashtags",
    ],
    "TikTok": [
        "Short Video Script",
        "Hook Ideas",
        "Caption",
        "Trending-Style Content Ideas",
        "Hashtags",
    ],
    "Search Ads": [
        "Ad Headlines",
        "Ad Descriptions",
        "Keyword Suggestions",
        "Call-to-Action Variations",
        "Responsive Search Ad Copy",
    ],
    "Email": [
        "Subject Line",
        "Email Body",
        "Promotional Email",
        "Welcome Email",
        "Follow-up Email",
        "Newsletter",
    ],
    "Blog / Web": [
        "SEO Blog Article",
        "Website Landing Page Copy",
        "Product Description",
        "SEO Meta Title",
        "Meta Description",
        "FAQ Content",
    ],
}

SUPPORTED_LANGUAGES = ["English", "Tanglish", "Tamil"]

SUPPORTED_TONES = [
    "Professional",
    "Friendly",
    "Conversational",
    "Persuasive",
    "Creative",
    "Informative",
    "Educational",
    "Humorous",
    "Inspirational",
    "Luxury / Premium",
    "Bold",
    "Emotional",
    "Corporate",
    "Minimalist",
    "Storytelling",
]

SUPPORTED_LENGTHS = ["Short", "Medium", "Long"]
SUPPORTED_VARIATIONS = [1, 2, 3, 5]


def get_dynamic_fields(platform: str, content_type: str) -> list[dict[str, Any]]:
    ct_low = content_type.lower()
    if "script" in ct_low:
        return [
            {"name": "video_duration", "label": "Video Duration", "type": "select", "options": ["15s", "30s", "45s", "60s", "3-5 min"], "default": "30s"},
            {"name": "hook_style", "label": "Hook Style", "type": "select", "options": ["Question Hook", "Bold Stat / Claim", "Problem-Agitate", "Behind the Scenes", "Myth Buster"], "default": "Question Hook"},
            {"name": "key_message", "label": "Key Message", "type": "text", "placeholder": "Core takeaway viewers should remember", "default": ""},
            {"name": "cta", "label": "Call to Action", "type": "text", "placeholder": "e.g., Comment GUIDE or tap link in bio", "default": ""},
        ]
    if "carousel" in ct_low:
        return [
            {"name": "topic", "label": "Carousel Topic", "type": "text", "placeholder": "Main theme across slides", "default": ""},
            {"name": "slide_count", "label": "Number of Slides", "type": "select", "options": ["4", "5", "7", "10"], "default": "5"},
            {"name": "key_message", "label": "Key Message", "type": "text", "placeholder": "Main insight or framework", "default": ""},
            {"name": "cta", "label": "Final Slide CTA", "type": "text", "placeholder": "e.g., Save this carousel for later", "default": ""},
        ]
    if platform == "Search Ads":
        return [
            {"name": "headline_focus", "label": "Headline Value Angle", "type": "text", "placeholder": "e.g., Fast setup, transparent pricing", "default": ""},
            {"name": "description_focus", "label": "Description Proof / Benefit", "type": "text", "placeholder": "e.g., Built for growth teams, 14-day trial", "default": ""},
            {"name": "cta", "label": "Ad CTA", "type": "text", "placeholder": "e.g., Start Free Trial", "default": ""},
        ]
    if platform == "Email":
        return [
            {"name": "offer_or_topic", "label": "Email Offer / Topic", "type": "text", "placeholder": "Main announcement or offer", "default": ""},
            {"name": "sender_brand", "label": "Sender Name / Brand", "type": "text", "placeholder": "e.g., Team MarketMind", "default": ""},
            {"name": "cta", "label": "Email CTA", "type": "text", "placeholder": "e.g., Book Your Demo", "default": ""},
        ]
    if platform == "Blog / Web":
        return [
            {"name": "primary_topic", "label": "Primary Topic / Page Focus", "type": "text", "placeholder": "Main topic or product page angle", "default": ""},
            {"name": "search_intent", "label": "Search Intent", "type": "select", "options": ["Informational", "Commercial Comparison", "Transactional", "Navigational"], "default": "Commercial Comparison"},
            {"name": "cta", "label": "Conversion CTA", "type": "text", "placeholder": "e.g., Request Custom Audit", "default": ""},
        ]
    return [
        {"name": "caption_style", "label": "Post / Caption Style", "type": "select", "options": ["Hook + Value + CTA", "Micro-Story", "Listicle / Tips", "Punchy One-Liner"], "default": "Hook + Value + CTA"},
        {"name": "key_message", "label": "Key Message", "type": "text", "placeholder": "Specific angle or promotion", "default": ""},
        {"name": "cta", "label": "Call to Action", "type": "text", "placeholder": "e.g., Share your thoughts below", "default": ""},
    ]


def get_content_catalog() -> dict[str, Any]:
    dynamic_map = {
        plat: {ct: get_dynamic_fields(plat, ct) for ct in cts}
        for plat, cts in PLATFORM_CONTENT_TYPES.items()
    }
    return {
        "platforms": SUPPORTED_PLATFORMS,
        "content_types_by_platform": PLATFORM_CONTENT_TYPES,
        "dynamic_fields": dynamic_map,
        "languages": SUPPORTED_LANGUAGES,
        "tones": SUPPORTED_TONES,
        "lengths": SUPPORTED_LENGTHS,
        "variation_counts": SUPPORTED_VARIATIONS,
    }


def _fit_chars(text: str, limit: int) -> str:
    clean = re.sub(r"\s+", " ", text).strip()
    if len(clean) <= limit:
        return clean
    clipped = clean[:limit].rsplit(" ", 1)[0].strip()
    return clipped if len(clipped) >= max(8, limit // 2) else clean[:limit].strip()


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
        words = [w for w in re.findall(r"[A-Za-z0-9]+", product) if len(w) > 2]
        items = words[:4] or ["growth", "marketing", "results"]
    return items


def _normalize_language(raw: str) -> str:
    low = (raw or "English").strip().lower()
    if low == "tamil":
        return "Tamil"
    if low == "tanglish":
        return "Tanglish"
    return "English"


def _tone_flavor(tone: str, language: str) -> dict[str, str]:
    t = tone.lower()
    if language == "Tamil":
        if "humor" in t:
            return {"opener": "சிரித்துக்கொண்டே சிந்திப்போம்!", "style": "நகைச்சுவையுடன் கூடிய"}
        if "luxury" in t:
            return {"opener": "தரத்திலும் நேர்த்தியிலும் தனித்துவமான அனுபவம்.", "style": "உயர்தர மற்றும் சிறப்புமிக்க"}
        if "bold" in t or "persuasive" in t:
            return {"opener": "இனி தயங்க வேண்டாம் — உடனே மாற்றத்தை தொடங்குங்கள்!", "style": "துணிச்சலான மற்றும் நம்பிக்கையான"}
        if "story" in t or "emotional" in t:
            return {"opener": "ஒவ்வொரு வெற்றியும் ஒரு சிறிய முடிவில் தொடங்குகிறது.", "style": "உணர்வுப்பூர்வமான கதை வடிவ"}
        if "minimal" in t:
            return {"opener": "நேரடி பயன். தெளிவான முடிவு.", "style": "சுருக்கமான மற்றும் தெளிவான"}
        return {"opener": "சிறந்த வளர்ச்சிக்கான நம்பகமான வழி!", "style": "தெளிவான மற்றும் பயனுள்ள"}
    if language == "Tanglish":
        if "humor" in t:
            return {"opener": "Seri, honest-a sollanumna daily adhe tension vendam pa!", "style": "fun and relatable"}
        if "luxury" in t:
            return {"opener": "Premium quality-um clean experience-um orae idathula!", "style": "premium & refined"}
        if "bold" in t or "persuasive" in t:
            return {"opener": "Wait pannadheenga — game change panra time vandhachu!", "style": "bold & high-impact"}
        if "story" in t or "emotional" in t:
            return {"opener": "Chinna team-a start panni periya growth achieve panna story idhu.", "style": "story-led"}
        if "minimal" in t:
            return {"opener": "Zero clutter. Pure results.", "style": "crisp & minimalist"}
        return {"opener": "Smart growth-ku oru solid upgrade!", "style": "natural conversational"}
    # English
    if "humor" in t:
        return {"opener": "Let's be honest: guesswork is exhausting.", "style": "witty and relatable"}
    if "luxury" in t:
        return {"opener": "Crafted for discerning teams who expect precision.", "style": "refined and elevated"}
    if "bold" in t or "persuasive" in t:
        return {"opener": "Stop settling for average campaign returns.", "style": "bold and decisive"}
    if "story" in t or "emotional" in t:
        return {"opener": "Every breakthrough campaign starts with one clear shift.", "style": "narrative-driven"}
    if "minimal" in t:
        return {"opener": "Less noise. Sharper results.", "style": "clean and minimalist"}
    if "educational" in t or "informative" in t:
        return {"opener": "Here is what high-performing teams do differently:", "style": "clear and instructional"}
    return {"opener": "Built to turn strategy into measurable momentum.", "style": "confident and engaging"}


def _cta_text(objective: str, language: str, custom_cta: str) -> str:
    if custom_cta.strip():
        return custom_cta.strip()
    obj = objective.lower()
    if language == "Tamil":
        if "sale" in obj or "convers" in obj:
            return "இன்றே தொடங்குங்கள் — சலுகையைப் பெற இணைப்பை சொடுக்கவும்."
        if "lead" in obj:
            return "இலவச வழிகாட்டியைப் பெற இப்போதே பதிவு செய்யுங்கள்."
        if "traffic" in obj:
            return "முழு விவரங்களைப் பார்க்க இணைப்பை சொடுக்கவும்."
        return "இந்த பதிவை சேமித்து உங்கள் கருத்தை கீழே பகிருங்கள்."
    if language == "Tanglish":
        if "sale" in obj or "convers" in obj:
            return "Innaike start pannunga — link click panni unga offer claim pannunga!"
        if "lead" in obj:
            return "Free demo venumna comment-la 'GROW' podunga illana bio link tap pannunga!"
        if "traffic" in obj:
            return "Full details therinjukka ippo link check pannunga."
        return "Indha post save pannikonga, unga opinion-a comment-la sollunga!"
    if "sale" in obj or "convers" in obj:
        return "Start today and turn clicks into measurable conversions."
    if "lead" in obj:
        return "Comment 'GUIDE' or tap the link to request your playbook."
    if "traffic" in obj:
        return "Tap the link to explore the full walkthrough."
    return "Save this post and share which takeaway matters most to your team."


def _build_tags(keywords: list[str], platform: str, language: str) -> list[str]:
    clean_tags = [f"#{re.sub(r'[^A-Za-z0-9]', '', k)}" for k in keywords[:5] if re.sub(r"[^A-Za-z0-9]", "", k)]
    plat_tag = f"#{re.sub(r'[^A-Za-z0-9]', '', platform)}"
    extra = ["#TanglishMarketing", "#GrowthTips"] if language == "Tanglish" else (["#DigitalMarketing", "#TamilBusiness"] if language == "Tamil" else ["#DigitalMarketing", "#GrowthStrategy"])
    return list(dict.fromkeys([*clean_tags, plat_tag, *extra]))[:8]


def _render_structured_variant(
    v_idx: int,
    platform: str,
    content_type: str,
    product: str,
    audience: str,
    objective: str,
    tone: str,
    language: str,
    length: str,
    keywords: list[str],
    extra: dict[str, Any],
) -> tuple[str, dict[str, Any]]:
    flavor = _tone_flavor(tone, language)
    cta = _cta_text(objective, language, str(extra.get("cta") or ""))
    kw = keywords[0]
    kw_str = ", ".join(keywords[:4])
    key_msg = str(extra.get("key_message") or extra.get("offer_or_topic") or extra.get("primary_topic") or extra.get("topic") or "").strip()
    ct_low = content_type.lower()
    tags = _build_tags(keywords, platform, language)

    #Angle rotation across 5 possible variations so each variation differs substantially
    if language == "Tanglish":
        hooks = [
            f"Ungal {product} growth-a next level-ku kondu poganumaa? {flavor['opener']}",
            f"{audience}-kaga special-a build panna {product} — ippo try pannunga!",
            f"Daily {kw}-la romba effort waste aagudhaa? {product} adha super easy aakidum.",
            f"Smart marketers follow panra {kw} trick theriyumaa? Adhaan {product}!",
            f"{key_msg or f'{product} use panni {objective.lower()} boost pannalaam'} — check pannunga!",
        ]
    elif language == "Tamil":
        hooks = [
            f"உங்கள் {product} வளர்ச்சியை அடுத்த கட்டத்திற்கு கொண்டு செல்ல வேண்டுமா? {flavor['opener']}",
            f"{audience}-க்காக உருவாக்கப்பட்ட {product} மூலம் {objective} இலக்கை எளிதாக அடையுங்கள்.",
            f"{kw} பணிகளில் நேரம் வீணாகிறதா? {product} உங்கள் வேலையை வேகமாக்கும்.",
            f"சிறந்த சந்தையாளர்கள் பயன்படுத்தும் புதிய {kw} அணுகுமுறை இப்போது {product}-ல்!",
            f"{key_msg or f'{product} உதவியுடன் {objective} திறனை மேம்படுத்துங்கள்'}!",
        ]
    else:
        hooks = [
            f"{flavor['opener']} Ready to scale {product} for {audience}?",
            f"How {audience} are eliminating {kw} bottlenecks with {product}.",
            f"Stop wasting budget on scattered {kw} tactics — try {product} instead.",
            f"Inside the {tone.lower()} framework driving faster {objective.lower()} with {product}.",
            f"{key_msg or f'A sharper way to achieve {objective.lower()} with {product}'}.",
        ]
    hook = hooks[v_idx % len(hooks)]

    # 1. Script formats (Reels Script, Video Script, Shorts Script, Short Video Script)
    if "script" in ct_low:
        dur = str(extra.get("video_duration") or ("60s" if "short" in ct_low else "30s"))
        hook_style = str(extra.get("hook_style") or "Question Hook")
        if language == "Tamil":
            scenes = [
                {"scene": "காட்சி 1 (0–3 வினாடி)", "visual_direction": f"நேரடி முகக் காட்சி மற்றும் {product} லோகோ", "dialogue_voiceover": hook, "on_screen_text": f"{product} • {kw}"},
                {"scene": "காட்சி 2 (4–15 வினாடி)", "visual_direction": f"{audience} சந்திக்கும் {kw} சிக்கலைக் காட்டும் திரை பதிவு", "dialogue_voiceover": f"{audience} அடிக்கடி எதிர்கொள்ளும் {kw} சவால்களை {product} எளிமையாக தீர்க்கிறது. {key_msg}", "on_screen_text": f"தீர்வு: {product}"},
                {"scene": "காட்சி 3 (16–30 வினாடி)", "visual_direction": "முடிவுகள் மற்றும் அழைப்பு அட்டை (CTA)", "dialogue_voiceover": cta, "on_screen_text": cta[:45]},
            ]
            text = (
                f"[{platform} {content_type} | மாறுபாடு {v_idx + 1} | {dur} | தொனி: {tone} | மொழி: தமிழ்]\n\n"
                f"தொடக்க ஈர்ப்பு ({hook_style}): {hook}\n\n"
                + "\n".join(
                    f"{s['scene']}\n- காட்சி வழிகாட்டல்: {s['visual_direction']}\n- குரல் உரை: {s['dialogue_voiceover']}\n- திரை உரை: {s['on_screen_text']}"
                    for s in scenes
                )
                + f"\n\nஅழைப்பு (CTA): {cta}"
            )
        elif language == "Tanglish":
            scenes = [
                {"scene": "Scene 1 (0–3s)", "visual_direction": f"Quick zoom-in shot with bold text highlighting {product}", "dialogue_voiceover": hook, "on_screen_text": f"{product} | {kw}"},
                {"scene": "Scene 2 (4–18s)", "visual_direction": f"Screen recording / B-roll showing {product} solving {kw} for {audience}", "dialogue_voiceover": f"{audience} face panra main problem-a {product} romba clean-a solve pannum. {key_msg or f'Focus on {kw_str}.'}", "on_screen_text": f"Simple {kw} workflow"},
                {"scene": "Scene 3 (19–30s)", "visual_direction": "Clean brand end-card with pointer to link/caption", "dialogue_voiceover": cta, "on_screen_text": cta[:45]},
            ]
            text = (
                f"[{platform} {content_type} | Variation {v_idx + 1} | {dur} | Tone: {tone} | Language: Tanglish]\n\n"
                f"Opening Hook ({hook_style}): {hook}\n\n"
                + "\n".join(
                    f"{s['scene']}\n- Visual Direction: {s['visual_direction']}\n- Dialogue / Voiceover: {s['dialogue_voiceover']}\n- On-screen Text: {s['on_screen_text']}"
                    for s in scenes
                )
                + f"\n\nCTA: {cta}"
            )
        else:
            scenes = [
                {"scene": "Scene 1 (0–3s)", "visual_direction": f"Direct-to-camera close-up with bold kinetic title for {product}", "dialogue_voiceover": hook, "on_screen_text": f"{product}: {kw.title()}"},
                {"scene": "Scene 2 (4–18s)", "visual_direction": f"Product walkthrough showing how {audience} streamline {kw_str}", "dialogue_voiceover": f"Here is how {product} eliminates manual friction around {kw_str}. {key_msg}", "on_screen_text": f"Built for {objective}"},
                {"scene": "Scene 3 (19–30s)", "visual_direction": "Before/after KPI highlight card and CTA overlay", "dialogue_voiceover": cta, "on_screen_text": cta[:45]},
            ]
            if length == "Long":
                scenes.insert(2, {"scene": "Scene 2B (19–40s)", "visual_direction": "Proof point & quick tip overlay", "dialogue_voiceover": f"Real teams pair {product} with weekly {kw} reviews to keep momentum consistent.", "on_screen_text": "Weekly Optimization Tip"})
            text = (
                f"[{platform} {content_type} | Variation {v_idx + 1} | {dur} | Tone: {tone}]\n\n"
                f"Opening Hook ({hook_style}): {hook}\n\n"
                + "\n".join(
                    f"{s['scene']}\n- Visual Direction: {s['visual_direction']}\n- Dialogue / Voiceover: {s['dialogue_voiceover']}\n- On-screen Text: {s['on_screen_text']}"
                    for s in scenes
                )
                + f"\n\nCTA: {cta}"
            )
        return text, {"format": "script", "opening_hook": hook, "scenes": scenes, "cta": cta, "duration": dur}

    # 2. Carousel formats
    if "carousel" in ct_low:
        slide_count = max(3, min(10, int(str(extra.get("slide_count") or "5") if str(extra.get("slide_count") or "5").isdigit() else 5)))
        slides = []
        for idx_s in range(1, slide_count + 1):
            if idx_s == 1:
                s_title = hook
                s_body = key_msg or f"{product} • {audience}"
                vis = f"Bold cover graphic with {product} headline"
            elif idx_s == slide_count:
                s_title = "அடுத்த படி" if language == "Tamil" else ("Next Step" if language == "English" else "Ippo Start Pannunga")
                s_body = cta
                vis = "Clean CTA end card with brand colors"
            else:
                tip_kw = keywords[(idx_s - 2) % len(keywords)]
                if language == "Tamil":
                    s_title = f"படி {idx_s - 1}: {tip_kw} மேம்பாடு"
                    s_body = f"{audience}-க்கு பயனளிக்கும் {product} வழிமுறை — {objective} இலக்கை மையமாகக் கொள்ளுங்கள்."
                elif language == "Tanglish":
                    s_title = f"Point {idx_s - 1}: {tip_kw} smart-a handle pannunga"
                    s_body = f"{product} use panni {audience}-ku thevaiyana {objective.lower()} result-a fast-a kondu varalaam."
                else:
                    s_title = f"Step {idx_s - 1}: Master {tip_kw.title()}"
                    s_body = f"Use {product} to sharpen {tip_kw} execution for {audience} and accelerate {objective.lower()}."
                vis = f"Clean diagram / stat visual illustrating {tip_kw}"
            slides.append({"slide_number": idx_s, "title": s_title, "body": s_body, "visual_cue": vis})
        text = "\n\n".join(f"Slide {s['slide_number']}: {s['title']}\n{s['body']}\n[Visual: {s['visual_cue']}]" for s in slides)
        return text, {"format": "carousel", "slides": slides, "cta": cta}

    # 3. Search Ads formats
    if platform == "Search Ads":
        if language == "Tamil":
            raw_headlines = [
                f"{product} - {objective}",
                f"{audience} {product}",
                f"{kw} சிறந்த தீர்வு",
                f"விரைவான {product} சேவை",
                f"{product} இன்றே முயற்சி",
            ]
            raw_descs = [
                f"{audience}-க்கான {product}. {kw_str} மூலம் சிறந்த {objective} பெறுங்கள். {cta}",
                f"{flavor['opener']} {product} உடன் உங்கள் பணிகளை எளிதாக்குங்கள்.",
            ]
        elif language == "Tanglish":
            raw_headlines = [
                f"{product} - Smart Growth",
                f"Try {product} Today",
                f"Best {kw.title()} Tool",
                f"{product} for {audience[:14]}",
                f"Fast {objective} Boost",
            ]
            raw_descs = [
                f"{audience}-kaga {product}. {kw_str} ellam simple-a handle pannunga. {cta}",
                f"{flavor['opener']} Unnecessary delay illama ippo start pannunga!",
            ]
        else:
            raw_headlines = [
                f"{product} for {audience[:14]}",
                f"Boost {objective} Faster",
                f"Smart {kw.title()} Platform",
                f"Scale With {product}",
                f"Built for {tone} Teams",
            ]
            raw_descs = [
                f"{hook} Built around {kw_str} for {audience}. {cta}",
                f"Achieve stronger {objective.lower()} without complexity. Explore {product} today.",
            ]
        headlines = [{"text": _fit_chars(h, 30), "chars": len(_fit_chars(h, 30)), "limit": 30} for h in raw_headlines]
        descriptions = [{"text": _fit_chars(d, 90), "chars": len(_fit_chars(d, 90)), "limit": 90} for d in raw_descs]
        # Rotate headline ordering per variation
        shift = v_idx % len(headlines)
        headlines = headlines[shift:] + headlines[:shift]
        ctas = [cta, _fit_chars("Start Free Trial" if language == "English" else ("Innaike Try Pannunga" if language == "Tanglish" else "இன்றே தொடங்குங்கள்"), 30)]

        if "keyword" in ct_low:
            kw_lines = [f"{k} ({objective.lower()})" for k in keywords] + [f"best {product.lower()} {k}" for k in keywords[:2]]
            text = "Keyword Suggestions:\n" + "\n".join(f"- {k}" for k in kw_lines)
        elif "headline" in ct_low:
            text = "Ad Headlines (max 30 chars):\n" + "\n".join(f"- {h['text']} ({h['chars']}/30)" for h in headlines)
        elif "description" in ct_low:
            text = "Ad Descriptions (max 90 chars):\n" + "\n".join(f"- {d['text']} ({d['chars']}/90)" for d in descriptions)
        elif "call-to-action" in ct_low:
            text = "CTA Variations:\n" + "\n".join(f"- {c}" for c in ctas)
        else:
            text = (
                "Headlines (<=30 chars):\n"
                + "\n".join(f"- {h['text']} ({h['chars']}/30)" for h in headlines[:3])
                + "\n\nDescriptions (<=90 chars):\n"
                + "\n".join(f"- {d['text']} ({d['chars']}/90)" for d in descriptions)
                + f"\n\nKeywords: {', '.join(keywords)}\nCTA: {cta}"
            )
        return text, {
            "format": "search_ads",
            "headlines": headlines,
            "descriptions": descriptions,
            "keywords": keywords,
            "ctas": ctas,
        }

    # 4. Email formats
    if platform == "Email":
        sender = str(extra.get("sender_brand") or product)
        if language == "Tamil":
            subject = hook[:95]
            preview = f"{product} மூலம் {objective} இலக்கை எளிதாக அடையுங்கள்."
            body = f"வணக்கம்,\n\n{flavor['opener']}\n\n{audience} குழுவினர் {kw_str} செயல்முறைகளில் விரைவான முன்னேற்றம் காண {product} உதவுகிறது. {key_msg}\n\n{cta}\n\nஅன்புடன்,\n{sender}"
        elif language == "Tanglish":
            subject = hook[:95]
            preview = f"{product} pathi oru quick update — miss pannadheenga!"
            body = f"Hi,\n\n{flavor['opener']}\n\n{audience}-ku {kw_str} work-a fast-a mudikka {product} romba helpful-a irukkum. {key_msg}\n\n{cta}\n\nCheers,\n{sender}"
        else:
            subject = hook[:95]
            preview = f"A {tone.lower()} approach to {kw_str} with {product}."
            extra_para = f"\n\nWhy teams switch:\n• Clearer {kw} workflows\n• Faster execution toward {objective.lower()}\n• Built for {audience}" if length != "Short" else ""
            body = f"Hi there,\n\n{flavor['opener']}\n\n{product} helps {audience} turn {kw_str} into consistent {objective.lower()}. {key_msg}{extra_para}\n\n{cta}\n\nBest,\n{sender}"

        if "subject" in ct_low:
            text = f"Subject Line: {subject}\nPreview Text: {preview}"
        else:
            text = f"Subject: {subject}\nPreview Text: {preview}\n\n{body}"
        return text, {"format": "email", "subject": subject, "preview_text": preview, "body": body, "cta": cta}

    # 5. Hashtags / Tags formats
    if "hashtag" in ct_low or content_type == "Tags":
        text = f"{platform} {content_type} ({language}):\n" + " ".join(tags)
        return text, {"format": "tags", "items": tags}

    # 6. Blog / Web formats
    if platform == "Blog / Web":
        meta_title = _fit_chars(f"{product} | {kw.title()} Guide", 60)
        meta_desc = _fit_chars(f"{hook} Built for {audience}. {cta}", 160)
        if language == "Tamil":
            text = f"# {hook}\n\n**மெட்டா தலைப்பு ({len(meta_title)}/60):** {meta_title}\n**மெட்டா விளக்கம் ({len(meta_desc)}/160):** {meta_desc}\n\n{audience} சந்திக்கும் {kw_str} சவால்களை {product} எவ்வாறு தீர்க்கிறது என்பதைப் பாருங்கள். {key_msg}\n\n{cta}"
        elif language == "Tanglish":
            text = f"# {hook}\n\n**Meta Title ({len(meta_title)}/60):** {meta_title}\n**Meta Description ({len(meta_desc)}/160):** {meta_desc}\n\n{audience}-ku {kw_str} smart-a handle panna {product} romba use aagum. {key_msg}\n\n{cta}"
        else:
            detail = (
                f"\n\n## Key Benefits for {audience}\n1. Streamline {kw_str}\n2. Accelerate {objective.lower()}\n3. Measure impact transparently"
                if length != "Short"
                else ""
            )
            text = f"# {hook}\n\n**Meta Title ({len(meta_title)}/60):** {meta_title}\n**Meta Description ({len(meta_desc)}/160):** {meta_desc}\n\n{product} empowers {audience} to improve {kw_str} and drive {objective.lower()}. {key_msg}{detail}\n\n{cta}"
        return text, {"format": "web", "meta_title": meta_title, "meta_description": meta_desc, "body": text, "cta": cta}

    # 7. Social / Caption / Post / Story / Community / Title / Thumbnail / Hook Ideas
    if language == "Tamil":
        mid = f"{audience}-க்காக {product} வழங்கும் {flavor['style']} அணுகுமுறை: {kw_str}. {key_msg}".strip()
        if length == "Long":
            mid += f"\n\n• {kw} செயல்திறனை மேம்படுத்தும்\n• {objective} இலக்கை விரைவில் அடையும்"
        main_caption = f"{hook}\n\n{mid}"
    elif language == "Tanglish":
        mid = f"{audience}-ku {product} oru {flavor['style']} solution: {kw_str}. {key_msg}".strip()
        if length == "Long":
            mid += f"\n\n• {kw} work fast aagum\n• {objective} results clear-a theriyum"
        main_caption = f"{hook}\n\n{mid}"
    else:
        mid = f"{product} delivers a {flavor['style']} workflow built around {kw_str} for {audience}. {key_msg}".strip()
        if length == "Long":
            mid += f"\n\nHighlights:\n• Sharper {kw} execution\n• Stronger {objective.lower()} consistency\n• Clear performance tracking"
        main_caption = f"{hook}\n\n{mid}"

    text = f"{main_caption}\n\n{cta}\n\n{' '.join(tags)}"
    return text, {"format": "social", "main_caption": main_caption, "cta": cta, "hashtags": tags}


def generate_advanced_content(
    inputs: dict[str, Any],
    ws_settings: Optional[WorkspaceSetting],
) -> tuple[dict[str, Any], str]:
    cfg = get_effective_ai_config(ws_settings)
    product = str(inputs.get("product_service") or "Your Product").strip()
    platform = str(inputs.get("platform") or "Instagram").strip()
    content_type = str(inputs.get("content_type") or "Caption").strip()
    audience = str(inputs.get("target_audience") or "growth-focused audiences").strip()
    primary_tone = str(inputs.get("brand_tone") or "Professional").strip()
    secondary_tones = [str(t).strip() for t in (inputs.get("secondary_tones") or []) if str(t).strip()]
    language = _normalize_language(str(inputs.get("language") or "English"))
    length = str(inputs.get("content_length") or "Medium").strip()
    objective = str(inputs.get("marketing_objective") or "Engagement").strip()
    keywords = _keyword_list(str(inputs.get("keywords") or ""), product)
    count = max(1, min(5, int(inputs.get("variations_count") or 3)))
    extra = inputs.get("extra_fields") or {}

    if cfg["provider"] != "none":
        lang_rules = {
            "English": "Write completely in clear, natural professional English.",
            "Tanglish": (
                "Write in natural conversational Tanglish (Tamil-English code-mixed marketing style used on Indian social media, "
                "e.g. 'Ungal business growth-a next level-ku kondu poganumaa? Smart marketing solutions ippo try pannunga!'). "
                "NEVER do stiff word-for-word literal transliteration."
            ),
            "Tamil": "Write completely in natural, grammatically accurate Tamil script (தமிழ்) across hooks, body, and CTA.",
        }[language]
        system = (
            "You are MARKETMIND AI's multilingual digital marketing copywriter. "
            f"{lang_rules} Return ONLY valid JSON with keys: title (string), primary (string), "
            "variations (array of strings), hashtags (array of strings starting with #)."
        )
        prompt = (
            f"Platform: {platform}\nContent Type: {content_type}\nProduct/Service: {product}\n"
            f"Audience: {audience}\nPrimary Tone: {primary_tone}\nSecondary Tones: {', '.join(secondary_tones) or 'None'}\n"
            f"Language: {language}\nLength: {length}\nObjective: {objective}\n"
            f"Keywords: {', '.join(keywords)}\nExtra Brief Details: {json.dumps(extra)}\n"
            f"Generate {count} meaningfully distinct variations."
        )
        raw = call_external_llm(cfg, system, prompt, expect_json=True)
        parsed = _extract_json(raw) if raw else None
        if parsed and parsed.get("primary"):
            vars_list = [str(v) for v in (parsed.get("variations") or [parsed["primary"]]) if v]
            # Wrap with structured representations matching format
            structured = []
            for idx, v_txt in enumerate(vars_list):
                _, fallback_struct = _render_structured_variant(
                    idx, platform, content_type, product, audience, objective,
                    primary_tone, language, length, keywords, extra,
                )
                structured.append({**fallback_struct, "raw_text": v_txt, "tone": secondary_tones[idx - 1] if idx > 0 and idx - 1 < len(secondary_tones) else primary_tone})
            return {
                "title": parsed.get("title") or f"{platform} {content_type} – {product}",
                "primary": vars_list[0],
                "variations": vars_list,
                "structured_variations": structured,
                "hashtags": parsed.get("hashtags") or _build_tags(keywords, platform, language),
                "language": language,
                "platform": platform,
                "content_type": content_type,
                "note": f"Generated with Live LLM ({cfg['provider']}) in {language}.",
            }, f"live_llm:{cfg['provider']}"

    tones_for_vars = [primary_tone] + [t for t in secondary_tones if t != primary_tone]
    variants: list[str] = []
    structured_list: list[dict[str, Any]] = []
    for i in range(count):
        v_tone = tones_for_vars[i % len(tones_for_vars)]
        txt, struct = _render_structured_variant(
            i, platform, content_type, product, audience, objective, v_tone, language, length, keywords, extra
        )
        variants.append(txt)
        structured_list.append({**struct, "raw_text": txt, "tone": v_tone, "variation_number": i + 1})

    return {
        "title": f"{platform} {content_type} – {product} ({language})",
        "primary": variants[0],
        "variations": variants,
        "structured_variations": structured_list,
        "hashtags": _build_tags(keywords, platform, language),
        "language": language,
        "platform": platform,
        "content_type": content_type,
        "note": f"Generated via Local Intelligence Engine in {language} ({primary_tone}).",
    }, "local_engine"
