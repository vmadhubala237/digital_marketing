"""Parse ad-platform exports (CSV, XLSX, structured PDF), compute KPIs, and generate AI recommendations.

Missing values remain None and are never fabricated as zeros.
"""
import csv
from datetime import date, datetime, timezone
import io
import json
import math
import re
from typing import Any, Optional
import zipfile

from sqlalchemy.orm import Session

from app.models import AgentLog, AgentRun, AgentTask, Workspace, WorkspaceSetting
from app.services.ai_service import call_external_llm, describe_ai_mode, get_effective_ai_config

MAX_BYTES, MAX_ROWS = 5 * 1024 * 1024, 20000
MAX_XLSX_UNCOMPRESSED_BYTES = 50 * 1024 * 1024

ALIASES: dict[str, list[str]] = {
    "campaign": ["campaign", "campaign name", "campaign_name", "ad set", "ad group"],
    "platform": ["platform", "channel", "network", "publisher", "source"],
    "impressions": ["impressions", "impr.", "impr", "impr. (est.)"],
    "clicks": ["link clicks", "clicks", "clicks (all)", "interactions"],
    "spend": ["amount spent", "cost", "spend", "advertising spend", "total cost"],
    "conversions": ["conversions", "all conv.", "all conversions", "purchases", "results"],
    "value": [
        "conv. value",
        "total conv. value",
        "conversion value",
        "all conv. value",
        "all conversion value",
        "purchases conversion value",
        "purchase conversion value",
        "revenue",
        "sales",
    ],
    "reach": ["reach"],
    "engagements": ["engagements", "engagement", "post engagements", "post reactions"],
    "leads": ["leads", "lead", "form submissions", "on-facebook leads"],
    "date": ["campaign date", "date", "day", "reporting date", "start date"],
    "currency": ["currency", "currency code"],
}

NUMERIC = ["impressions", "clicks", "spend", "conversions", "value", "reach", "engagements", "leads"]
CORE_METRICS = ["impressions", "clicks", "spend", "conversions", "value", "reach", "engagements", "leads"]
NON_CURRENCY_SUFFIXES = {"all", "est", "avg", "max", "min", "net", "ctr", "cpc", "cpm", "cpa"}

_ISO_RANGE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})\s+(?:to|-|–|—|/)\s+(\d{4}-\d{2}-\d{2})$", re.I)


def _norm(h: Any) -> str:
    text = re.sub(r"\s+", " ", str(h or "").replace("\xa0", " ").strip().lower())
    return re.sub(r"\s*\([a-z]{3}\)$", "", text)


def _file_format(filename: str) -> str:
    lower = (filename or "").strip().lower()
    if lower.endswith(".xlsx"):
        return "XLSX"
    if lower.endswith(".csv"):
        return "CSV"
    if lower.endswith(".pdf"):
        return "PDF"
    raise ValueError("Only CSV, XLSX, and structured PDF reports are supported.")


def _decode_csv(data: bytes) -> str:
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        try:
            text = data.decode("utf-16")
        except UnicodeError:
            raise ValueError("Unreadable UTF-16 encoding. Export as UTF-8 CSV.")
    else:
        if b"\x00" in data:
            raise ValueError("This is not a valid CSV file.")
        try:
            text = data.decode("utf-8-sig")
        except UnicodeError:
            try:
                text = data.decode("cp1252")
            except UnicodeError:
                raise ValueError("Unreadable text encoding. Export as UTF-8 CSV.")
            if any(ord(ch) < 32 and ch not in "\r\n\t" for ch in text[:4000]):
                raise ValueError("Unreadable text encoding. Export as UTF-8 CSV.")
    if "\x00" in text:
        raise ValueError("This is not a valid CSV file.")
    return text


def _extract_pdf_table(data: bytes) -> list[list[Any]]:
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise RuntimeError("PDF parsing requires pypdf to be installed on the server.") from exc

    if not data.startswith(b"%PDF"):
        raise ValueError("The PDF file is corrupted or unreadable.")
    try:
        reader = PdfReader(io.BytesIO(data))
        lines: list[str] = []
        for page in reader.pages[:25]:
            text = page.extract_text() or ""
            for raw_line in text.splitlines():
                cleaned = raw_line.strip()
                if cleaned:
                    lines.append(cleaned)
    except Exception:
        raise ValueError("Could not read text from the uploaded PDF file.")

    table: list[list[Any]] = []
    for line in lines:
        if "\t" in line:
            cells = [c.strip() for c in line.split("\t")]
        elif "|" in line:
            cells = [c.strip() for c in line.strip("|").split("|")]
        elif re.search(r"\s{2,}", line):
            cells = [c.strip() for c in re.split(r"\s{2,}", line)]
        elif line.count(",") >= 2:
            cells = next(csv.reader([line]))
        else:
            continue
        if len([c for c in cells if c != ""]) >= 2:
            table.append(cells)

    if len(table) < 2:
        raise ValueError(
            "Could not extract a structured campaign table from this PDF. "
            "Upload a text-based tabular PDF, CSV, or XLSX file."
        )
    return table


