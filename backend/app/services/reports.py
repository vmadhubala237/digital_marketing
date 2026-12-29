import csv
import io
from xml.sax.saxutils import escape
from datetime import datetime, timezone
from typing import Any
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle


def _cell(v: Any) -> Any:
    """Stop spreadsheet apps executing user text as a formula."""
    return "'" + v if isinstance(v, str) and v.startswith(("=", "+", "-", "@", "\t", "\r")) else v


def build_csv_from_analytics(analytics: dict[str, Any]) -> str:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Campaign", "Platform", "Type", "Status", "Budget", "Spend",
        "Budget Util %", "Impressions", "Reach", "Clicks", "Engagements",
        "CTR %", "Eng Rate %", "CPC", "CPM", "Conversions", "Conv Rate %",
        "CPA", "Revenue", "ROAS", "ROI %", "Data Type"
    ])
    for c in analytics.get("campaigns", []):
        m = c["metrics"]
        writer.writerow([
            _cell(c["name"]), _cell(c["platform"]), _cell(c["campaign_type"]), c["status"],
            c["budget"], m["spend"], c["budget_utilization"],
            m["impressions"], m["reach"], m["clicks"], m["engagements"],
            m["ctr"], m["engagement_rate"], m["cpc"], m["cpm"],
            m["conversions"], m["conversion_rate"], m["cpa"],
            m["revenue"], m["roas"], m["roi"],
            "Simulated Demo Data" if c.get("is_demo") else "Workspace Data",
        ])
    return output.getvalue()


def build_csv_for_report(report_title: str, report_type: str, snapshot: dict[str, Any]) -> str:
    if snapshot.get("campaigns"):
        return build_csv_from_analytics(snapshot)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Report", _cell(report_title)])
    writer.writerow(["Type", report_type])
    writer.writerow(["Generated At", datetime.now(timezone.utc).isoformat()])
    writer.writerow([])
    writer.writerow(["Section", "Key", "Value"])
    for k, v in snapshot.items():
        if isinstance(v, list):
            for idx, item in enumerate(v):
                writer.writerow([k, f"item_{idx+1}", str(item)])
        elif isinstance(v, dict):
            for sk, sv in v.items():
                writer.writerow([k, sk, str(sv)])
        else:
            writer.writerow([k, "", str(v)])
    return output.getvalue()


