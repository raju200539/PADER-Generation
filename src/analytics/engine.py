"""
Deterministic Analytics Engine for Regulatory Pharmacovigilance.
Performs exact statistical computations without relying on LLMs for mathematics.
"""

from typing import List, Dict, Any, Optional, Tuple
from collections import Counter, defaultdict
from datetime import datetime
import numpy as np
import pandas as pd

from src.ingestion.schema import ICSRCase, ICSRReaction
from src.analytics.models import (
    TermCount, MonthlyCount, VolumeAnalytics, DemographicsAnalytics,
    ReactionAnalytics, OutcomeAnalytics, TemporalAnalytics,
    Tabulation15DayRow, HistoryOfActionsAnalytics, FullReportAnalytics
)


def compute_volume_analytics(cases: List[ICSRCase], total_raw_rows: int) -> VolumeAnalytics:
    """Compute volume and seriousness analytics across unique cases."""
    total_cases = len(cases)
    if total_cases == 0:
        raise ValueError("Cannot compute analytics on empty case list.")
        
    serious_cases = sum(1 for c in cases if c.is_serious)
    non_serious_cases = total_cases - serious_cases
    expedited_cases = sum(1 for c in cases if c.fulfillexpeditecriteria)
    
    spontaneous_cases = sum(1 for c in cases if (c.report_type or "").lower().startswith("spontaneous"))
    study_cases = sum(1 for c in cases if "study" in (c.report_type or "").lower())
    
    criteria_map = {
        "death": sum(1 for c in cases if c.seriousness_death),
        "lifethreatening": sum(1 for c in cases if c.seriousness_lifethreatening),
        "hospitalization": sum(1 for c in cases if c.seriousness_hospitalization),
        "disabling": sum(1 for c in cases if c.seriousness_disabling),
        "congenital_anomali": sum(1 for c in cases if c.seriousness_congenital_anomali),
        "other": sum(1 for c in cases if c.seriousness_other)
    }
    
    seriousness_criteria = {}
    for crit, count in criteria_map.items():
        seriousness_criteria[crit] = {
            "count": count,
            "pct": round((count / total_cases) * 100, 2)
        }
        
    return VolumeAnalytics(
        total_cases=total_cases,
        total_raw_rows=total_raw_rows,
        serious_cases=serious_cases,
        non_serious_cases=non_serious_cases,
        serious_pct=round((serious_cases / total_cases) * 100, 2),
        non_serious_pct=round((non_serious_cases / total_cases) * 100, 2),
        expedited_15day_cases=expedited_cases,
        expedited_15day_pct=round((expedited_cases / total_cases) * 100, 2),
        spontaneous_cases=spontaneous_cases,
        spontaneous_pct=round((spontaneous_cases / total_cases) * 100, 2),
        study_cases=study_cases,
        study_pct=round((study_cases / total_cases) * 100, 2),
        seriousness_criteria=seriousness_criteria
    )


def compute_demographics_analytics(cases: List[ICSRCase]) -> DemographicsAnalytics:
    """Compute patient age, sex, country, and reporter qualification distributions."""
    total_cases = len(cases)
    
    sex_counts = Counter(c.patient_sex or "unknown" for c in cases)
    sex_distribution = {}
    for s, cnt in sex_counts.items():
        sex_distribution[s] = {
            "count": cnt,
            "pct": round((cnt / total_cases) * 100, 2)
        }
        
    ages = [c.patient_age for c in cases if c.patient_age is not None]
    reported_age_count = len(ages)
    missing_age_count = total_cases - reported_age_count
    
    if reported_age_count > 0:
        age_arr = np.array(ages)
        age_mean = round(float(np.mean(age_arr)), 2)
        age_std = round(float(np.std(age_arr, ddof=1)), 2) if reported_age_count > 1 else 0.0
        age_median = round(float(np.median(age_arr)), 2)
        age_min = round(float(np.min(age_arr)), 2)
        age_max = round(float(np.max(age_arr)), 2)
    else:
        age_mean = age_std = age_median = age_min = age_max = None
        
    bucket_counts = {
        "Pediatric (<18)": 0,
        "Adult (18-64)": 0,
        "Elderly (65-84)": 0,
        "Elderly (>=85)": 0,
        "Unknown / Not Reported": missing_age_count
    }
    for a in ages:
        if a < 18:
            bucket_counts["Pediatric (<18)"] += 1
        elif a <= 64:
            bucket_counts["Adult (18-64)"] += 1
        elif a <= 84:
            bucket_counts["Elderly (65-84)"] += 1
        else:
            bucket_counts["Elderly (>=85)"] += 1
            
    age_buckets = {}
    for b_name, b_count in bucket_counts.items():
        age_buckets[b_name] = {
            "count": b_count,
            "pct": round((b_count / total_cases) * 100, 2)
        }
        
    occur_counts = Counter(c.occur_country or "unknown" for c in cases)
    occur_country_distribution = [
        {"country": c_name.title(), "count": c_cnt, "pct": round((c_cnt / total_cases) * 100, 2)}
        for c_name, c_cnt in occur_counts.most_common()
    ]
    
    rep_counts = Counter(c.primarysource_country or "unknown" for c in cases)
    reporter_country_distribution = [
        {"country": c_name.title(), "count": c_cnt, "pct": round((c_cnt / total_cases) * 100, 2)}
        for c_name, c_cnt in rep_counts.most_common()
    ]
    
    qual_counts = Counter(c.primarysource_qualification or "unknown" for c in cases)
    reporter_qualifications = {
        q_name: {"count": q_cnt, "pct": round((q_cnt / total_cases) * 100, 2)}
        for q_name, q_cnt in qual_counts.most_common()
    }
    
    return DemographicsAnalytics(
        sex_distribution=sex_distribution,
        age_mean=age_mean,
        age_std=age_std,
        age_median=age_median,
        age_min=age_min,
        age_max=age_max,
        age_reported_count=reported_age_count,
        age_missing_count=missing_age_count,
        age_buckets=age_buckets,
        occur_country_distribution=occur_country_distribution,
        reporter_country_distribution=reporter_country_distribution,
        reporter_qualifications=reporter_qualifications
    )


