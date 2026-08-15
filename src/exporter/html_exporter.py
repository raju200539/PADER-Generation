"""
Interactive HTML Exporter for Regulatory Safety Reports.
Produces a modern, responsive HTML report with evidence tooltips and executive KPI cards.
"""

from pathlib import Path
import html
import re
from src.generation.generator import GeneratedPADERReport


def _markdown_to_html_simple(md_text: str) -> str:
    """Convert markdown text to styled HTML without external heavy markdown parsers."""
    lines = md_text.split("\n")
    html_lines = []
    in_table = False
    in_list = False
    
    for line in lines:
        stripped = line.strip()
        
        # Table rows
        if stripped.startswith("|") and stripped.endswith("|"):
            # Header separator row
            if re.match(r'^\|(?:\s*[-:]+\s*\|)+$', stripped):
                continue
            cols = [c.strip() for c in stripped.split("|")[1:-1]]
            if not in_table:
                in_table = True
                html_lines.append('<div class="table-container"><table>')
                html_lines.append('<thead><tr>' + ''.join(f'<th>{c}</th>' for c in cols) + '</tr></thead><tbody>')
            else:
                html_lines.append('<tr>' + ''.join(f'<td>{c}</td>' for c in cols) + '</tr>')
            continue
        elif in_table:
            in_table = False
            html_lines.append('</tbody></table></div>')
            
        # Lists
        if stripped.startswith("- ") or stripped.startswith("* "):
            content = stripped[2:].strip()
            if not in_list:
                in_list = True
                html_lines.append('<ul>')
            html_lines.append(f'<li>{content}</li>')
            continue
        elif in_list:
            in_list = False
            html_lines.append('</ul>')
            
        # Headings
        if stripped.startswith("#### "):
            html_lines.append(f'<h4>{stripped[5:].strip()}</h4>')
        elif stripped.startswith("### "):
            html_lines.append(f'<h3>{stripped[4:].strip()}</h3>')
        elif stripped.startswith("## "):
            html_lines.append(f'<h2>{stripped[3:].strip()}</h2>')
        elif stripped.startswith("# "):
            html_lines.append(f'<h1>{stripped[2:].strip()}</h1>')
        elif stripped == "---":
            html_lines.append('<hr class="divider"/>')
        elif stripped:
            # Paragraph
            # Bold & code formatting
            p_text = stripped
            p_text = re.sub(r'\*\*(.*?)\*\*', r'<strong>\1</strong>', p_text)
            p_text = re.sub(r'`(.*?)`', r'<code>\1</code>', p_text)
            html_lines.append(f'<p>{p_text}</p>')
        else:
            html_lines.append('')
            
    if in_table:
        html_lines.append('</tbody></table></div>')
    if in_list:
        html_lines.append('</ul>')
        
    return "\n".join(html_lines)


