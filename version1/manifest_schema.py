"""
Version 1 Declarative Report Manifest Schema.
Enables configuring new report types (PADER, PSUR, PBRER, DSUR, CSR) entirely via YAML/JSON.
"""

from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field


class GroundingPolicy(BaseModel):
    """Grounding and verification rules for a section."""
    strict_numerical_matching: bool = True
    allowable_rounding_tolerance: float = 0.08
    prohibited_phrases: List[str] = Field(default_factory=lambda: [
        "proves that",
        "conclusively demonstrates",
        "confirmed new safety hazard",
        "proven causal signal"
    ])
    mandatory_negative_statement: Optional[str] = None


class SectionManifest(BaseModel):
    """Declarative specification for a single report section."""
    section_id: str
    section_number: str
    title: str
    required_analyses: List[str] = Field(
        description="Keys of analysis modules needed by this section (e.g. 'volume', 'demographics', 'reactions')"
    )
    prompt_template: str = Field(description="Jinja2 or python format prompt template")
    generation_rules: List[str] = Field(default_factory=list, description="Section-specific constraints")
    grounding_policy: GroundingPolicy = Field(default_factory=GroundingPolicy)
    output_subsections: List[str] = Field(default_factory=list)


class ReportManifest(BaseModel):
    """
    Declarative specification for an entire regulatory report type.
    Decouples report structure and evidence dependencies from code.
    """
    report_type_id: str = Field(description="Unique identifier (e.g. 'pader', 'psur', 'dsur')")
    report_name: str = Field(description="Human readable name (e.g. 'Periodic Safety Update Report')")
    regulatory_framework: str = Field(description="e.g. 'FDA 21 CFR 314.80', 'ICH E2C(R2)', 'ICH E2F'")
    required_data_sources: List[str] = Field(
        default_factory=lambda: ["icsr_cases"],
        description="Data sources required by the report (e.g. 'icsr_cases', 'exposure_data', 'label_ccds')"
    )
    sections: List[SectionManifest]
    metadata_fields: Dict[str, str] = Field(default_factory=dict)