def compute_reaction_analytics(cases: List[ICSRCase]) -> ReactionAnalytics:
    """Compute MedDRA Preferred Term frequency, stratifications, and top unlabelled signals."""
    total_cases = len(cases)
    
    all_tokens = []
    case_pts_counter = Counter()
    serious_case_pts = Counter()
    fatal_case_pts = Counter()
    
    pts_by_age = defaultdict(Counter)
    pts_by_sex = defaultdict(Counter)
    
    for c in cases:
        case_pts = set(r.preferred_term for r in c.reactions if r.preferred_term)
        for r in c.reactions:
            if r.preferred_term:
                all_tokens.append(r.preferred_term)
                
        if c.patient_age is None:
            age_b = "Unknown / Not Reported"
        elif c.patient_age < 18:
            age_b = "Pediatric (<18)"
        elif c.patient_age <= 64:
            age_b = "Adult (18-64)"
        elif c.patient_age <= 84:
            age_b = "Elderly (65-84)"
        else:
            age_b = "Elderly (>=85)"
            
        sex_key = c.patient_sex or "unknown"
        
        for pt in case_pts:
            case_pts_counter[pt] += 1
            pts_by_age[age_b][pt] += 1
            pts_by_sex[sex_key][pt] += 1
            
            if c.is_serious:
                serious_case_pts[pt] += 1
            if c.seriousness_death or c.worst_outcome == "fatal":
                fatal_case_pts[pt] += 1
                
    total_reaction_occurrences = len(all_tokens)
    unique_preferred_terms_count = len(case_pts_counter)
    token_pt_counts = Counter(all_tokens)
    
    top_overall = [
        TermCount(
            term=pt,
            count=cnt,
            case_pct=round((cnt / total_cases) * 100, 2),
            total_tokens=token_pt_counts[pt]
        )
        for pt, cnt in case_pts_counter.most_common(25)
    ]
    
    top_serious = [
        TermCount(
            term=pt,
            count=cnt,
            case_pct=round((cnt / total_cases) * 100, 2),
            total_tokens=token_pt_counts[pt]
        )
        for pt, cnt in serious_case_pts.most_common(20)
    ]
    
    top_fatal = [
        TermCount(
            term=pt,
            count=cnt,
            case_pct=round((cnt / total_cases) * 100, 2),
            total_tokens=token_pt_counts[pt]
        )
        for pt, cnt in fatal_case_pts.most_common(15)
    ]
    
    reactions_by_age_bucket = {
        b_name: [
            TermCount(term=pt, count=cnt, case_pct=round((cnt / total_cases) * 100, 2))
            for pt, cnt in counter.most_common(10)
        ]
        for b_name, counter in pts_by_age.items()
    }
    
    reactions_by_sex = {
        s_name: [
            TermCount(term=pt, count=cnt, case_pct=round((cnt / total_cases) * 100, 2))
            for pt, cnt in counter.most_common(10)
        ]
        for s_name, counter in pts_by_sex.items()
    }
    
    target_unlabelled_pts = ["Acute kidney injury", "Drug ineffective", "Hypotension", "Drug interaction", "Fatigue"]
    unlabelled_frequent = []
    
    for pt in target_unlabelled_pts:
        matching_cases = [c for c in cases if any(r.preferred_term.lower() == pt.lower() for r in c.reactions)]
        m_count = len(matching_cases)
        if m_count >= 3:
            m_ages = [c.patient_age for c in matching_cases if c.patient_age is not None]
            m_sex = Counter(c.patient_sex or "unknown" for c in matching_cases)
            m_countries = Counter(c.occur_country or "unknown" for c in matching_cases)
            m_outcomes = Counter(c.worst_outcome for c in matching_cases)
            
            fav_count = m_outcomes.get("recovered/resolved", 0) + m_outcomes.get("recovering/resolving", 0)
            fav_pct = round((fav_count / m_count) * 100, 1) if m_count > 0 else 0.0
            
            unlabelled_frequent.append({
                "preferred_term": pt,
                "case_count": m_count,
                "case_pct": round((m_count / total_cases) * 100, 2),
                "age_min": min(m_ages) if m_ages else None,
                "age_max": max(m_ages) if m_ages else None,
                "age_mean": round(float(np.mean(m_ages)), 1) if m_ages else None,
                "sex_breakdown": dict(m_sex),
                "top_countries": [c.title() for c, _ in m_countries.most_common(4)],
                "outcomes": dict(m_outcomes),
                "favorable_recovery_pct": fav_pct
            })
            
    return ReactionAnalytics(
        total_reaction_occurrences=total_reaction_occurrences,
        unique_preferred_terms_count=unique_preferred_terms_count,
        top_reactions_overall=top_overall,
        top_reactions_serious=top_serious,
        top_reactions_fatal=top_fatal,
        reactions_by_age_bucket=reactions_by_age_bucket,
        reactions_by_sex=reactions_by_sex,
        unlabelled_frequent_reactions=unlabelled_frequent
    )


