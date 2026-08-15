"""
Packet builder for assembling scoped, minimal context packets per report section.
Prevents context bloat and guarantees exact data grounding for generative AI calls.
"""

from typing import Dict, Any, List
from src.analytics.models import FullReportAnalytics
from src.prompts.templates import (
    SYSTEM_PROMPT,
    NARRATIVE_SUMMARY_TEMPLATE,
    SUMMARY_ANALYSIS_TEMPLATE,
    REACTION_ANALYSIS_TEMPLATE,
    SERIOUS_CASES_15DAY_TEMPLATE,
    TRENDS_OBSERVATIONS_TEMPLATE,
    HISTORY_OF_ACTIONS_TEMPLATE
)


def build_narrative_summary_packet(analytics: FullReportAnalytics) -> Dict[str, Any]:
    """Assemble context packet for Section 2: Narrative Summary and Analysis."""
    top_pts = [f"  - {t.term}: {t.count} cases ({t.case_pct}%)" for t in analytics.reactions.top_reactions_overall[:8]]
    top_countries = ", ".join([c["country"] for c in analytics.demographics.occur_country_distribution[:5]])
    
    fatal_data = analytics.volume.seriousness_criteria.get("death", {"count": 0, "pct": 0.0})
    
    return {
        "product_name": analytics.product_name,
        "active_substance": analytics.active_substance,
        "period_start": analytics.reporting_period_start,
        "period_end": analytics.reporting_period_end,
        "total_cases": analytics.volume.total_cases,
        "total_raw_rows": analytics.volume.total_raw_rows,
        "serious_cases": analytics.volume.serious_cases,
        "serious_pct": analytics.volume.serious_pct,
        "non_serious_cases": analytics.volume.non_serious_cases,
        "non_serious_pct": analytics.volume.non_serious_pct,
        "expedited_cases": analytics.volume.expedited_15day_cases,
        "expedited_pct": analytics.volume.expedited_15day_pct,
        "spontaneous_cases": analytics.volume.spontaneous_cases,
        "spontaneous_pct": analytics.volume.spontaneous_pct,
        "study_cases": analytics.volume.study_cases,
        "study_pct": analytics.volume.study_pct,
        "top_reactions_summary": "\n".join(top_pts),
        "fatal_cases": fatal_data["count"],
        "fatal_pct": fatal_data["pct"],
        "age_mean": analytics.demographics.age_mean,
        "age_median": analytics.demographics.age_median,
        "top_countries": top_countries
    }


def build_summary_analysis_packet(analytics: FullReportAnalytics) -> Dict[str, Any]:
    """Assemble context packet for Section 3: Summary Analysis of Cases."""
    demo = analytics.demographics
    vol = analytics.volume
    
    fem = demo.sex_distribution.get("female", {"count": 0, "pct": 0.0})
    male = demo.sex_distribution.get("male", {"count": 0, "pct": 0.0})
    unk = demo.sex_distribution.get("unknown", {"count": 0, "pct": 0.0})
    
    age_lines = []
    for b_name, b_data in demo.age_buckets.items():
        age_lines.append(f"    * {b_name}: {b_data['count']} cases ({b_data['pct']}%)")
        
    country_lines = []
    for c in demo.occur_country_distribution[:8]:
        country_lines.append(f"  - {c['country']}: {c['count']} cases ({c['pct']}%)")
        
    qual_lines = []
    for q_name, q_data in demo.reporter_qualifications.items():
        qual_lines.append(f"  - {q_name.title()}: {q_data['count']} cases ({q_data['pct']}%)")
        
    rep_pct = round((demo.age_reported_count / vol.total_cases) * 100, 2)
    miss_pct = round((demo.age_missing_count / vol.total_cases) * 100, 2)
    
    return {
        "product_name": analytics.product_name,
        "total_cases": vol.total_cases,
        "spontaneous_cases": vol.spontaneous_cases,
        "spontaneous_pct": vol.spontaneous_pct,
        "study_cases": vol.study_cases,
        "study_pct": vol.study_pct,
        "serious_cases": vol.serious_cases,
        "serious_pct": vol.serious_pct,
        "non_serious_cases": vol.non_serious_cases,
        "non_serious_pct": vol.non_serious_pct,
        "sex_female_count": fem["count"],
        "sex_female_pct": fem["pct"],
        "sex_male_count": male["count"],
        "sex_male_pct": male["pct"],
        "sex_unknown_count": unk["count"],
        "sex_unknown_pct": unk["pct"],
        "age_mean": demo.age_mean,
        "age_std": demo.age_std,
        "age_median": demo.age_median,
        "age_min": demo.age_min,
        "age_max": demo.age_max,
        "age_buckets_summary": "\n".join(age_lines),
        "age_reported_count": demo.age_reported_count,
        "age_reported_pct": rep_pct,
        "age_missing_count": demo.age_missing_count,
        "age_missing_pct": miss_pct,
        "country_summary": "\n".join(country_lines),
        "reporter_qual_summary": "\n".join(qual_lines)
    }


