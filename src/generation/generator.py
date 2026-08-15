"""
Report Generator Orchestrator.
Manages the end-to-end multi-section report authoring pipeline.
"""

from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
from pydantic import BaseModel, Field

from src.ingestion.schema import ICSRCase
from src.analytics.models import FullReportAnalytics
from src.prompts.packet_builder import get_section_prompt_and_packet
from src.generation.providers import BaseLLMProvider, get_provider


class GeneratedSection(BaseModel):
    """Represents a generated report section with underlying evidence packet and audit metadata."""
    section_id: str
    section_number: str
    title: str
    content_markdown: str
    evidence_packet: Dict[str, Any]
    provider_name: str
    is_approved: bool = True
    reviewer_notes: Optional[str] = None
    generated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    @property
    def section_title(self) -> str:
        """Alias for title — used by DOCX and PDF exporters."""
        return self.title


class GeneratedPADERReport(BaseModel):
    """Complete generated PADER report artifact."""
    product_name: str
    active_substance: str
    nda_number: str = "B-1"
    company_name: str = "Dev Pharma Client"
    reporting_period_start: str
    reporting_period_end: str
    pader_number: str = "PADER-FDA-Y0AHP"
    report_date: Optional[str] = None
    approved_indications: str = "Management of hypertension and heart failure with reduced ejection fraction."
    version: str = "1.0 (Final Authoring)"
    sections: List[GeneratedSection]
    analytics: FullReportAnalytics
    generated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    provider_used: str


class ReportGenerator:
    """Orchestrates generation of all regulatory PADER sections."""
    
    def __init__(self, provider: Optional[BaseLLMProvider] = None):
        self.provider = provider or get_provider("mock")

    def generate_report(self, analytics: FullReportAnalytics, cases: List[ICSRCase]) -> GeneratedPADERReport:
        """Generate all sections of the PADER report."""
        sections: List[GeneratedSection] = []
        
        # Section 1: Header / Title Page & Reporting Period
        header_content = (
            f"# Periodic Adverse Drug Experience Report (PADER)\n\n"
            f"**Product:** {analytics.product_name} ({analytics.active_substance})\n"
            f"**Application Number (NDA):** B-1\n"
            f"**Marketing Authorization Holder:** Dev Pharma Client\n"
            f"**Reporting Period:** {analytics.reporting_period_start} to {analytics.reporting_period_end}\n"
            f"**Report Type:** Annual PADER (21 CFR 314.80)\n"
            f"**PADER Number:** PADER-FDA-Y0AHP\n"
            f"**Report Date:** {datetime.now(timezone.utc).strftime('%Y-%m-%d')}\n"
            f"**Approved Indications:** Management of hypertension and heart failure with reduced ejection fraction.\n\n"
            f"---\n\n"
            f"This report summarizes post-marketing adverse drug experience data for {analytics.product_name} "
            f"({analytics.active_substance}) for the reporting interval "
            f"{analytics.reporting_period_start} to {analytics.reporting_period_end}, "
            f"submitted in accordance with FDA 21 CFR 314.80.\n"
        )
        sections.append(GeneratedSection(
            section_id="header",
            section_number="1",
            title="1. Reporting Period & Administrative Information",
            content_markdown=header_content,
            evidence_packet={"period_start": analytics.reporting_period_start, "period_end": analytics.reporting_period_end},
            provider_name=self.provider.name
        ))
        
        # Section sequence to generate with AI
        section_configs = [
            ("narrative_summary", "2", "2. Narrative Summary and Analysis"),
            ("summary_analysis", "3", "3. Summary Analysis of Cases"),
            ("reaction_analysis", "4", "4. Reaction / Adverse Event Analysis"),
            ("serious_cases", "5", "5. Serious Cases / 15-Day Alerts"),
            ("trends_observations", "6", "6. Trends and Important Observations"),
            ("history_actions", "7", "7. History of Safety-Related Actions"),
        ]
        
        for sec_id, sec_num, sec_title in section_configs:
            prompt_data = get_section_prompt_and_packet(sec_id, analytics)
            generated_text = self.provider.generate(
                system_prompt=prompt_data["system_prompt"],
                user_prompt=prompt_data["user_prompt"]
            )
            
            sections.append(GeneratedSection(
                section_id=sec_id,
                section_number=sec_num,
                title=sec_title,
                content_markdown=generated_text,
                evidence_packet=prompt_data["evidence_packet"],
                provider_name=self.provider.name
            ))
            
        # Section 8: Case Index / Listing
        case_index_content = self._build_case_index_listing(cases)
        sections.append(GeneratedSection(
            section_id="case_index",
            section_number="8",
            title="8. Case Index / Line Listing",
            content_markdown=case_index_content,
            evidence_packet={"total_cases_indexed": len(cases)},
            provider_name="Deterministic Line-Listing Indexer"
        ))
        
        return GeneratedPADERReport(
            product_name=analytics.product_name,
            active_substance=analytics.active_substance,
            reporting_period_start=analytics.reporting_period_start,
            reporting_period_end=analytics.reporting_period_end,
            report_date=datetime.now(timezone.utc).strftime('%Y-%m-%d'),
            sections=sections,
            analytics=analytics,
            provider_used=self.provider.name
        )

    def _build_case_index_listing(self, cases: List[ICSRCase], max_display: int = 50) -> str:
        """Construct structured case listing table."""
        total_cases = len(cases)
        lines = [
            "### 8.1 Structured Line Listing of Individual Case Safety Reports\n",
            f"A total of **{total_cases:,} unique ICSR cases** were registered during the reporting interval. "
            f"The following structured line listing provides representative indexed case entries to enable direct regulatory "
            f"traceability from aggregate statistics to individual case data (displaying first {min(max_display, total_cases)} indexed cases):\n",
            "| Case ID | Receipt Date | Age / Sex | Country | Serious | Seriousness Criteria | Top Reaction (MedDRA PT) | Worst Outcome |",
            "|---|---|---|---|---|---|---|---|"
        ]
        
        for c in cases[:max_display]:
            age_sex = f"{int(c.patient_age) if c.patient_age else 'Unk'} / {(c.patient_sex or 'Unk')[:1].upper()}"
            country = (c.occur_country or c.primarysource_country or "Unknown").title()
            serious_str = "Yes" if c.is_serious else "No"
            
            crit = []
            if c.seriousness_death: crit.append("Death")
            if c.seriousness_lifethreatening: crit.append("Life-Threat")
            if c.seriousness_hospitalization: crit.append("Hosp")
            if c.seriousness_disabling: crit.append("Disab")
            if c.seriousness_congenital_anomali: crit.append("Congen")
            if c.seriousness_other: crit.append("Other")
            crit_str = ", ".join(crit) if crit else "None"
            
            top_pt = c.reactions[0].preferred_term if c.reactions else "None"
            if len(c.reactions) > 1:
                top_pt += f" (+{len(c.reactions)-1})"
                
            outcome_str = c.worst_outcome.title()
            
            lines.append(f"| `{c.safetyreportid}` | {c.receivedate or 'N/A'} | {age_sex} | {country} | {serious_str} | {crit_str} | {top_pt} | {outcome_str} |")
            
        if total_cases > max_display:
            lines.append(f"\n*... and {total_cases - max_display:,} additional individual case safety reports indexed in regulatory safety archive.*")
            
        return "\n".join(lines)