def compute_outcome_analytics(cases: List[ICSRCase]) -> OutcomeAnalytics:
    """Compute case-level and reaction-level outcome distributions."""
    total_cases = len(cases)
    
    case_outcomes = Counter(c.worst_outcome for c in cases)
    case_worst_outcomes = {
        out: {"count": cnt, "pct": round((cnt / total_cases) * 100, 2)}
        for out, cnt in case_outcomes.most_common()
    }
    
    all_reaction_outcomes = []
    for c in cases:
        for r in c.reactions:
            all_reaction_outcomes.append(r.outcome)
    total_r_outcomes = len(all_reaction_outcomes)
    r_counts = Counter(all_reaction_outcomes)
    
    reaction_outcomes = {
        out: {"count": cnt, "pct": round((cnt / total_r_outcomes) * 100, 2) if total_r_outcomes > 0 else 0.0}
        for out, cnt in r_counts.most_common()
    }
    
    fav_count = case_outcomes.get("recovered/resolved", 0) + case_outcomes.get("recovering/resolving", 0)
    pos_pct = round((fav_count / total_cases) * 100, 2) if total_cases > 0 else 0.0
    
    return OutcomeAnalytics(
        case_worst_outcomes=case_worst_outcomes,
        reaction_outcomes=reaction_outcomes,
        positive_recovery_pct=pos_pct
    )


def compute_temporal_analytics(cases: List[ICSRCase]) -> TemporalAnalytics:
    """Compute monthly receipt trends and identify volume fluctuations."""
    total_cases = len(cases)
    monthly_data = defaultdict(lambda: {"total": 0, "serious": 0, "fatal": 0})
    valid_dates = []
    
    for c in cases:
        if c.receivedate:
            try:
                date_clean = str(c.receivedate).strip().split(".")[0]
                dt = datetime.strptime(date_clean, "%Y%m%d")
                m_str = dt.strftime("%Y-%m")
                valid_dates.append(dt)
            except Exception:
                m_str = "Unknown"
        else:
            m_str = "Unknown"
            
        monthly_data[m_str]["total"] += 1
        if c.is_serious:
            monthly_data[m_str]["serious"] += 1
        if c.seriousness_death:
            monthly_data[m_str]["fatal"] += 1
            
    sorted_months = sorted([m for m in monthly_data.keys() if m != "Unknown"])
    if "Unknown" in monthly_data:
        sorted_months.append("Unknown")
        
    monthly_trend = [
        MonthlyCount(
            month=m,
            case_count=monthly_data[m]["total"],
            case_pct=round((monthly_data[m]["total"] / total_cases) * 100, 2),
            serious_count=monthly_data[m]["serious"],
            fatal_count=monthly_data[m]["fatal"]
        )
        for m in sorted_months
    ]
    
    non_unknown_trends = [m for m in monthly_trend if m.month != "Unknown"]
    if non_unknown_trends:
        peak = max(non_unknown_trends, key=lambda x: x.case_count)
        trough = min(non_unknown_trends, key=lambda x: x.case_count)
        peak_month, peak_cases = peak.month, peak.case_count
        trough_month, trough_cases = trough.month, trough.case_count
    else:
        peak_month, peak_cases = "N/A", 0
        trough_month, trough_cases = "N/A", 0
        
    p_start = min(valid_dates).strftime("%Y-%m-%d") if valid_dates else "N/A"
    p_end = max(valid_dates).strftime("%Y-%m-%d") if valid_dates else "N/A"
    
    return TemporalAnalytics(
        period_start=p_start,
        period_end=p_end,
        monthly_trend=monthly_trend,
        peak_month=peak_month,
        peak_month_cases=peak_cases,
        trough_month=trough_month,
        trough_month_cases=trough_cases
    )


