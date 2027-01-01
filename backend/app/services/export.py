"""Export scraped data in multiple formats."""

import csv
import io
import json
import logging
import os
from typing import Any, Dict, List, Optional

from app.core.config import settings

logger = logging.getLogger(__name__)


def export_json(data: Dict[str, Any], pretty: bool = True) -> str:
    """Export data as JSON string."""
    return json.dumps(data, indent=2 if pretty else None, default=str)


def export_csv(
    extracted_data: Dict[str, List[Dict[str, Any]]],
    pages: List[Dict[str, Any]],
) -> str:
    """Export extracted data as CSV."""
    output = io.StringIO()

    # Flatten extracted data
    all_fields = set()
    rows = []

    for page_url, fields in extracted_data.items():
        row = {"url": page_url}
        for field in fields:
            name = field.get("field_name", "value")
            value = field.get("field_value", "")
            all_fields.add(name)
            row[name] = value
        rows.append(row)

    # If no extracted data, use page data
    if not rows:
        all_fields = {"url", "title", "word_count", "status_code"}
        rows = [
            {
                "url": p.get("url", ""),
                "title": p.get("title", ""),
                "word_count": p.get("word_count", 0),
                "status_code": p.get("status_code", 0),
            }
            for p in pages
        ]

    fieldnames = ["url"] + sorted(all_fields - {"url"})
    writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow(row)

    return output.getvalue()


def export_excel(
    extracted_data: Dict[str, List[Dict[str, Any]]],
    pages: List[Dict[str, Any]],
    analysis: List[Dict[str, Any]],
    filepath: str,
) -> str:
    """Export data as Excel file with multiple sheets."""
    try:
        import openpyxl
    except ImportError:
        raise ImportError("openpyxl not installed. Install with: pip install openpyxl")

    wb = openpyxl.Workbook()

    # Pages sheet
    ws_pages = wb.active
    ws_pages.title = "Pages"
    ws_pages.append(["URL", "Title", "Word Count", "Status Code"])
    for page in pages:
        ws_pages.append([
            page.get("url", ""),
            page.get("title", ""),
            page.get("word_count", 0),
            page.get("status_code", 0),
        ])

    # Extracted Data sheet
    ws_data = wb.create_sheet("Extracted Data")
    ws_data.append(["Page URL", "Field Name", "Field Value", "Method", "Confidence"])
    for page_url, fields in extracted_data.items():
        for field in fields:
            ws_data.append([
                page_url,
                field.get("field_name", ""),
                field.get("field_value", ""),
                field.get("extraction_method", ""),
                field.get("confidence", ""),
            ])

    # Analysis sheet
    ws_analysis = wb.create_sheet("Analysis")
    ws_analysis.append(["Type", "Data"])
    for item in analysis:
        ws_analysis.append([
            item.get("analysis_type", ""),
            json.dumps(item.get("result_data", {}), default=str)[:32000],
        ])

    # Auto-width columns
    for ws in wb.worksheets:
        for col in ws.columns:
            max_length = 0
            col_letter = col[0].column_letter
            for cell in col:
                try:
                    if cell.value:
                        max_length = max(max_length, len(str(cell.value)))
                except Exception:
                    pass
            ws.column_dimensions[col_letter].width = min(max_length + 2, 60)

    wb.save(filepath)
    return filepath


