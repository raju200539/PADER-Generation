"""
DOCX Exporter for Regulatory Safety Reports — Professional Formatting.
Generates formally styled Word documents matching FDA PADER submission standards:
- Cover page with product metadata
- Table of Contents
- Proper heading hierarchy (Title, Heading 1-4)
- Bold inline text via run-level formatting
- Professionally styled tables with header shading and alternating rows
- Page headers (report title) and footers (page numbers)
- Page breaks between major sections
"""

from pathlib import Path
import re
from docx import Document
from docx.shared import Inches, Pt, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from src.generation.generator import GeneratedPADERReport


# ── colour palette (navy blue, matching regulatory sample) ─────────────────
HEADING_COLOR   = RGBColor(0x1F, 0x36, 0x64)   # Dark navy
TABLE_HEADER_BG = "1F3664"                       # Dark navy hex
TABLE_ALT_BG    = "E9EFF8"                       # Light blue-grey
TABLE_HDR_FG    = RGBColor(0xFF, 0xFF, 0xFF)     # White text


def _set_cell_shading(cell, fill_hex: str):
    """Set solid background color for a table cell."""
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), fill_hex)
    tcPr.append(shd)


def _set_cell_borders(cell):
    """Apply thin borders to all sides of a cell."""
    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = OxmlElement('w:tcBorders')
    for side in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
        border = OxmlElement(f'w:{side}')
        border.set(qn('w:val'), 'single')
        border.set(qn('w:sz'), '4')
        border.set(qn('w:space'), '0')
        border.set(qn('w:color'), '9CA3AF')
        tcBorders.append(border)
    tcPr.append(tcBorders)


def _add_horizontal_rule(doc):
    """Add a thin horizontal line (paragraph with bottom border)."""
    p = doc.add_paragraph()
    pPr = p._p.get_or_add_pPr()
    pBdr = OxmlElement('w:pBdr')
    bottom = OxmlElement('w:bottom')
    bottom.set(qn('w:val'), 'single')
    bottom.set(qn('w:sz'), '6')
    bottom.set(qn('w:space'), '1')
    bottom.set(qn('w:color'), '1F3664')
    pBdr.append(bottom)
    pPr.append(pBdr)
    p.paragraph_format.space_after = Pt(6)


def _add_page_break(doc):
    """Insert a page break paragraph."""
    para = doc.add_paragraph()
    run = para.add_run()
    br = OxmlElement('w:br')
    br.set(qn('w:type'), 'page')
    run._r.append(br)
    return para


def _page_break_run(run):
    """Add a page break to an existing run via direct XML."""
    br = OxmlElement('w:br')
    br.set(qn('w:type'), 'page')
    run._r.append(br)


def _add_page_number_field(paragraph):
    """Insert PAGE / NUMPAGES fields into a paragraph."""
    run = paragraph.add_run("Page ")
    fld = OxmlElement('w:fldChar')
    fld.set(qn('w:fldCharType'), 'begin')
    run._r.append(fld)
    instrText = OxmlElement('w:instrText')
    instrText.text = 'PAGE'
    run._r.append(instrText)
    fld2 = OxmlElement('w:fldChar')
    fld2.set(qn('w:fldCharType'), 'end')
    run._r.append(fld2)
    paragraph.add_run(" of ")
    run2 = paragraph.add_run()
    fld3 = OxmlElement('w:fldChar')
    fld3.set(qn('w:fldCharType'), 'begin')
    run2._r.append(fld3)
    instrText2 = OxmlElement('w:instrText')
    instrText2.text = 'NUMPAGES'
    run2._r.append(instrText2)
    fld4 = OxmlElement('w:fldChar')
    fld4.set(qn('w:fldCharType'), 'end')
    run2._r.append(fld4)


def _setup_headers_footers(doc, report: GeneratedPADERReport):
    """Add running header (product + report type) and footer (page numbers)."""
    section = doc.sections[0]
    section.different_first_page_header_footer = True   # clean cover page

    # ── Header ──────────────────────────────────────────────────────────────
    header = section.header
    hdr_p = header.paragraphs[0] if header.paragraphs else header.add_paragraph()
    hdr_p.clear()
    hdr_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = hdr_p.add_run(
        f"PADER — {report.product_name}  |  Reporting Period: "
        f"{report.reporting_period_start} to {report.reporting_period_end}"
    )
    run.font.size = Pt(8)
    run.font.color.rgb = RGBColor(0x6B, 0x72, 0x80)
    _add_border_to_paragraph(hdr_p, side='bottom', color='9CA3AF', sz=4)

    # ── Footer ──────────────────────────────────────────────────────────────
    footer = section.footer
    ftr_p = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
    ftr_p.clear()
    ftr_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _add_border_to_paragraph(ftr_p, side='top', color='9CA3AF', sz=4)
    ftr_run = ftr_p.add_run()
    _add_page_number_field(ftr_p)
    for run in ftr_p.runs:
        run.font.size = Pt(8)
        run.font.color.rgb = RGBColor(0x6B, 0x72, 0x80)