def build_reaction_analysis_packet(analytics: FullReportAnalytics) -> Dict[str, Any]:
    """Assemble context packet for Section 4: Reaction / Adverse Event Analysis."""
    react = analytics.reactions
    
    pt_rows = []
    for t in react.top_reactions_overall[:15]:
        pt_rows.append(f"  - {t.term}: {t.count} unique cases ({t.case_pct}%), {t.total_tokens} total occurrences")
        
    fatal_rows = []
    for t in react.top_reactions_fatal[:10]:
        fatal_rows.append(f"  - {t.term}: {t.count} fatal cases ({t.case_pct}%)")
        
    strat_lines = []
    strat_lines.append("  * By Sex:")
    for s_name in ["female", "male"]:
        top_s = [f"{t.term} ({t.count})" for t in react.reactions_by_sex.get(s_name, [])[:4]]
        strat_lines.append(f"    - {s_name.title()}: {', '.join(top_s)}")
    strat_lines.append("  * By Age Group:")
    for a_name in ["Adult (18-64)", "Elderly (65-84)", "Elderly (>=85)"]:
        top_a = [f"{t.term} ({t.count})" for t in react.reactions_by_age_bucket.get(a_name, [])[:3]]
        strat_lines.append(f"    - {a_name}: {', '.join(top_a)}")
        
    unlabelled_sections = []
    for u in react.unlabelled_frequent_reactions:
        u_str = (
            f"  * {u['preferred_term']}:\n"
            f"    - Total Cases: {u['case_count']} ({u['case_pct']}% of total)\n"
            f"    - Age range: {u['age_min']} to {u['age_max']} years (mean: {u['age_mean']} years)\n"
            f"    - Sex distribution: {u['sex_breakdown']}\n"
            f"    - Top reporting countries: {', '.join(u['top_countries'])}\n"
            f"    - Outcomes: {u['outcomes']}\n"
            f"    - Favorable recovery rate: {u['favorable_recovery_pct']}% (recovered/recovering)"
        )
        unlabelled_sections.append(u_str)
        
    return {
        "product_name": analytics.product_name,
        "total_tokens": react.total_reaction_occurrences,
        "unique_pts": react.unique_preferred_terms_count,
        "top_reactions_table": "\n".join(pt_rows),
        "top_fatal_table": "\n".join(fatal_rows),
        "stratification_summary": "\n".join(strat_lines),
        "unlabelled_deep_dives": "\n\n".join(unlabelled_sections)
    }