def build_pdf_for_report(
    report_title: str,
    report_type: str,
    workspace_name: str,
    summary: str,
    snapshot: dict[str, Any],
    is_demo: bool = False,
) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=0.6 * inch,
        leftMargin=0.6 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "MMTitle", parent=styles["Heading1"], textColor=colors.HexColor("#101827"), fontSize=18, spaceAfter=6
    )
    sub_style = ParagraphStyle(
        "MMSub", parent=styles["Normal"], textColor=colors.HexColor("#475569"), fontSize=9.5, spaceAfter=12
    )
    h2_style = ParagraphStyle(
        "MMH2", parent=styles["Heading2"], textColor=colors.HexColor("#0f766e"), fontSize=12, spaceBefore=12, spaceAfter=6
    )
    body_style = ParagraphStyle("MMBody", parent=styles["Normal"], fontSize=9.5, leading=13.5, textColor=colors.HexColor("#1e293b"))

    story = []
    story.append(Paragraph("MARKETMIND AI — Marketing Intelligence Report", title_style))
    badge_txt = " | Includes Simulated Demo Data" if is_demo else " | Workspace Data"
    story.append(Paragraph(
        f"<b>{escape(report_title)}</b><br/>Workspace: {escape(workspace_name)} | Category: {report_type} | Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}{badge_txt}",
        sub_style,
    ))
    story.append(Paragraph("Executive Summary", h2_style))
    story.append(Paragraph(escape(summary or "No summary available."), body_style))
    story.append(Spacer(1, 10))

    kpis = snapshot.get("kpis")
    if isinstance(kpis, dict):
        story.append(Paragraph("Core Performance KPIs", h2_style))
        kpi_rows = [
            ["Metric", "Value", "Metric", "Value"],
            ["Total Campaigns", str(kpis.get("total_campaigns", 0)), "Active Campaigns", str(kpis.get("active_campaigns", 0))],
            ["Impressions", f"{kpis.get('impressions', 0):,}", "Reach", f"{kpis.get('reach', 0):,}"],
            ["Clicks", f"{kpis.get('clicks', 0):,}", "CTR", f"{kpis.get('ctr', 0)}%"],
            ["Engagement Rate", f"{kpis.get('engagement_rate', 0)}%", "Conversions", f"{kpis.get('conversions', 0):,}"],
            ["CPC", f"${kpis.get('cpc', 0):.2f}", "CPA", f"${kpis.get('cpa', 0):.2f}"],
            ["Total Spend", f"${kpis.get('spend', 0):,.2f}", "Revenue", f"${kpis.get('revenue', 0):,.2f}"],
            ["ROAS", f"{kpis.get('roas', 0)}x", "ROI", f"{kpis.get('roi', 0)}%"],
        ]
        t = Table(kpi_rows, colWidths=[1.75 * inch, 1.85 * inch, 1.75 * inch, 1.85 * inch])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#101827")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(t)

    campaigns = snapshot.get("campaigns")
    if isinstance(campaigns, list) and campaigns:
        story.append(Paragraph("Campaign Breakdown", h2_style))
        c_rows = [["Campaign", "Platform", "Status", "Spend", "Conv", "CTR", "ROAS"]]
        for c in campaigns[:15]:
            m = c.get("metrics", {})
            c_rows.append([
                c.get("name", "")[:30],
                c.get("platform", ""),
                c.get("status", ""),
                f"${m.get('spend', 0):,.0f}",
                str(m.get("conversions", 0)),
                f"{m.get('ctr', 0)}%",
                f"{m.get('roas', 0)}x",
            ])
        ct = Table(c_rows, colWidths=[2.3 * inch, 0.9 * inch, 0.8 * inch, 0.9 * inch, 0.65 * inch, 0.75 * inch, 0.75 * inch])
        ct.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#273449")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(ct)

    items = snapshot.get("items")
    if isinstance(items, list) and items:
        story.append(Paragraph("Report Details", h2_style))
        for item in items[:20]:
            if isinstance(item, dict):
                label = item.get("title") or item.get("name") or "Record"
                detail = item.get("summary") or item.get("description") or item.get("suggested_improvement") or item.get("content_strategy") or ""
                story.append(Paragraph(f"<b>{escape(str(label))}</b>: {escape(str(detail)[:320])}", body_style))
                story.append(Spacer(1, 4))

    doc.build(story)
    return buffer.getvalue()


def build_csv_for_campaign_report(report_meta: dict[str, Any], analysis: dict[str, Any]) -> str:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Report File", _cell(report_meta.get("filename", ""))])
    writer.writerow(["Platform", _cell(report_meta.get("platform", ""))])
    writer.writerow(["Reporting Period", _cell(report_meta.get("period", "") or "Not specified")])
    writer.writerow(["Currency", _cell(analysis.get("currency") or "Not stated")])
    writer.writerow([])
    writer.writerow([
        "Campaign", "Platform", "Impressions", "Clicks", "Spend", "Conversions",
        "Conv. Value", "Reach", "Engagements", "Leads", "CTR %", "CPC", "CPM", "CPA", "CVR %", "ROAS", "ROI %",
    ])
    for c in analysis.get("campaigns", []):
        writer.writerow([
            _cell(c.get("name", "")),
            _cell(c.get("platform") or ""),
            c.get("impressions"),
            c.get("clicks"),
            c.get("spend"),
            c.get("conversions"),
            c.get("value"),
            c.get("reach"),
            c.get("engagements"),
            c.get("leads"),
            c.get("ctr"),
            c.get("cpc"),
            c.get("cpm"),
            c.get("cpa"),
            c.get("conversion_rate"),
            c.get("roas"),
            c.get("roi"),
        ])
    return output.getvalue()