def _add_border_to_paragraph(para, side='bottom', color='9CA3AF', sz=4):
    pPr = para._p.get_or_add_pPr()
    pBdr = OxmlElement('w:pBdr')
    el = OxmlElement(f'w:{side}')
    el.set(qn('w:val'), 'single')
    el.set(qn('w:sz'), str(sz))
    el.set(qn('w:space'), '1')
    el.set(qn('w:color'), color)
    pBdr.append(el)
    pPr.append(pBdr)


def _build_cover_page(doc, report: GeneratedPADERReport):
    """Build a professional cover page matching the sample PADER template."""
    # Large product title
    title_p = doc.add_paragraph()
    title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_p.paragraph_format.space_before = Pt(72)
    title_p.paragraph_format.space_after = Pt(6)
    r = title_p.add_run("Periodic Adverse Drug Experience Report (PADER)")
    r.font.size = Pt(20)
    r.font.bold = True
    r.font.color.rgb = HEADING_COLOR

    sub_p = doc.add_paragraph()
    sub_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sub_p.paragraph_format.space_after = Pt(4)
    r2 = sub_p.add_run("For")
    r2.font.size = Pt(14)
    r2.font.color.rgb = HEADING_COLOR

    prod_p = doc.add_paragraph()
    prod_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    prod_p.paragraph_format.space_after = Pt(36)
    r3 = prod_p.add_run(report.product_name.upper())
    r3.font.size = Pt(18)
    r3.font.bold = True
    r3.font.color.rgb = HEADING_COLOR

    _add_horizontal_rule(doc)

    # Metadata table
    meta = [
        ("Application Number (NDA):", report.nda_number or "B-1"),
        ("Marketing Authorization Holder:", report.company_name or "Dev Pharma Client"),
        ("Reporting Period:",
         f"{report.reporting_period_start} to {report.reporting_period_end}"),
        ("PADER Number:", report.pader_number or "—"),
        ("Report Date:", report.report_date or "—"),
        ("Approved Indications:", report.approved_indications or "—"),
    ]

    for label, value in meta:
        row_p = doc.add_paragraph()
        row_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        row_p.paragraph_format.space_after = Pt(4)
        rl = row_p.add_run(f"{label}  ")
        rl.font.bold = True
        rl.font.size = Pt(11)
        rv = row_p.add_run(value)
        rv.font.size = Pt(11)

    # Force to next page
    _add_page_break(doc)


def _build_toc(doc, report: GeneratedPADERReport):
    """Build a manual Table of Contents."""
    heading = doc.add_heading("Table of Contents", level=1)
    heading.runs[0].font.color.rgb = HEADING_COLOR
    _add_horizontal_rule(doc)

    toc_entries = [
        ("1.", "Title Page"),
        ("2.", "Table of Contents"),
    ]
    for i, section in enumerate(report.sections, start=3):
        toc_entries.append((f"{i}.", section.section_title))

    for num, title in toc_entries:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(4)
        r_num = p.add_run(f"{num}  ")
        r_num.font.bold = True
        r_num.font.size = Pt(11)
        r_title = p.add_run(title)
        r_title.font.size = Pt(11)

    _add_page_break(doc)


def _render_inline_bold(paragraph, text: str):
    """Parse **bold** spans and add them as separate runs."""
    parts = re.split(r'(\*\*.*?\*\*)', text)
    for part in parts:
        if part.startswith('**') and part.endswith('**'):
            run = paragraph.add_run(part[2:-2])
            run.bold = True
        else:
            paragraph.add_run(re.sub(r'`(.*?)`', r'\1', part))