def build_serious_cases_packet(analytics: FullReportAnalytics) -> Dict[str, Any]:
    """Assemble context packet for Section 5: Serious Cases / 15-Day Alerts."""
    vol = analytics.volume
    non_exp = vol.total_cases - vol.expedited_15day_cases
    non_exp_pct = round((non_exp / vol.total_cases) * 100, 2)
    
    crit_lines = []
    for c_name, c_data in vol.seriousness_criteria.items():
        crit_lines.append(f"  - {c_name.replace('_', ' ').title()}: {c_data['count']} cases ({c_data['pct']}%)")
        
    t1_nonfatal = analytics.tabulation_15day[0]
    t1_fatal = analytics.tabulation_15day[1]
    
    t2_serious = analytics.tabulation_all_icsr[0]
    t2_nonserious = analytics.tabulation_all_icsr[1]
    
    return {
        "product_name": analytics.product_name,
        "expedited_cases": vol.expedited_15day_cases,
        "expedited_pct": vol.expedited_15day_pct,
        "non_expedited_cases": non_exp,
        "non_expedited_pct": non_exp_pct,
        "seriousness_criteria_summary": "\n".join(crit_lines),
        "t1_nonfatal_study": t1_nonfatal.solicited_study,
        "t1_nonfatal_spon": t1_nonfatal.spontaneous,
        "t1_nonfatal_total": t1_nonfatal.total,
        "t1_fatal_study": t1_fatal.solicited_study,
        "t1_fatal_spon": t1_fatal.spontaneous,
        "t1_fatal_total": t1_fatal.total,
        "t2_serious_study": t2_serious.solicited_study,
        "t2_serious_spon": t2_serious.spontaneous,
        "t2_serious_total": t2_serious.total,
        "t2_nonserious_study": t2_nonserious.solicited_study,
        "t2_nonserious_spon": t2_nonserious.spontaneous,
        "t2_nonserious_total": t2_nonserious.total
    }


def build_trends_packet(analytics: FullReportAnalytics) -> Dict[str, Any]:
    """Assemble context packet for Section 6: Trends and Important Observations."""
    temp = analytics.temporal
    vol = analytics.volume
    
    m_lines = []
    for m in temp.monthly_trend:
        m_lines.append(f"  - {m.month}: {m.case_count} cases ({m.case_pct}%) [Serious: {m.serious_count}, Fatal: {m.fatal_count}]")
        
    out_lines = []
    for o_name, o_data in analytics.outcomes.case_worst_outcomes.items():
        out_lines.append(f"  - {o_name.replace('_', ' ').title()}: {o_data['count']} cases ({o_data['pct']}%)")
        
    peak_pct = round((temp.peak_month_cases / vol.total_cases) * 100, 2)
    trough_pct = round((temp.trough_month_cases / vol.total_cases) * 100, 2)
    mean_m = round(vol.total_cases / max(len(temp.monthly_trend), 1), 1)
    
    return {
        "product_name": analytics.product_name,
        "period_start": temp.period_start,
        "period_end": temp.period_end,
        "monthly_trend_summary": "\n".join(m_lines),
        "peak_month": temp.peak_month,
        "peak_cases": temp.peak_month_cases,
        "peak_pct": peak_pct,
        "trough_month": temp.trough_month,
        "trough_cases": temp.trough_month_cases,
        "trough_pct": trough_pct,
        "mean_monthly": mean_m,
        "outcome_trend_summary": "\n".join(out_lines)
    }


def build_history_actions_packet(analytics: FullReportAnalytics) -> Dict[str, Any]:
    """Assemble context packet for Section 7: History of Actions."""
    return {
        "product_name": analytics.product_name,
        "period_start": analytics.reporting_period_start,
        "period_end": analytics.reporting_period_end,
        "regulatory_note": analytics.history_of_actions.regulatory_note
    }


def get_section_prompt_and_packet(section_id: str, analytics: FullReportAnalytics) -> Dict[str, Any]:
    """Factory retrieving system prompt, filled user prompt, and context metadata for any section."""
    builders = {
        "narrative_summary": (NARRATIVE_SUMMARY_TEMPLATE, build_narrative_summary_packet),
        "summary_analysis": (SUMMARY_ANALYSIS_TEMPLATE, build_summary_analysis_packet),
        "reaction_analysis": (REACTION_ANALYSIS_TEMPLATE, build_reaction_analysis_packet),
        "serious_cases": (SERIOUS_CASES_15DAY_TEMPLATE, build_serious_cases_packet),
        "trends_observations": (TRENDS_OBSERVATIONS_TEMPLATE, build_trends_packet),
        "history_actions": (HISTORY_OF_ACTIONS_TEMPLATE, build_history_actions_packet),
    }
    
    if section_id not in builders:
        raise ValueError(f"Unknown section_id: {section_id}")
        
    template_str, builder_fn = builders[section_id]
    packet_data = builder_fn(analytics)
    user_prompt = template_str.format(**packet_data)
    
    return {
        "section_id": section_id,
        "system_prompt": SYSTEM_PROMPT,
        "user_prompt": user_prompt,
        "evidence_packet": packet_data
    }