def export_markdown(
    job: Dict[str, Any],
    pages: List[Dict[str, Any]],
    extracted_data: Dict[str, List[Dict[str, Any]]],
    analysis: List[Dict[str, Any]],
) -> str:
    """Export data as Markdown report."""
    lines = []
    lines.append(f"# SmartScrape Report")
    lines.append(f"")
    lines.append(f"**URL:** {job.get('url', '')}")
    lines.append(f"**Job Type:** {job.get('job_type', 'single')}")
    lines.append(f"**Pages Scraped:** {job.get('pages_scraped', 0)}")
    lines.append(f"**Date:** {job.get('created_at', '')}")
    lines.append(f"")

    # Pages
    lines.append(f"## Scraped Pages")
    lines.append(f"")
    lines.append(f"| URL | Title | Words |")
    lines.append(f"|-----|-------|-------|")
    for page in pages:
        title = page.get("title", "—")
        words = page.get("word_count", 0)
        url = page.get("url", "")
        lines.append(f"| {url} | {title} | {words} |")
    lines.append(f"")

    # Extracted Data
    if extracted_data:
        lines.append(f"## Extracted Data")
        lines.append(f"")
        for page_url, fields in extracted_data.items():
            lines.append(f"### {page_url}")
            lines.append(f"")
            for field in fields:
                name = field.get("field_name", "value")
                value = field.get("field_value", "")
                lines.append(f"- **{name}:** {value}")
            lines.append(f"")

    # Analysis
    for item in analysis:
        atype = item.get("analysis_type", "").title()
        data = item.get("result_data", {})

        lines.append(f"## {atype} Analysis")
        lines.append(f"")

        if atype.lower() == "summary":
            lines.append(data.get("summary", ""))
            lines.append(f"")
        elif atype.lower() == "ner":
            entities = data.get("entities", [])
            if entities:
                lines.append(f"| Entity | Type | Count |")
                lines.append(f"|--------|------|-------|")
                for e in entities[:30]:
                    lines.append(f"| {e['text']} | {e['label']} | {e['count']} |")
                lines.append(f"")
        else:
            lines.append(f"```json")
            lines.append(json.dumps(data, indent=2, default=str)[:5000])
            lines.append(f"```")
            lines.append(f"")

    return "\n".join(lines)


def export_pdf(
    job: Dict[str, Any],
    pages: List[Dict[str, Any]],
    extracted_data: Dict[str, List[Dict[str, Any]]],
    analysis: List[Dict[str, Any]],
    filepath: str,
) -> str:
    """Export data as PDF report."""
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import inch
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
        from reportlab.lib import colors
    except ImportError:
        raise ImportError("reportlab not installed. Install with: pip install reportlab")

    doc = SimpleDocTemplate(filepath, pagesize=letter)
    styles = getSampleStyleSheet()
    story = []

    # Title
    title_style = ParagraphStyle(
        "CustomTitle", parent=styles["Title"], fontSize=18, spaceAfter=12
    )
    story.append(Paragraph("SmartScrape Report", title_style))
    story.append(Spacer(1, 0.2 * inch))

    # Job info
    story.append(Paragraph(f"<b>URL:</b> {job.get('url', '')}", styles["Normal"]))
    story.append(Paragraph(f"<b>Pages:</b> {job.get('pages_scraped', 0)}", styles["Normal"]))
    story.append(Paragraph(f"<b>Date:</b> {job.get('created_at', '')}", styles["Normal"]))
    story.append(Spacer(1, 0.3 * inch))

    # Pages table
    story.append(Paragraph("Scraped Pages", styles["Heading2"]))
    table_data = [["URL", "Title", "Words"]]
    for page in pages[:50]:
        table_data.append([
            page.get("url", "")[:60],
            page.get("title", "—")[:40],
            str(page.get("word_count", 0)),
        ])

    if len(table_data) > 1:
        t = Table(table_data, colWidths=[3 * inch, 2.5 * inch, 1 * inch])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
        ]))
        story.append(t)
        story.append(Spacer(1, 0.3 * inch))

    # Summary analysis
    for item in analysis:
        if item.get("analysis_type") == "summary":
            data = item.get("result_data", {})
            story.append(Paragraph("Summary", styles["Heading2"]))
            summary_text = data.get("summary", "No summary available.")
            story.append(Paragraph(summary_text, styles["Normal"]))
            story.append(Spacer(1, 0.2 * inch))

    doc.build(story)
    return filepath


async def save_export(
    job_id: str,
    format: str,
    content: str,
) -> str:
    """Save export content to file."""
    os.makedirs(settings.export_dir, exist_ok=True)

    ext_map = {"json": "json", "csv": "csv", "markdown": "md", "excel": "xlsx", "pdf": "pdf"}
    ext = ext_map.get(format, "txt")
    filepath = os.path.join(settings.export_dir, f"{job_id}.{ext}")

    if format in ("excel", "pdf"):
        # Already saved by export function
        return filepath

    mode = "w"
    with open(filepath, mode, encoding="utf-8") as f:
        f.write(content)

    return filepath
