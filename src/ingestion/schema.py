"""
Schema definitions for ICSR (Individual Case Safety Report) data.
Supports validation, type coercion, and deduplication for regulatory pharmacovigilance datasets.
"""

from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime


class ICSRReaction(BaseModel):
    """Represents an individual adverse event reaction coded with MedDRA."""
    preferred_term: str = Field(description="MedDRA Preferred Term (PT)")
    outcome: str = Field(default="unknown", description="Outcome of the adverse reaction")
    meddra_version: Optional[str] = Field(default=None, description="MedDRA version used")


class ICSRCase(BaseModel):
    """
    Represents a single unique ICSR safety report (deduplicated by safetyreportid).
    One case may contain multiple reactions, drugs, or narrative records.
    """
    safetyreportid: int = Field(description="Unique safety report identifier")
    safetyreportversion: int = Field(default=1, description="Version of the safety report")
    
    # Dates
    receivedate: Optional[str] = Field(default=None, description="Date first received (YYYYMMDD)")
    receiptdate: Optional[str] = Field(default=None, description="Most recent date received (YYYYMMDD)")
    report_date: Optional[datetime] = Field(default=None, description="Parsed report date")
    
    # Demographics
    patient_sex: Optional[str] = Field(default=None, description="Patient sex (female, male, unknown)")
    patient_age: Optional[float] = Field(default=None, description="Patient onset age")
    patient_age_unit: Optional[str] = Field(default=None, description="Patient age unit (e.g., 801 for years)")
    patient_weight: Optional[float] = Field(default=None, description="Patient weight in kg")
    occur_country: Optional[str] = Field(default=None, description="Country where the event occurred")
    primarysource_country: Optional[str] = Field(default=None, description="Country of primary reporter")
    
    # Reporter & Source
    report_type: Optional[str] = Field(default=None, description="e.g. spontaneous report, study")
    primarysource_qualification: Optional[str] = Field(default=None, description="physician, pharmacist, etc.")
    sender_organization: Optional[str] = Field(default=None, description="Sender organization name")
    receiver_organization: Optional[str] = Field(default=None, description="Receiver organization name")
    
    # Seriousness & Regulatory Flags
    is_serious: bool = Field(default=True, description="True if marked serious")
    fulfillexpeditecriteria: bool = Field(default=True, description="True if meets 15-day alert criteria")
    seriousness_death: bool = Field(default=False, description="Criteria: Death")
    seriousness_lifethreatening: bool = Field(default=False, description="Criteria: Life threatening")
    seriousness_hospitalization: bool = Field(default=False, description="Criteria: Hospitalization / prolongation")
    seriousness_disabling: bool = Field(default=False, description="Criteria: Disability / incapacity")
    seriousness_congenital_anomali: bool = Field(default=False, description="Criteria: Congenital anomaly")
    seriousness_other: bool = Field(default=False, description="Criteria: Other medically important condition")
    
    # Product & Treatment
    medicinal_product: Optional[str] = Field(default=None, description="Drug name (e.g. Bisoprolol)")
    active_substance: Optional[str] = Field(default=None, description="Active substance name")
    indications: List[str] = Field(default_factory=list, description="Reported indications")
    dosage_text: Optional[str] = Field(default=None, description="Reported dose/regimen")
    administration_route: Optional[str] = Field(default=None, description="Route of administration")
    action_drug: Optional[str] = Field(default=None, description="Action taken with drug")
    
    # Reactions & Outcomes
    reactions: List[ICSRReaction] = Field(default_factory=list, description="All MedDRA reactions in case")
    worst_outcome: str = Field(default="unknown", description="Highest severity outcome in case")
    
    # Narratives & Literature
    clinical_narrative: Optional[str] = Field(default=None, description="Clinical case narrative")
    literature_reference: Optional[str] = Field(default=None, description="Literature reference if applicable")
    is_duplicate: bool = Field(default=False, description="Whether marked as duplicate")


class IngestionSummary(BaseModel):
    """Summary of data ingestion and validation results."""
    source_file: str
    total_raw_rows: int
    unique_cases: int
    multi_reaction_rows_count: int
    date_min: Optional[str]
    date_max: Optional[str]
    products_found: List[str]
    data_quality_notes: List[str]