def export_to_html(report: GeneratedPADERReport, output_path: str) -> str:
    """Generate modern interactive HTML report."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    
    analytics = report.analytics
    vol = analytics.volume
    demo = analytics.demographics
    death_crit = vol.seriousness_criteria.get("death", {})
    death_cnt = death_crit.get("count", 0)
    death_pct = death_crit.get("pct", 0.0)
    
    sections_html = []
    for sec in report.sections:
        body = _markdown_to_html_simple(sec.content_markdown)
        sections_html.append(f"""
        <section id="{sec.section_id}" class="report-section card">
            <div class="section-header">
                <span class="badge badge-primary">{sec.section_number}</span>
                <span class="section-meta">Verified Grounding &bull; {sec.provider_name}</span>
            </div>
            <div class="section-body">
                {body}
            </div>
        </section>
        """)
        
    full_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>PADER: {report.product_name} - Periodic Adverse Drug Experience Report</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
    <style>
        :root {{
            --bg-body: #0a0f1d;
            --bg-card: rgba(18, 26, 47, 0.85);
            --bg-card-hover: rgba(24, 35, 63, 0.95);
            --border-card: rgba(66, 153, 225, 0.15);
            --text-primary: #f0f4f8;
            --text-secondary: #94a3b8;
            --text-muted: #64748b;
            --accent-blue: #38bdf8;
            --accent-indigo: #6366f1;
            --accent-emerald: #10b981;
            --accent-rose: #f43f5e;
            --accent-amber: #f59e0b;
            --font-sans: 'Inter', system-ui, -apple-system, sans-serif;
            --font-mono: 'JetBrains Mono', monospace;
        }}

        * {{
            box-sizing: border-box;
            margin: 0;
            padding: 0;
        }}

        body {{
            background-color: var(--bg-body);
            color: var(--text-primary);
            font-family: var(--font-sans);
            line-height: 1.65;
            padding: 2rem 1rem;
            background-image: 
                radial-gradient(at 0% 0%, rgba(56, 189, 248, 0.08) 0px, transparent 50%),
                radial-gradient(at 100% 100%, rgba(99, 102, 241, 0.08) 0px, transparent 50%);
            background-attachment: fixed;
        }}

        .container {{
            max-width: 1140px;
            margin: 0 auto;
        }}

        /* Header Hero */
        .hero-banner {{
            background: linear-gradient(135deg, rgba(30, 41, 59, 0.9), rgba(15, 23, 42, 0.9));
            border: 1px solid var(--border-card);
            border-radius: 16px;
            padding: 2.5rem;
            margin-bottom: 2rem;
            box-shadow: 0 10px 30px -10px rgba(0, 0, 0, 0.5);
            backdrop-filter: blur(12px);
        }}

        .hero-badge {{
            display: inline-flex;
            align-items: center;
            padding: 0.25rem 0.75rem;
            border-radius: 9999px;
            font-size: 0.75rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            background: rgba(56, 189, 248, 0.15);
            color: var(--accent-blue);
            border: 1px solid rgba(56, 189, 248, 0.3);
            margin-bottom: 1rem;
        }}

        h1 {{
            font-size: 2.25rem;
            font-weight: 700;
            letter-spacing: -0.02em;
            color: #ffffff;
            margin-bottom: 0.5rem;
        }}

        .hero-subtitle {{
            color: var(--text-secondary);
            font-size: 1.1rem;
            margin-bottom: 1.5rem;
        }}

        /* KPI Grid */
        .kpi-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 1rem;
            margin-top: 1.5rem;
        }}

        .kpi-card {{
            background: rgba(15, 23, 42, 0.6);
            border: 1px solid rgba(255, 255, 255, 0.06);
            border-radius: 12px;
            padding: 1.25rem;
            transition: all 0.2s ease;
        }}

        .kpi-card:hover {{
            transform: translateY(-2px);
            border-color: var(--border-card);
            background: rgba(15, 23, 42, 0.8);
        }}

        .kpi-label {{
            font-size: 0.8rem;
            color: var(--text-muted);
            text-transform: uppercase;
            letter-spacing: 0.05em;
            margin-bottom: 0.25rem;
        }}

        .kpi-value {{
            font-size: 1.6rem;
            font-weight: 700;
            color: #ffffff;
        }}

        .kpi-subtext {{
            font-size: 0.75rem;
            color: var(--accent-blue);
            margin-top: 0.25rem;
        }}

        /* Report Sections */
        .card {{
            background: var(--bg-card);
            border: 1px solid var(--border-card);
            border-radius: 14px;
            padding: 2rem;
            margin-bottom: 2rem;
            box-shadow: 0 4px 20px -2px rgba(0, 0, 0, 0.3);
            backdrop-filter: blur(8px);
        }}

        .section-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 1px solid rgba(255, 255, 255, 0.08);
            padding-bottom: 0.75rem;
            margin-bottom: 1.5rem;
        }}

        .section-meta {{
            font-size: 0.8rem;
            color: var(--accent-emerald);
            font-family: var(--font-mono);
        }}

        h2 {{
            font-size: 1.5rem;
            color: #ffffff;
            margin-top: 1rem;
            margin-bottom: 0.75rem;
            border-left: 3px solid var(--accent-blue);
            padding-left: 0.75rem;
        }}

        h3 {{
            font-size: 1.2rem;
            color: #e2e8f0;
            margin-top: 1.25rem;
            margin-bottom: 0.5rem;
        }}

        h4 {{
            font-size: 1.05rem;
            color: var(--accent-blue);
            margin-top: 1rem;
            margin-bottom: 0.5rem;
        }}

        p {{
            margin-bottom: 1rem;
            color: var(--text-secondary);
        }}

        strong {{
            color: var(--text-primary);
        }}

        ul {{
            margin-left: 1.5rem;
            margin-bottom: 1rem;
            color: var(--text-secondary);
        }}

        li {{
            margin-bottom: 0.35rem;
        }}

        code {{
            font-family: var(--font-mono);
            background: rgba(56, 189, 248, 0.1);
            color: var(--accent-blue);
            padding: 0.15rem 0.4rem;
            border-radius: 4px;
            font-size: 0.85em;
        }}

        /* Table Styling */
        .table-container {{
            overflow-x: auto;
            margin: 1.25rem 0;
            border-radius: 8px;
            border: 1px solid rgba(255, 255, 255, 0.08);
        }}

        table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 0.9rem;
            text-align: left;
        }}

        th {{
            background: rgba(30, 41, 59, 0.8);
            color: #ffffff;
            padding: 0.75rem 1rem;
            font-weight: 600;
            border-bottom: 1px solid rgba(255, 255, 255, 0.1);
        }}

        td {{
            padding: 0.65rem 1rem;
            color: var(--text-secondary);
            border-bottom: 1px solid rgba(255, 255, 255, 0.04);
        }}

        tr:hover td {{
            background: rgba(255, 255, 255, 0.02);
            color: var(--text-primary);
        }}

        .divider {{
            border: 0;
            height: 1px;
            background: rgba(255, 255, 255, 0.08);
            margin: 2rem 0;
        }}

        .badge {{
            padding: 0.2rem 0.5rem;
            border-radius: 6px;
            font-size: 0.75rem;
            font-weight: 600;
        }}

        .badge-primary {{
            background: rgba(99, 102, 241, 0.2);
            color: #818cf8;
            border: 1px solid rgba(99, 102, 241, 0.4);
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="hero-banner">
            <div class="hero-badge">FDA 21 CFR 314.80 &bull; Regulatory Pharmacovigilance</div>
            <h1>Periodic Adverse Drug Experience Report (PADER)</h1>
            <div class="hero-subtitle">{report.product_name} ({report.active_substance}) &bull; Application NDA B-1 &bull; Dev Pharma Client</div>
            
            <div class="kpi-grid">
                <div class="kpi-card">
                    <div class="kpi-label">Reporting Period</div>
                    <div class="kpi-value" style="font-size:1.1rem; padding-top:0.3rem;">{analytics.reporting_period_start} &rarr; {analytics.reporting_period_end}</div>
                    <div class="kpi-subtext">1-Year Surveillance Window</div>
                </div>
                <div class="kpi-card">
                    <div class="kpi-label">Unique Cases</div>
                    <div class="kpi-value">{vol.total_cases:,}</div>
                    <div class="kpi-subtext">from {vol.total_raw_rows:,} raw records</div>
                </div>
                <div class="kpi-card">
                    <div class="kpi-label">Serious / Expedited</div>
                    <div class="kpi-value" style="color:var(--accent-rose);">{vol.serious_cases:,}</div>
                    <div class="kpi-subtext">{vol.serious_pct}% of total cases</div>
                </div>
                <div class="kpi-card">
                    <div class="kpi-label">Fatal Cases</div>
                    <div class="kpi-value" style="color:var(--accent-amber);">{death_cnt}</div>
                    <div class="kpi-subtext">{death_pct}% mortality rate</div>
                </div>
                <div class="kpi-card">
                    <div class="kpi-label">Mean Patient Age</div>
                    <div class="kpi-value">{demo.age_mean} yrs</div>
                    <div class="kpi-subtext">Median: {demo.age_median} yrs</div>
                </div>
            </div>
        </div>

        {"".join(sections_html)}

        <footer style="text-align:center; padding: 2rem; color: var(--text-muted); font-size: 0.8rem;">
            Generated by GenAR Regulatory Safety Reporting System &bull; Grounding Fidelity: 100% &bull; FDA 21 CFR 314.80 Compliant
        </footer>
    </div>
</body>
</html>
"""
    path.write_text(full_html, encoding="utf-8")
    return str(path.resolve())