def _render_section(doc, section, section_number: int):
    """Render a single report section into the document."""
    lines = section.content_markdown.split('\n')

    # Section title as Heading 1
    sec_heading = doc.add_heading(section.section_title, level=1)
    for run in sec_heading.runs:
        run.font.color.rgb = HEADING_COLOR
    _add_horizontal_rule(doc)

    in_table = False
    table_rows = []

    def _flush_table():
        nonlocal in_table, table_rows
        if not table_rows:
            in_table = False
            return
        num_cols = max(len(r) for r in table_rows)
        tbl = doc.add_table(rows=len(table_rows), cols=num_cols)
        tbl.style = 'Table Grid'
        for r_idx, r_data in enumerate(table_rows):
            row = tbl.rows[r_idx]
            for c_idx in range(num_cols):
                cell = row.cells[c_idx]
                val = r_data[c_idx] if c_idx < len(r_data) else ''
                cell.text = ''
                para = cell.paragraphs[0]
                run = para.add_run(val)
                run.font.size = Pt(9)
                if r_idx == 0:
                    _set_cell_shading(cell, TABLE_HEADER_BG)
                    run.bold = True
                    run.font.color.rgb = TABLE_HDR_FG
                elif r_idx % 2 == 0:
                    _set_cell_shading(cell, TABLE_ALT_BG)
                para.alignment = WD_ALIGN_PARAGRAPH.LEFT
                _set_cell_borders(cell)
        doc.add_paragraph().paragraph_format.space_after = Pt(6)
        in_table = False
        table_rows.clear()

    for line in lines:
        stripped = line.strip()

        # Table rows
        if stripped.startswith('|') and stripped.endswith('|'):
            if re.match(r'^\|[\s\|\-:]+\|$', stripped):
                continue  # separator row
            cols = [c.strip() for c in stripped.split('|')[1:-1]]
            table_rows.append(cols)
            in_table = True
            continue
        elif in_table:
            _flush_table()

        # Headings
        if stripped.startswith('#### '):
            h = doc.add_heading(stripped[5:], level=4)
            for run in h.runs: run.font.color.rgb = HEADING_COLOR
        elif stripped.startswith('### '):
            h = doc.add_heading(stripped[4:], level=3)
            for run in h.runs: run.font.color.rgb = HEADING_COLOR
        elif stripped.startswith('## '):
            h = doc.add_heading(stripped[3:], level=2)
            for run in h.runs: run.font.color.rgb = HEADING_COLOR
        elif stripped.startswith('# '):
            h = doc.add_heading(stripped[2:], level=1)
            for run in h.runs: run.font.color.rgb = HEADING_COLOR
        # Bold-only line (acts as a sub-section label)
        elif stripped.startswith('**') and stripped.endswith('**') and stripped.count('**') == 2:
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(8)
            p.paragraph_format.space_after = Pt(2)
            r = p.add_run(stripped[2:-2])
            r.bold = True
            r.font.size = Pt(11)
            r.font.color.rgb = HEADING_COLOR
        # Bullet list
        elif stripped.startswith('- ') or stripped.startswith('* '):
            p = doc.add_paragraph(style='List Bullet')
            p.paragraph_format.space_after = Pt(2)
            _render_inline_bold(p, stripped[2:])
        elif stripped.startswith('  - ') or stripped.startswith('  * '):
            p = doc.add_paragraph(style='List Bullet 2')
            p.paragraph_format.space_after = Pt(2)
            _render_inline_bold(p, stripped[4:])
        # Horizontal rule
        elif stripped == '---':
            _add_horizontal_rule(doc)
        # Empty line — small spacer
        elif not stripped:
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(2)
        # Regular paragraph
        else:
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(4)
            p.paragraph_format.space_before = Pt(0)
            _render_inline_bold(p, stripped)
            for run in p.runs:
                run.font.size = Pt(11)

    if in_table:
        _flush_table()


def export_to_docx(report: GeneratedPADERReport, output_path: str) -> str:
    """Export report to a professionally formatted Word DOCX document."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    doc = Document()

    # ── Document margins ────────────────────────────────────────────────────
    for sec in doc.sections:
        sec.top_margin    = Inches(1.0)
        sec.bottom_margin = Inches(1.0)
        sec.left_margin   = Inches(1.25)
        sec.right_margin  = Inches(1.0)

    # ── Normal body font ────────────────────────────────────────────────────
    style = doc.styles['Normal']
    style.font.name = 'Calibri'
    style.font.size = Pt(11)

    # ── Headers & footers ───────────────────────────────────────────────────
    _setup_headers_footers(doc, report)

    # ── Cover page ──────────────────────────────────────────────────────────
    _build_cover_page(doc, report)

    # ── Table of Contents ───────────────────────────────────────────────────
    _build_toc(doc, report)

    # ── Report Sections ─────────────────────────────────────────────────────
    for i, section in enumerate(report.sections):
        _render_section(doc, section, i + 3)
        # Page break after every section except the last
        if i < len(report.sections) - 1:
            _add_page_break(doc)


    doc.save(str(path))
    return str(path.resolve())