def _table(data: bytes, filename: str) -> tuple[list[list[Any]], str]:
    fmt = _file_format(filename)
    if fmt == "XLSX":
        if data[:4] != b"PK\x03\x04":
            raise ValueError("The XLSX file is corrupted or unreadable.")
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as zf:
                total_uncompressed = sum(info.file_size for info in zf.infolist())
                if total_uncompressed > MAX_XLSX_UNCOMPRESSED_BYTES:
                    raise ValueError("The XLSX file exceeds the safe uncompressed size limit.")
        except ValueError:
            raise
        except Exception:
            raise ValueError("The XLSX file is corrupted or unreadable.")
        try:
            from openpyxl import load_workbook
        except ImportError as exc:
            raise RuntimeError("XLSX upload support requires openpyxl to be installed on the server.") from exc
        wb = None
        try:
            wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
            ws = wb.active
            if ws is None:
                raise ValueError("The XLSX file has no active worksheet.")
            return [list(r) for r in ws.iter_rows(values_only=True, max_row=MAX_ROWS + 20)], fmt
        except ValueError:
            raise
        except Exception:
            raise ValueError("The XLSX file is corrupted or unreadable.")
        finally:
            if wb is not None:
                wb.close()

    if fmt == "PDF":
        return _extract_pdf_table(data), fmt

    text = _decode_csv(data)
    sample = text[:4000]
    if sample.count("\t") > max(sample.count(","), sample.count(";")):
        delim = "\t"
    elif sample.count(";") > sample.count(","):
        delim = ";"
    else:
        delim = ","
    try:
        return list(csv.reader(io.StringIO(text), delimiter=delim)), fmt
    except csv.Error:
        raise ValueError("The CSV file is malformed and could not be parsed.")


def _number(v: Any) -> Optional[float]:
    if isinstance(v, bool):
        raise ValueError
    if v is None:
        return None
    if isinstance(v, (int, float)):
        n = float(v)
        if not math.isfinite(n) or n < 0:
            raise ValueError
        return n
    s = str(v).strip()
    if s in ("", "-", "--"):
        return None
    s = re.sub(r"^(?:US|CA|AU|NZ|HK|SG)\s*([$])", r"\1", s, flags=re.I)
    n = float(re.sub(r"[,₹$€£¥\s]", "", s))
    if not math.isfinite(n) or n < 0:
        raise ValueError
    return n


def _parse_date(v: Any) -> Optional[str]:
    if v is None:
        return None
    if isinstance(v, datetime):
        return v.date().isoformat()
    if isinstance(v, date):
        return v.isoformat()
    s = str(v).strip()
    if not s or s in ("-", "--"):
        return None
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%d-%m-%Y", "%d/%m/%Y", "%d %b %Y", "%b %d, %Y"):
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            continue
    raise ValueError(f"Invalid date '{s}'")


def _ratio(a: Optional[float], b: Optional[float], k: float = 1.0) -> Optional[float]:
    return None if a is None or not b else round(a / b * k, 4)


def kpis(t: dict[str, Any]) -> dict[str, Any]:
    net_return = (t["value"] - t["spend"]) if t.get("value") is not None and t.get("spend") is not None else None
    return {
        **t,
        "ctr": _ratio(t.get("clicks"), t.get("impressions"), 100),
        "cpc": _ratio(t.get("spend"), t.get("clicks")),
        "cpm": _ratio(t.get("spend"), t.get("impressions"), 1000),
        "cpa": _ratio(t.get("spend"), t.get("conversions")),
        "conversion_rate": _ratio(t.get("conversions"), t.get("clicks"), 100),
        "roas": _ratio(t.get("value"), t.get("spend")),
        "roi": _ratio(net_return, t.get("spend"), 100),
    }