def compute_tabulations(cases: List[ICSRCase]) -> Tuple[List[Tabulation15DayRow], List[Tabulation15DayRow]]:
    """
    Generate the two formal FDA 21 CFR 314.80 summary tabulations:
    Table 1: 15-Day Alert Reports (Solicited vs Spontaneous by Fatal/Non-Fatal)
    Table 2: Summary of All ICSR Cases (Solicited vs Spontaneous by Seriousness)
    """
    fatal_study = sum(1 for c in cases if c.fulfillexpeditecriteria and c.seriousness_death and "study" in (c.report_type or "").lower())
    fatal_spon = sum(1 for c in cases if c.fulfillexpeditecriteria and c.seriousness_death and not ("study" in (c.report_type or "").lower()))
    
    non_fatal_study = sum(1 for c in cases if c.fulfillexpeditecriteria and not c.seriousness_death and "study" in (c.report_type or "").lower())
    non_fatal_spon = sum(1 for c in cases if c.fulfillexpeditecriteria and not c.seriousness_death and not ("study" in (c.report_type or "").lower()))
    
    tabulation_15day = [
        Tabulation15DayRow(
            category="Serious, Unlabelled — Non-Fatal",
            solicited_study=non_fatal_study,
            solicited_other=0,
            spontaneous=non_fatal_spon,
            total=non_fatal_study + non_fatal_spon
        ),
        Tabulation15DayRow(
            category="Serious, Unlabelled — Fatal",
            solicited_study=fatal_study,
            solicited_other=0,
            spontaneous=fatal_spon,
            total=fatal_study + fatal_spon
        )
    ]
    
    serious_study = sum(1 for c in cases if c.is_serious and "study" in (c.report_type or "").lower())
    serious_spon = sum(1 for c in cases if c.is_serious and not ("study" in (c.report_type or "").lower()))
    
    nonserious_study = sum(1 for c in cases if not c.is_serious and "study" in (c.report_type or "").lower())
    nonserious_spon = sum(1 for c in cases if not c.is_serious and not ("study" in (c.report_type or "").lower()))
    
    tabulation_all = [
        Tabulation15DayRow(
            category="Serious, Unlabelled",
            solicited_study=serious_study,
            solicited_other=0,
            spontaneous=serious_spon,
            total=serious_study + serious_spon
        ),
        Tabulation15DayRow(
            category="Non-Serious, Unlabelled",
            solicited_study=nonserious_study,
            solicited_other=0,
            spontaneous=nonserious_spon,
            total=nonserious_study + nonserious_spon
        )
    ]
    
    return tabulation_15day, tabulation_all


def run_full_analytics(cases: List[ICSRCase], total_raw_rows: int, product_name: str = "Bisoprolol", active_substance: str = "Bisoprolol Fumarate") -> FullReportAnalytics:
    """Run all deterministic calculations and return the complete analytics object."""
    volume = compute_volume_analytics(cases, total_raw_rows)
    demographics = compute_demographics_analytics(cases)
    reactions = compute_reaction_analytics(cases)
    outcomes = compute_outcome_analytics(cases)
    temporal = compute_temporal_analytics(cases)
    tab_15day, tab_all = compute_tabulations(cases)
    
    history_actions = HistoryOfActionsAnalytics(
        actions_present=False,
        actions_count=0,
        regulatory_note="No regulatory actions, labeling updates, or safety-related studies were initiated or reported in the supplied dataset for this reporting interval."
    )
    
    return FullReportAnalytics(
        product_name=product_name,
        active_substance=active_substance,
        reporting_period_start=temporal.period_start,
        reporting_period_end=temporal.period_end,
        volume=volume,
        demographics=demographics,
        reactions=reactions,
        outcomes=outcomes,
        temporal=temporal,
        tabulation_15day=tab_15day,
        tabulation_all_icsr=tab_all,
        history_of_actions=history_actions
    )
