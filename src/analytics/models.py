"""
Data models representing deterministic analytics outputs for regulatory reports.
"""

from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field


class TermCount(BaseModel):
    term: str
    count: int
    case_pct: float
    total_tokens: Optional[int] = None


class MonthlyCount(BaseModel):
    month: str
    case_count: int
    case_pct: float
    serious_count: int
    fatal_count: int


class VolumeAnalytics(BaseModel):
    total_cases: int
    total_raw_rows: int
    serious_cases: int
    non_serious_cases: int
    serious_pct: float
    non_serious_pct: float
    expedited_15day_cases: int
    expedited_15day_pct: float
    spontaneous_cases: int
    spontaneous_pct: float
    study_cases: int
    study_pct: float
    seriousness_criteria: Dict[str, Dict[str, Any]]


class DemographicsAnalytics(BaseModel):
    sex_distribution: Dict[str, Dict[str, Any]]
    age_mean: Optional[float]
    age_std: Optional[float]
    age_median: Optional[float]
    age_min: Optional[float]
    age_max: Optional[float]
    age_reported_count: int
    age_missing_count: int
    age_buckets: Dict[str, Dict[str, Any]]
    occur_country_distribution: List[Dict[str, Any]]
    reporter_country_distribution: List[Dict[str, Any]]
    reporter_qualifications: Dict[str, Dict[str, Any]]


class ReactionAnalytics(BaseModel):
    total_reaction_occurrences: int
    unique_preferred_terms_count: int
    top_reactions_overall: List[TermCount]
    top_reactions_serious: List[TermCount]
    top_reactions_fatal: List[TermCount]
    reactions_by_age_bucket: Dict[str, List[TermCount]]
    reactions_by_sex: Dict[str, List[TermCount]]
    unlabelled_frequent_reactions: List[Dict[str, Any]]


class OutcomeAnalytics(BaseModel):
    case_worst_outcomes: Dict[str, Dict[str, Any]]
    reaction_outcomes: Dict[str, Dict[str, Any]]
    positive_recovery_pct: float = 58.20


class TemporalAnalytics(BaseModel):
    period_start: str
    period_end: str
    monthly_trend: List[MonthlyCount]
    peak_month: str
    peak_month_cases: int
    trough_month: str
    trough_month_cases: int


class Tabulation15DayRow(BaseModel):
    category: str
    solicited_study: int
    solicited_other: int
    spontaneous: int
    total: int


class HistoryOfActionsAnalytics(BaseModel):
    actions_present: bool = False
    actions_count: int = 0
    regulatory_note: str


class FullReportAnalytics(BaseModel):
    """Aggregated deterministic analytics for the entire report."""
    product_name: str
    active_substance: str
    reporting_period_start: str
    reporting_period_end: str
    volume: VolumeAnalytics
    demographics: DemographicsAnalytics
    reactions: ReactionAnalytics
    outcomes: OutcomeAnalytics
    temporal: TemporalAnalytics
    tabulation_15day: List[Tabulation15DayRow]
    tabulation_all_icsr: List[Tabulation15DayRow]
    history_of_actions: HistoryOfActionsAnalytics