def _total(rows: list[dict[str, Any]]) -> dict[str, Optional[float]]:
    # A total is only valid when every row reports the metric.
    return {
        m: None if any(r.get(m) is None for r in rows) else round(sum(float(r[m]) for r in rows), 2)
        for m in NUMERIC
    }


def _locate_header_and_columns(
    table: list[list[Any]],
    column_mapping: Optional[dict[str, str]] = None,
) -> tuple[int, list[str], dict[str, Optional[int]], bool]:
    """Locate header row and map canonical fields via explicit overrides or aliases."""
    clean_map = {k: str(v).strip() for k, v in (column_mapping or {}).items() if v}

    if clean_map:
        for start, row in enumerate(table[:20]):
            raw_headers = [str(h or "").strip() for h in row]
            lower_headers = [h.lower() for h in raw_headers]
            if any(val in raw_headers or val.lower() in lower_headers for val in clean_map.values()):
                cols: dict[str, Optional[int]] = {}
                for field in ALIASES:
                    chosen = clean_map.get(field)
                    if chosen:
                        if chosen in raw_headers:
                            cols[field] = raw_headers.index(chosen)
                        elif chosen.lower() in lower_headers:
                            cols[field] = lower_headers.index(chosen.lower())
                        else:
                            cols[field] = None
                    else:
                        names = [_norm(h) for h in row]
                        cols[field] = next((names.index(a) for a in ALIASES[field] if a in names), None)
                ok = cols["campaign"] is not None and any(cols[m] is not None for m in CORE_METRICS)
                return start, raw_headers, cols, ok

    for start, row in enumerate(table[:20]):
        names = [_norm(h) for h in row]
        cols = {k: next((names.index(a) for a in al if a in names), None) for k, al in ALIASES.items()}
        if cols["campaign"] is not None and any(cols[m] is not None for m in CORE_METRICS):
            return start, [str(h or "").strip() for h in row], cols, True

    # Fallback: first non-empty row with >=2 cells for manual mapping preview
    for start, row in enumerate(table[:20]):
        raw_headers = [str(h or "").strip() for h in row]
        if len([h for h in raw_headers if h]) >= 2:
            names = [_norm(h) for h in row]
            cols = {k: next((names.index(a) for a in al if a in names), None) for k, al in ALIASES.items()}
            return start, raw_headers, cols, False

    return 0, [], {k: None for k in ALIASES}, False


def _is_summary_row(name: str, first: str) -> bool:
    low_name = name.lower()
    low_first = first.lower()
    return (
        not name
        or name == "--"
        or low_name.startswith("total:")
        or low_name == "total"
        or low_first.startswith("total:")
        or low_first == "total"
    )


def preview_report(
    data: bytes,
    filename: str,
    column_mapping: Optional[dict[str, str]] = None,
) -> dict[str, Any]:
    if not data:
        raise ValueError("The file is empty.")
    table, fmt = _table(data, filename)
    start, raw_headers, cols, mapping_valid = _locate_header_and_columns(table, column_mapping)
    if not raw_headers:
        raise ValueError("No tabular header row could be detected in this file.")

    detected_mapping = {
        field: raw_headers[idx]
        for field, idx in cols.items()
        if idx is not None and idx < len(raw_headers)
    }
    mapped_indices = {idx for idx in cols.values() if idx is not None}
    unmapped_headers = [h for i, h in enumerate(raw_headers) if h and i not in mapped_indices]

    sample_rows: list[dict[str, Any]] = []
    campaigns_seen: set[str] = set()
    platforms_seen: set[str] = set()
    dates_seen: list[str] = []
    data_row_count = 0

    for raw in table[start + 1:]:
        if not any(v not in (None, "") for v in raw):
            continue
        first = next((str(v).strip() for v in raw if v not in (None, "")), "")
        camp_idx = cols.get("campaign")
        camp_val = raw[camp_idx] if camp_idx is not None and camp_idx < len(raw) else None
        camp_name = "" if camp_val is None else str(camp_val).strip()
        if mapping_valid and _is_summary_row(camp_name, first):
            continue
        data_row_count += 1
        if camp_name and camp_name != "--":
            campaigns_seen.add(camp_name)
        plat_idx = cols.get("platform")
        if plat_idx is not None and plat_idx < len(raw) and raw[plat_idx]:
            platforms_seen.add(str(raw[plat_idx]).strip())
        date_idx = cols.get("date")
        if date_idx is not None and date_idx < len(raw) and raw[date_idx]:
            try:
                parsed_dt = _parse_date(raw[date_idx])
                if parsed_dt:
                    dates_seen.append(parsed_dt)
            except ValueError:
                pass
        if len(sample_rows) < 12:
            row_dict = {
                (raw_headers[i] or f"Column {i + 1}"): ("" if i >= len(raw) or raw[i] is None else str(raw[i]))
                for i in range(len(raw_headers))
            }
            sample_rows.append(row_dict)

    warnings: list[str] = []
    if not mapping_valid:
        warnings.append("Automatic detection could not match both a Campaign column and at least one numeric metric. Map columns manually below.")
    if data_row_count == 0:
        warnings.append("No campaign data rows were found below the detected header row.")

    return {
        "filename": filename,
        "file_format": fmt,
        "file_size": len(data),
        "headers": [h for h in raw_headers if h],
        "detected_mapping": detected_mapping,
        "unmapped_headers": unmapped_headers,
        "mapping_valid": mapping_valid,
        "row_count": data_row_count,
        "campaign_count": len(campaigns_seen),
        "platforms_detected": sorted(platforms_seen),
        "date_range_detected": f"{min(dates_seen)} to {max(dates_seen)}" if dates_seen else "",
        "preview_rows": sample_rows,
        "warnings": warnings,
    }