def build_pdf_for_campaign_report(
    report_meta: dict[str, Any],
    workspace_name: str,
    analysis: dict[str, Any],
    recommendations: list[dict[str, Any]],
) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=0.55 * inch,
        leftMargin=0.55 * inch,
        topMargin=0.55 * inch,
        bottomMargin=0.55 * inch,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("CRTitle", parent=styles["Heading1"], textColor=colors.HexColor("#101827"), fontSize=17, spaceAfter=6)
    sub_style = ParagraphStyle("CRSub", parent=styles["Normal"], textColor=colors.HexColor("#475569"), fontSize=9.2, spaceAfter=10)
    h2_style = ParagraphStyle("CRH2", parent=styles["Heading2"], textColor=colors.HexColor("#0f766e"), fontSize=11.5, spaceBefore=10, spaceAfter=5)
    body_style = ParagraphStyle("CRBody", parent=styles["Normal"], fontSize=8.8, leading=12.5, textColor=colors.HexColor("#1e293b"))

    def fmt(v: Any) -> str:
        return "N/A" if v is None else (f"{v:,.2f}" if isinstance(v, float) else str(v))

    totals = analysis.get("totals", {})
    story = [
        Paragraph("MARKETMIND AI — Ad Report Optimization Analysis", title_style),
        Paragraph(
            f"<b>File:</b> {escape(str(report_meta.get('filename', '')))} ({escape(str(report_meta.get('file_format', 'CSV')))}) | "
            f"<b>Workspace:</b> {escape(workspace_name)}<br/>"
            f"<b>Platform:</b> {escape(str(report_meta.get('platform', '')))} | "
            f"<b>Period:</b> {escape(str(report_meta.get('period') or 'Not specified'))} | "
            f"<b>Currency:</b> {escape(str(analysis.get('currency') or 'Not stated'))}",
            sub_style,
        ),
    ]
    if report_meta.get("ai_summary"):
        story.append(Paragraph("AI Orchestrator Summary", h2_style))
        story.append(Paragraph(escape(str(report_meta["ai_summary"])), body_style))

    story.append(Paragraph("Aggregated KPI Summary", h2_style))
    kpi_rows = [
        ["Metric", "Value", "Metric", "Value"],
        ["Impressions", fmt(totals.get("impressions")), "Clicks", fmt(totals.get("clicks"))],
        ["Spend", fmt(totals.get("spend")), "Conversions", fmt(totals.get("conversions"))],
        ["Conv. Value", fmt(totals.get("value")), "CTR %", fmt(totals.get("ctr"))],
        ["CPC", fmt(totals.get("cpc")), "CPM", fmt(totals.get("cpm"))],
        ["CPA", fmt(totals.get("cpa")), "CVR %", fmt(totals.get("conversion_rate"))],
        ["ROAS", fmt(totals.get("roas")), "ROI %", fmt(totals.get("roi"))],
    ]
    kt = Table(kpi_rows, colWidths=[1.75 * inch, 1.85 * inch, 1.75 * inch, 1.85 * inch])
    kt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#101827")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.2),
        ("GRID", (0, 0), (-1, -1), 0.45, colors.HexColor("#cbd5e1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(kt)

    campaigns = analysis.get("campaigns", [])
    if campaigns:
        story.append(Paragraph("Campaign Breakdown", h2_style))
        c_rows = [["Campaign", "Impr.", "Clicks", "Spend", "Conv.", "CTR%", "CPC", "ROAS"]]
        for c in campaigns[:20]:
            c_rows.append([
                str(c.get("name", ""))[:28],
                fmt(c.get("impressions")),
                fmt(c.get("clicks")),
                fmt(c.get("spend")),
                fmt(c.get("conversions")),
                fmt(c.get("ctr")),
                fmt(c.get("cpc")),
                fmt(c.get("roas")),
            ])
        ct = Table(c_rows, colWidths=[2.1 * inch, 0.72 * inch, 0.65 * inch, 0.8 * inch, 0.65 * inch, 0.72 * inch, 0.72 * inch, 0.72 * inch])
        ct.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#273449")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7.8),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
            ("TOPPADDING", (0, 0), (-1, -1), 3.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ]))
        story.append(ct)

    if recommendations:
        story.append(Paragraph("Optimization Recommendations & Approval Status", h2_style))
        for rec in recommendations[:20]:
            story.append(Paragraph(
                f"<b>[{escape(str(rec.get('priority', 'Medium')))} | {escape(str(rec.get('approval_status', 'Pending')))}] "
                f"{escape(str(rec.get('campaign_name', '')))} — {escape(str(rec.get('identified_issue', '')))}</b><br/>"
                f"Evidence: {escape(str(rec.get('supporting_evidence', '')))}<br/>"
                f"Action: {escape(str(rec.get('recommended_action', '')))}<br/>"
                f"Expected Impact: {escape(str(rec.get('expected_impact', '')))} | Confidence: {escape(str(rec.get('confidence_level', '')))}",
                body_style,
            ))
            story.append(Spacer(1, 5))

    doc.build(story)
    return buffer.getvalue()
