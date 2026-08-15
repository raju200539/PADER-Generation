"""
Markdown Exporter for Regulatory Safety Reports.
Produces clean, structured GitHub Flavored Markdown documents.
"""

from pathlib import Path
from src.generation.generator import GeneratedPADERReport


def export_to_markdown(report: GeneratedPADERReport, output_path: str) -> str:
    """Export report document to Markdown file."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    
    parts = []
    for section in report.sections:
        if section.section_id != "header":
            # Check if section text already starts with the section title
            first_chunk = section.content_markdown[:120].lower()
            if section.title.lower() not in first_chunk and section.section_id not in first_chunk:
                parts.append(f"## {section.title}\n\n")
        parts.append(section.content_markdown)
        parts.append("\n\n---\n\n")
        
    full_markdown = "".join(parts).rstrip("\n\n---\n\n") + "\n"
    path.write_text(full_markdown, encoding="utf-8")
    return str(path.resolve())