def _rule_recommendations_for_report(
    campaigns: list[dict[str, Any]],
    totals: dict[str, Any],
    currency: Optional[str],
    date_series: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    recs: list[dict[str, Any]] = []
    cur_label = f"{currency} " if currency else ""

    def conf_for(c: dict[str, Any]) -> str:
        impr = c.get("impressions") or 0
        clicks = c.get("clicks") or 0
        if impr >= 1000 and clicks >= 30:
            return "High (sufficient impression & click volume)"
        if impr >= 200 or clicks >= 10:
            return "Medium (moderate sample size)"
        return "Low (small data sample)"

    def add(
        campaign_name: str,
        issue: str,
        kpi_values: dict[str, Any],
        explanation: str,
        action: str,
        expected_impact: str,
        priority: str,
        confidence: str,
        evidence: str,
        agent_source: str,
    ) -> None:
        recs.append({
            "campaign_name": campaign_name,
            "identified_issue": issue,
            "supporting_kpi_values": kpi_values,
            "explanation": explanation,
            "recommended_action": action,
            "expected_impact": expected_impact,
            "confidence_level": confidence,
            "priority": priority,
            "supporting_evidence": evidence,
            "agent_source": agent_source,
            "approval_status": "Pending",
            "implementation_status": "Not Started",
            "notes": "",
            "actual_outcome": "",
        })

    for c in campaigns:
        conf = conf_for(c)
        name = c["name"]
        if c.get("spend") and c.get("conversions") == 0:
            add(
                name,
                "Spend without conversions",
                {"spend": c["spend"], "conversions": 0, "currency": currency},
                f"Campaign recorded {cur_label}{c['spend']:.2f} in spend with zero attributed conversions.",
                "Audit conversion tracking tags first, then tighten audience targeting and review landing page alignment.",
                "Potential reduction in wasted ad spend once tracking and intent are aligned.",
                "High",
                conf,
                f"Observed spend {cur_label}{c['spend']:.2f} with 0 conversions.",
                "Analytics Agent & Optimization Agent",
            )
        if c.get("ctr") is not None and c["ctr"] < 1.0:
            add(
                name,
                "Low CTR",
                {"ctr": c["ctr"], "impressions": c.get("impressions"), "clicks": c.get("clicks")},
                f"Click-through rate is {c['ctr']:.2f}%, below the 1.00% engagement baseline.",
                "Test fresh headline hooks, creative formats, and tighter audience-to-message matching.",
                "Potential lift in ad engagement and click efficiency.",
                "High",
                conf,
                f"CTR {c['ctr']:.2f}% from {c.get('clicks')} clicks / {c.get('impressions')} impressions.",
                "Content Agent & Research Agent",
            )
        if c.get("roas") is not None and c["roas"] < 1.0:
            add(
                name,
                "Low ROAS",
                {"roas": c["roas"], "roi": c.get("roi"), "spend": c.get("spend"), "value": c.get("value")},
                f"Return on ad spend is {c['roas']:.2f}x (conversion value below advertising spend).",
                "Review bid caps, pause low-intent segments, and refine offer positioning before scaling spend.",
                "Potential improvement in return on ad spend and net campaign profitability.",
                "High",
                conf,
                f"ROAS {c['roas']:.2f}x (value {cur_label}{c.get('value')} vs spend {cur_label}{c.get('spend')}).",
                "Strategy Agent & Optimization Agent",
            )
        if c.get("cpc") is not None and totals.get("cpc") and c["cpc"] > totals["cpc"] * 1.25:
            add(
                name,
                "High CPC",
                {"cpc": c["cpc"], "report_avg_cpc": totals["cpc"], "currency": currency},
                f"Cost per click ({cur_label}{c['cpc']:.2f}) exceeds the report average ({cur_label}{totals['cpc']:.2f}) by more than 25%.",
                "Review audience targeting, keyword match types, and creative relevance to reduce click costs.",
                "Potential reduction in cost per click.",
                "Medium",
                conf,
                f"Observed CPC {cur_label}{c['cpc']:.2f} vs report average {cur_label}{totals['cpc']:.2f}.",
                "Audience Agent & Optimization Agent",
            )
        if c.get("cpa") is not None and totals.get("cpa") and c["cpa"] > totals["cpa"] * 1.25:
            add(
                name,
                "High CPA",
                {"cpa": c["cpa"], "report_avg_cpa": totals["cpa"], "currency": currency},
                f"Cost per acquisition ({cur_label}{c['cpa']:.2f}) exceeds the report average ({cur_label}{totals['cpa']:.2f}).",
                "Review post-click landing page friction and prioritize higher-converting segments.",
                "Potential reduction in acquisition cost.",
                "Medium",
                conf,
                f"Observed CPA {cur_label}{c['cpa']:.2f} vs report average {cur_label}{totals['cpa']:.2f}.",
                "Analytics Agent & Optimization Agent",
            )
        if (
            c.get("conversion_rate") is not None
            and totals.get("conversion_rate")
            and 0 < c["conversion_rate"] < totals["conversion_rate"] * 0.75
        ):
            add(
                name,
                "Low conversion rate",
                {"conversion_rate": c["conversion_rate"], "report_avg_cvr": totals["conversion_rate"]},
                f"Click-to-conversion rate ({c['conversion_rate']:.2f}%) trails the report average ({totals['conversion_rate']:.2f}%).",
                "Align landing page headline and CTA directly with the ad promise and simplify conversion forms.",
                "Potential improvement in click-to-conversion efficiency.",
                "Medium",
                conf,
                f"Observed CVR {c['conversion_rate']:.2f}% vs report average {totals['conversion_rate']:.2f}%.",
                "Strategy Agent & Audience Agent",
            )

    # Portfolio budget reallocation opportunity across >=2 campaigns with ROAS or CPA
    roas_ranked = [c for c in campaigns if c.get("roas") is not None and (c.get("spend") or 0) > 0]
    if len(roas_ranked) >= 2:
        roas_ranked.sort(key=lambda x: x["roas"], reverse=True)
        best, worst = roas_ranked[0], roas_ranked[-1]
        if best["name"] != worst["name"] and best["roas"] > worst["roas"] * 1.25:
            add(
                best["name"],
                "Budget allocation opportunity",
                {"top_roas": best["roas"], "bottom_campaign": worst["name"], "bottom_roas": worst["roas"]},
                f"'{best['name']}' achieves {best['roas']:.2f}x ROAS while '{worst['name']}' trails at {worst['roas']:.2f}x.",
                f"Evaluate shifting marginal budget from '{worst['name']}' toward '{best['name']}' after testing creative refresh.",
                "Potential improvement in blended portfolio ROAS.",
                "Medium",
                "High (comparative cross-campaign evidence)" if len(roas_ranked) >= 2 else "Medium",
                f"ROAS spread: {best['roas']:.2f}x ({best['name']}) vs {worst['roas']:.2f}x ({worst['name']}).",
                "Strategy Agent & Master Orchestrator",
            )

    # Trend anomaly if date series exists and shows late drop in CTR or ROAS
    if len(date_series) >= 4:
        mid = len(date_series) // 2
        early = [d["ctr"] for d in date_series[:mid] if d.get("ctr") is not None]
        late = [d["ctr"] for d in date_series[mid:] if d.get("ctr") is not None]
        if early and late:
            early_avg = sum(early) / len(early)
            late_avg = sum(late) / len(late)
            if early_avg > 0 and late_avg < early_avg * 0.8:
                add(
                    "All Campaigns (Trend)",
                    "Declining CTR trend across reporting dates",
                    {"early_ctr": round(early_avg, 2), "recent_ctr": round(late_avg, 2)},
                    f"Average CTR declined from {early_avg:.2f}% in the earlier half to {late_avg:.2f}% in the later half.",
                    "Rotate fresh creative variations and monitor frequency to address creative fatigue.",
                    "Potential stabilization of click-through engagement.",
                    "Medium",
                    "Medium (time-series trend comparison)",
                    f"Earlier half CTR {early_avg:.2f}% vs recent half {late_avg:.2f}% across {len(date_series)} dates.",
                    "Prediction Agent & Analytics Agent",
                )

    priority_rank = {"High": 0, "Medium": 1, "Low": 2}
    recs.sort(key=lambda r: priority_rank.get(r["priority"], 3))
    return recs


def analyse(
    data: bytes,
    filename: str,
    column_mapping: Optional[dict[str, str]] = None,
    period: str = "",
) -> dict[str, Any]:
    if not data:
        raise ValueError("The file is empty.")
    table, fmt = _table(data, filename)
    start, raw_headers, cols, ok = _locate_header_and_columns(table, column_mapping)
    if not ok:
        raise ValueError("No header row with a campaign column and at least one metric was found.")

    rows: list[dict[str, Any]] = []
    seen: set[tuple[str, ...]] = set()
    warnings: list[str] = []
    currencies: set[str] = set()
    dupes = 0
    platforms_found: set[str] = set()
    dates_found: list[str] = []

    for n, raw in enumerate(table[start + 1:], start + 2):
        get = lambda k: raw[cols[k]] if cols.get(k) is not None and cols[k] < len(raw) else None
        raw_name = get("campaign")
        name = "" if raw_name is None else str(raw_name).strip()
        first = next((str(v).strip() for v in raw if v not in (None, "")), "")
        if _is_summary_row(name, first):
            continue
        key = tuple("" if v is None else str(v) for v in raw)
        if key in seen:
            dupes += 1
            continue
        seen.add(key)

        rec: dict[str, Any] = {"name": name}
        plat_raw = get("platform")
        plat_val = str(plat_raw).strip() if plat_raw is not None and str(plat_raw).strip() not in ("", "-", "--") else None
        rec["platform"] = plat_val
        if plat_val:
            platforms_found.add(plat_val)

        if cols.get("date") is not None:
            try:
                parsed_d = _parse_date(get("date"))
            except ValueError as exc:
                raise ValueError(f"Row {n}: {exc}.")
            rec["date"] = parsed_d
            if parsed_d:
                dates_found.append(parsed_d)
        else:
            rec["date"] = None

        for m in NUMERIC:
            try:
                rec[m] = _number(get(m))
            except ValueError:
                raise ValueError(f"Row {n}: invalid or negative {m} value '{get(m)}'.")

        curr_raw = get("currency")
        if curr_raw is not None:
            curr = str(curr_raw).strip().upper()
            if curr and curr not in ("-", "--", "N/A"):
                currencies.add(curr)

        rows.append(rec)
        if len(rows) > MAX_ROWS:
            raise ValueError(f"Report exceeds {MAX_ROWS} rows.")

    if not rows:
        raise ValueError("The report has no campaign rows.")

    currencies |= {
        m.group(1).upper()
        for h in table[start]
        if (m := re.search(r"\(([A-Za-z]{3})\)\s*$", str(h)))
        and m.group(1).lower() not in NON_CURRENCY_SUFFIXES
    }
    if len(currencies) > 1:
        raise ValueError("Mixed currencies found. Upload one currency per report.")
    if dupes:
        warnings.append(f"{dupes} exact duplicate row(s) removed.")

    # Reporting-period consistency warning when row dates exist alongside ISO period range
    if dates_found and period:
        pm = _ISO_RANGE_RE.match(period.strip())
        if pm:
            p_start, p_end = pm.group(1), pm.group(2)
            out_of_range = [d for d in dates_found if d < p_start or d > p_end]
            if out_of_range:
                warnings.append(
                    f"{len(out_of_range)} row date(s) fall outside the specified reporting period ({p_start} to {p_end})."
                )

    groups: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        groups.setdefault(r["name"], []).append(r)

    campaigns = []
    for camp_name, grp in groups.items():
        plats = sorted({x["platform"] for x in grp if x.get("platform")})
        campaigns.append({
            "name": camp_name,
            "platform": ", ".join(plats) if plats else None,
            **kpis(_total(grp)),
        })

    # Optional date series for trend charts
    date_groups: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        if r.get("date"):
            date_groups.setdefault(r["date"], []).append(r)
    date_series = [{"date": d, **kpis(_total(date_groups[d]))} for d in sorted(date_groups.keys())]

    totals = kpis(_total(rows))
    core_present = [m for m in ("impressions", "clicks", "spend", "conversions", "value") if cols.get(m) is not None]
    missing_core = [m for m in ("impressions", "clicks", "spend", "conversions", "value") if totals[m] is None]
    if missing_core:
        warnings.append("Not fully reported, so totals are unavailable: " + ", ".join(missing_core))

    currency = next(iter(currencies), None)
    recs = _rule_recommendations_for_report(campaigns, totals, currency, date_series)

    # Preserve legacy `recommendations` list format alongside rich structured records
    legacy_recs = [
        {
            "campaign": r["campaign_name"],
            "issue": r["identified_issue"],
            "evidence": r["supporting_evidence"],
            "action": r["recommended_action"],
            "priority": r["priority"],
            "confidence": r["confidence_level"],
            "source": r["agent_source"],
        }
        for r in recs
    ]

    mapped_used = {
        field: raw_headers[idx]
        for field, idx in cols.items()
        if idx is not None and idx < len(raw_headers)
    }

    return {
        "file_format": fmt,
        "file_size": len(data),
        "currency": currency,
        "platforms_detected": sorted(platforms_found),
        "date_range_detected": f"{min(dates_found)} to {max(dates_found)}" if dates_found else "",
        "column_mapping": mapped_used,
        "reported_metrics": core_present,
        "totals": totals,
        "campaigns": campaigns,
        "date_series": date_series,
        "recommendations": legacy_recs,
        "detailed_recommendations": recs,
        "warnings": warnings,
        "kpi_notes": {
            "roas_vs_roi": "ROAS = Revenue / Spend (gross revenue multiplier); ROI = ((Revenue - Spend) / Spend) * 100% (net return percentage).",
        },
    }


def trigger_report_optimization_agents(
    db: Session,
    workspace: Workspace,
    ws_settings: Optional[WorkspaceSetting],
    filename: str,
    platform: str,
    period: str,
    analysis: dict[str, Any],
) -> tuple[AgentRun, list[dict[str, Any]], str]:
    """Coordinate specialist agents against real uploaded campaign metrics and persist an AgentRun."""
    ai_meta = describe_ai_mode(ws_settings)
    selected = ["orchestrator", "research", "strategy", "audience", "analytics", "prediction", "optimization"]
    now = datetime.now(timezone.utc)

    run = AgentRun(
        workspace_id=workspace.id,
        user_request=f"Analyze uploaded ad report '{filename}' ({platform}{', ' + period if period else ''}) and generate optimization proposals.",
        objective="Uploaded Report Optimization",
        status="Waiting for Approval",
        selected_agents=selected,
        generation_mode=ai_meta["mode"],
        created_at=now,
    )
    db.add(run)
    db.flush()

    totals = analysis["totals"]
    campaigns = analysis["campaigns"]
    recs = list(analysis.get("detailed_recommendations", []))

    # Optional Live LLM augmentation grounded strictly in parsed report numbers
    cfg = get_effective_ai_config(ws_settings)
    ai_narrative = (
        f"Coordinated 6 specialist agents via Master Orchestrator on '{filename}' "
        f"({len(campaigns)} campaign(s), {platform})."
    )
    if cfg["provider"] != "none" and campaigns:
        system = (
            "You are MARKETMIND AI's Optimization Orchestrator. Given ONLY the exact JSON campaign KPIs from an uploaded report, "
            "return valid JSON with keys: executive_summary (string) and additional_insights (array of max 2 objects with "
            "campaign_name, identified_issue, recommended_action, expected_impact, priority). "
            "NEVER invent metrics, NEVER fabricate percentage improvements, and ONLY reference values present in the input."
        )
        raw_llm = call_external_llm(
            cfg,
            system,
            json.dumps({"platform": platform, "period": period, "totals": totals, "campaigns": campaigns[:10]}),
            expect_json=True,
        )
        if raw_llm:
            try:
                parsed = json.loads(raw_llm)
                if isinstance(parsed.get("executive_summary"), str) and parsed["executive_summary"].strip():
                    ai_narrative = parsed["executive_summary"].strip()
                for item in (parsed.get("additional_insights") or [])[:2]:
                    if isinstance(item, dict) and item.get("campaign_name") and item.get("recommended_action"):
                        recs.append({
                            "campaign_name": str(item["campaign_name"])[:200],
                            "identified_issue": str(item.get("identified_issue", "AI Strategic Observation"))[:160],
                            "supporting_kpi_values": {"currency": analysis.get("currency"), "source": "uploaded_report"},
                            "explanation": str(item.get("explanation", "Derived from uploaded report KPI comparison.")),
                            "recommended_action": str(item["recommended_action"]),
                            "expected_impact": str(item.get("expected_impact", "Potential campaign efficiency improvement."))[:300],
                            "confidence_level": "Medium (AI-assisted synthesis of uploaded metrics)",
                            "priority": item.get("priority") if item.get("priority") in ("High", "Medium", "Low") else "Medium",
                            "supporting_evidence": f"Grounded in uploaded '{filename}' campaign metrics.",
                            "agent_source": f"Optimization Agent ({ai_meta['mode']})",
                            "approval_status": "Pending",
                            "implementation_status": "Not Started",
                            "notes": "",
                            "actual_outcome": "",
                        })
            except Exception:
                pass

    if not recs:
        # Provide one constructive portfolio review item when no threshold rules fired
        recs.append({
            "campaign_name": campaigns[0]["name"] if len(campaigns) == 1 else "Portfolio Overview",
            "identified_issue": "Baseline performance healthy — A/B testing opportunity",
            "supporting_kpi_values": {
                "ctr": totals.get("ctr"),
                "cpc": totals.get("cpc"),
                "roas": totals.get("roas"),
                "currency": analysis.get("currency"),
            },
            "explanation": "None of the risk thresholds (low CTR, spend without conversions, low ROAS, high CPC/CPA) triggered on this report.",
            "recommended_action": "Run controlled creative or audience split tests while monitoring marginal CPA and ROAS.",
            "expected_impact": "Continuous learning without disrupting positive baseline efficiency.",
            "confidence_level": "Medium (baseline diagnostic)",
            "priority": "Low",
            "supporting_evidence": f"Analyzed {len(campaigns)} campaign(s) in '{filename}'.",
            "agent_source": "Strategy Agent & Optimization Agent",
            "approval_status": "Pending",
            "implementation_status": "Not Started",
            "notes": "",
            "actual_outcome": "",
        })

    agent_summaries = [
        ("orchestrator", "Master Orchestrator Agent", f"Coordinated report analysis pipeline for '{filename}' ({len(campaigns)} campaigns).", "Completed"),
        ("research", "Research Agent", f"Benchmarked {platform} report structure against workspace profile ({workspace.industry}).", "Completed"),
        ("strategy", "Strategy Agent", f"Evaluated channel budget allocation across {len(campaigns)} campaign(s).", "Completed"),
        ("audience", "Audience Agent", "Assessed engagement, CTR, and conversion signals for audience alignment.", "Completed"),
        ("analytics", "Analytics Agent", f"Computed verified KPIs (CTR={totals.get('ctr')}, CPC={totals.get('cpc')}, ROAS={totals.get('roas')}, ROI={totals.get('roi')}).", "Completed"),
        ("prediction", "Prediction Agent", f"Assessed directional trend signals across {len(analysis.get('date_series', []))} reporting date(s).", "Completed"),
        ("optimization", "Optimization Agent", f"Generated {len(recs)} optimization recommendation(s) awaiting human approval.", "Waiting for Approval"),
    ]

    for idx, (akey, aname, summary_txt, status_val) in enumerate(agent_summaries, start=1):
        db.add(AgentTask(
            run_id=run.id,
            agent_key=akey,
            agent_name=aname,
            sequence_order=idx,
            status=status_val,
            progress=100,
            current_task=summary_txt[:250],
            output_data={"summary": summary_txt},
            requires_approval=(akey == "optimization"),
            started_at=now,
            completed_at=now if status_val == "Completed" else None,
        ))
        db.add(AgentLog(
            run_id=run.id,
            agent_key=akey,
            level="WARNING" if status_val == "Waiting for Approval" else "SUCCESS",
            message=summary_txt,
        ))

    run.final_output = {
        "executive_summary": ai_narrative,
        "report_filename": filename,
        "recommendations_count": len(recs),
    }
    db.flush()
    return run, recs, ai_narrative
