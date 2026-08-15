"""
PDF Exporter for Regulatory Safety Reports.
Uses ReportLab to produce a fully formatted, print-ready PDF that matches
the FDA PADER sample document structure:
  - Professional cover page
  - Table of Contents
  - Running header + footer with page numbers
  - Styled section headings and body text
  - Formatted tables with navy header shading and alternating rows
  - Page breaks between major sections
"""

from pathlib import Path
import re
from typing import List, Tuple

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT
from reportlab.platypus import (
    BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer,
    Table, TableStyle, PageBreak, HRFlowable, KeepTogether
)
from reportlab.platypus.flowables import HRFlowable
from reportlab.lib.colors import HexColor, white, black

from src.generation.generator import GeneratedPADERReport


# ── Colour palette ─────────────────────────────────────────────────────────
NAVY       = HexColor('#1F3664')
LIGHT_BLUE = HexColor('#E9EFF8')
MID_GREY   = HexColor('#6B7280')
LINE_GREY  = HexColor('#9CA3AF')
WHITE      = white


# ── Page canvas callbacks (header / footer) ────────────────────────────────
def _make_canvas_callback(product_name, period_start, period_end):
    def _on_page(canvas, doc):
        canvas.saveState()
        page_num = doc.page
        w, h = letter

        # Skip header/footer on cover page
        if page_num == 1:
            canvas.restoreState()
            return

        # ── Header ──────────────────────────────────────────────────────────
        canvas.setStrokeColor(LINE_GREY)
        canvas.setLineWidth(0.5)
        canvas.line(inch, h - 0.65 * inch, w - inch, h - 0.65 * inch)

        canvas.setFont('Helvetica', 8)
        canvas.setFillColor(MID_GREY)
        left_text = f"PADER — {product_name}"
        right_text = f"Period: {period_start} to {period_end}"
        canvas.drawString(inch, h - 0.55 * inch, left_text)
        canvas.drawRightString(w - inch, h - 0.55 * inch, right_text)

        # ── Footer ──────────────────────────────────────────────────────────
        canvas.line(inch, 0.65 * inch, w - inch, 0.65 * inch)
        canvas.setFillColor(MID_GREY)
        canvas.drawCentredString(w / 2, 0.4 * inch, f"Page {page_num}")
        canvas.drawString(inch, 0.4 * inch, "FDA 21 CFR 314.80 — CONFIDENTIAL")

        canvas.restoreState()

    return _on_page


# ── Style definitions ──────────────────────────────────────────────────────
def _build_styles():
    base = getSampleStyleSheet()

    styles = {
        'cover_title': ParagraphStyle(
            'cover_title',
            fontName='Helvetica-Bold',
            fontSize=22,
            textColor=NAVY,
            alignment=TA_CENTER,
            spaceAfter=6,
        ),
        'cover_sub': ParagraphStyle(
            'cover_sub',
            fontName='Helvetica',
            fontSize=14,
            textColor=NAVY,
            alignment=TA_CENTER,
            spaceAfter=4,
        ),
        'cover_product': ParagraphStyle(
            'cover_product',
            fontName='Helvetica-Bold',
            fontSize=18,
            textColor=NAVY,
            alignment=TA_CENTER,
            spaceAfter=30,
        ),
        'cover_meta_label': ParagraphStyle(
            'cover_meta_label',
            fontName='Helvetica-Bold',
            fontSize=11,
            textColor=NAVY,
            alignment=TA_CENTER,
            spaceAfter=4,
        ),
        'cover_meta_value': ParagraphStyle(
            'cover_meta_value',
            fontName='Helvetica',
            fontSize=11,
            textColor=black,
            alignment=TA_CENTER,
            spaceAfter=8,
        ),
        'h1': ParagraphStyle(
            'h1',
            fontName='Helvetica-Bold',
            fontSize=16,
            textColor=NAVY,
            spaceBefore=12,
            spaceAfter=4,
            leading=20,
        ),
        'h2': ParagraphStyle(
            'h2',
            fontName='Helvetica-Bold',
            fontSize=13,
            textColor=NAVY,
            spaceBefore=10,
            spaceAfter=3,
            leading=16,
        ),
        'h3': ParagraphStyle(
            'h3',
            fontName='Helvetica-Bold',
            fontSize=11,
            textColor=NAVY,
            spaceBefore=8,
            spaceAfter=2,
            leading=14,
        ),
        'h4': ParagraphStyle(
            'h4',
            fontName='Helvetica-BoldOblique',
            fontSize=11,
            textColor=NAVY,
            spaceBefore=6,
            spaceAfter=2,
        ),
        'body': ParagraphStyle(
            'body',
            fontName='Helvetica',
            fontSize=10.5,
            textColor=black,
            leading=15,
            spaceAfter=5,
            spaceBefore=0,
        ),
        'bold_label': ParagraphStyle(
            'bold_label',
            fontName='Helvetica-Bold',
            fontSize=11,
            textColor=NAVY,
            spaceBefore=8,
            spaceAfter=2,
        ),
        'bullet': ParagraphStyle(
            'bullet',
            fontName='Helvetica',
            fontSize=10.5,
            leftIndent=18,
            bulletIndent=6,
            leading=14,
            spaceAfter=2,
        ),
        'toc_entry': ParagraphStyle(
            'toc_entry',
            fontName='Helvetica',
            fontSize=11,
            leading=18,
            spaceAfter=3,
        ),
        'toc_title': ParagraphStyle(
            'toc_title',
            fontName='Helvetica-Bold',
            fontSize=16,
            textColor=NAVY,
            spaceBefore=12,
            spaceAfter=8,
        ),
    }
    return styles


def _md_to_rl_markup(text: str) -> str:
    """Convert **bold** and `code` markdown to ReportLab XML markup. Strips link syntax."""
    # Strip markdown hyperlinks [text](#anchor) -> text
    text = re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', text)
    text = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', text)
    text = re.sub(r'`(.*?)`', r'<font face="Courier">\1</font>', text)
    # Escape bare ampersands not part of entities
    text = re.sub(r'&(?!amp;|lt;|gt;|#)', '&amp;', text)
    return text


def _build_table_flowable(rows: List[List[str]]) -> Table:
    """Build a styled ReportLab Table from parsed markdown rows."""
    if not rows:
        return None

    num_cols = max(len(r) for r in rows)
    # Pad rows to equal width
    data = [r + [''] * (num_cols - len(r)) for r in rows]

    col_width = (letter[0] - 2.25 * inch) / num_cols

    tbl = Table(data, colWidths=[col_width] * num_cols, repeatRows=1)

    style_cmds = [
        # Header row
        ('BACKGROUND',   (0, 0), (-1, 0),  NAVY),
        ('TEXTCOLOR',    (0, 0), (-1, 0),  WHITE),
        ('FONTNAME',     (0, 0), (-1, 0),  'Helvetica-Bold'),
        ('FONTSIZE',     (0, 0), (-1, 0),  9),
        ('ALIGN',        (0, 0), (-1, 0),  'CENTER'),
        ('VALIGN',       (0, 0), (-1, -1), 'MIDDLE'),
        # Body rows
        ('FONTNAME',     (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE',     (0, 1), (-1, -1), 9),
        ('ALIGN',        (0, 1), (-1, -1), 'LEFT'),
        # Alternating row shading
        *[('BACKGROUND', (0, i), (-1, i), LIGHT_BLUE)
          for i in range(2, len(data), 2)],
        # Borders
        ('GRID',         (0, 0), (-1, -1), 0.5, LINE_GREY),
        ('BOX',          (0, 0), (-1, -1), 0.75, NAVY),
        # Padding
        ('TOPPADDING',   (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING',(0, 0), (-1, -1), 4),
        ('LEFTPADDING',  (0, 0), (-1, -1), 5),
        ('RIGHTPADDING', (0, 0), (-1, -1), 5),
    ]
    tbl.setStyle(TableStyle(style_cmds))
    return tbl


def _parse_section_flowables(section, styles) -> List:
    """Convert one report section's markdown content into ReportLab flowables."""
    flowables = []
    lines = section.content_markdown.split('\n')

    in_table = False
    table_rows = []

    def flush_table():
        nonlocal in_table, table_rows
        tbl = _build_table_flowable(table_rows)
        if tbl:
            flowables.append(Spacer(1, 6))
            flowables.append(tbl)
            flowables.append(Spacer(1, 8))
        in_table = False
        table_rows.clear()

    for line in lines:
        stripped = line.strip()

        # Table row
        if stripped.startswith('|') and stripped.endswith('|'):
            if re.match(r'^\|[\s\|\-:]+\|$', stripped):
                continue
            cols = [c.strip() for c in stripped.split('|')[1:-1]]
            table_rows.append(cols)
            in_table = True
            continue
        elif in_table:
            flush_table()

        # Headings — strip markdown links too
        if stripped.startswith('#### '):
            heading_text = re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', stripped[5:])
            flowables.append(Paragraph(heading_text, styles['h4']))
        elif stripped.startswith('### '):
            heading_text = re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', stripped[4:])
            flowables.append(Paragraph(heading_text, styles['h3']))
        elif stripped.startswith('## '):
            heading_text = re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', stripped[3:])
            flowables.append(Paragraph(heading_text, styles['h2']))
        elif stripped.startswith('# '):
            heading_text = re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', stripped[2:])
            flowables.append(Paragraph(heading_text, styles['h1']))
        # Bold-only line (sub-section label)
        elif stripped.startswith('**') and stripped.endswith('**') and stripped.count('**') == 2:
            flowables.append(Paragraph(stripped[2:-2], styles['bold_label']))
        # Bullet
        elif stripped.startswith('- ') or stripped.startswith('* '):
            txt = _md_to_rl_markup(stripped[2:])
            flowables.append(Paragraph(f'• {txt}', styles['bullet']))
        elif stripped.startswith('  - ') or stripped.startswith('  * '):
            txt = _md_to_rl_markup(stripped[4:])
            flowables.append(Paragraph(f'  – {txt}', styles['bullet']))
        # HR
        elif stripped == '---':
            flowables.append(Spacer(1, 4))
            flowables.append(HRFlowable(width='100%', thickness=0.75, color=NAVY))
            flowables.append(Spacer(1, 4))
        elif not stripped:
            flowables.append(Spacer(1, 4))
        else:
            txt = _md_to_rl_markup(stripped)
            flowables.append(Paragraph(txt, styles['body']))

    if in_table:
        flush_table()

    return flowables


def export_to_pdf(report: GeneratedPADERReport, output_path: str) -> str:
    """Export report to a professionally formatted PDF document."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    styles = _build_styles()
    w, h = letter
    margin = inch

    # ── Page template ────────────────────────────────────────────────────────
    content_frame = Frame(
        margin, margin,
        w - 2 * margin, h - 2 * margin,
        topPadding=20, bottomPadding=20,
        id='main_frame'
    )
    on_page = _make_canvas_callback(
        report.product_name,
        report.reporting_period_start,
        report.reporting_period_end
    )
    page_template = PageTemplate(id='main', frames=[content_frame], onPage=on_page)

    doc = BaseDocTemplate(
        str(path),
        pagesize=letter,
        pageTemplates=[page_template],
        title=f"PADER — {report.product_name}",
        author="GenAR Regulatory Safety Reporting System",
        subject="Periodic Adverse Drug Experience Report (21 CFR 314.80)",
    )

    story = []

    # ── Cover page ────────────────────────────────────────────────────────────
    story.append(Spacer(1, 1.5 * inch))
    story.append(Paragraph("Periodic Adverse Drug Experience", styles['cover_title']))
    story.append(Paragraph("Report (PADER)", styles['cover_title']))
    story.append(Spacer(1, 6))
    story.append(Paragraph("For", styles['cover_sub']))
    story.append(Spacer(1, 4))
    story.append(Paragraph(report.product_name.upper(), styles['cover_product']))
    story.append(Spacer(1, 12))
    story.append(HRFlowable(width='60%', thickness=1.5, color=NAVY, hAlign='CENTER'))
    story.append(Spacer(1, 20))

    meta_rows = [
        ("Application Number (NDA):", report.nda_number or "B-1"),
        ("Marketing Authorization Holder:", report.company_name or "Dev Pharma Client"),
        ("Reporting Period:", f"{report.reporting_period_start} to {report.reporting_period_end}"),
        ("PADER Number:", report.pader_number or "—"),
        ("Report Date:", report.report_date or "—"),
        ("Approved Indications:", report.approved_indications or "—"),
    ]
    for label, value in meta_rows:
        story.append(Paragraph(f'<b>{label}</b>  {value}', styles['cover_meta_value']))

    story.append(PageBreak())

    # ── Table of Contents ────────────────────────────────────────────────────
    story.append(Paragraph("Table of Contents", styles['toc_title']))
    story.append(HRFlowable(width='100%', thickness=0.75, color=NAVY))
    story.append(Spacer(1, 12))

    toc_entries = [("1.", "Title Page"), ("2.", "Table of Contents")]
    for i, sec in enumerate(report.sections, start=3):
        # Strip any leading "N. " prefix from the section title to avoid double-numbering
        clean_title = re.sub(r'^\d+\.\s+', '', sec.section_title)
        toc_entries.append((f"{i}.", clean_title))
    for num, title in toc_entries:
        story.append(Paragraph(f'<b>{num}</b>  {title}', styles['toc_entry']))

    story.append(PageBreak())

    # ── Report Sections ───────────────────────────────────────────────────────
    for i, section in enumerate(report.sections):
        # Section heading
        story.append(Paragraph(section.section_title, styles['h1']))
        story.append(HRFlowable(width='100%', thickness=0.75, color=NAVY))
        story.append(Spacer(1, 6))

        # Section body
        story.extend(_parse_section_flowables(section, styles))

        if i < len(report.sections) - 1:
            story.append(PageBreak())

    doc.build(story)
    return str(path.resolve())
