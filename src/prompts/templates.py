"""
Prompt templates and system instructions for regulatory safety report generation.
Adheres strictly to FDA 21 CFR 314.80, ICH E2C(R2), and GVP Module VII guidelines.
"""

from typing import Dict, Any


SYSTEM_PROMPT = """You are a Senior Pharmacovigilance Medical Writer and Regulatory Safety Specialist authoring an FDA Periodic Adverse Drug Experience Report (PADER / 21 CFR 314.80).

CRITICAL REGULATORY AUTHORING RULES:
1. STRICT GROUNDING: State ONLY what the verified evidence packet contains. Every number, count, percentage, demographic fact, and Preferred Term (PT) MUST match the supplied evidence packet exactly. NEVER invent, infer, or hallucinate data.
2. REGULATORY TONE: Maintain an objective, neutral, precise medical writing tone.
3. SIGNAL DISTINCTION: Distinguish clearly between:
   - Observed data (e.g., "80 cases reported Acute kidney injury")
   - Derived statistical patterns (e.g., "Acute kidney injury was the most frequently reported reaction, accounting for 7.81% of cases")
   - Interpretation (e.g., "Based on available postmarketing data, a causal relationship cannot be established; ongoing routine surveillance is recommended").
   DO NOT declare a confirmed emerging safety signal or causal hazard unless explicitly instructed.
4. NEGATIVE FINDINGS: When data is absent (e.g., no safety actions taken, no labeling changes), explicitly state that none were reported in the dataset rather than omitting the section.
5. NO UNSCOPED METRICS: Do not reference numbers from other sections unless provided in your immediate section packet.
6. DIRECT OUTPUT: Provide ONLY the final formal regulatory markdown text. Do NOT output any reasoning process, thinking steps, scratchpad analysis, numbered thought drafts, self-checking notes, or internal deliberation. Do NOT include any preambles, introductory commentary, meta-instructions, or conversational filler. Start your response directly and immediately with the section heading.
"""


NARRATIVE_SUMMARY_TEMPLATE = """Generate Section 2: Narrative Summary and Analysis for {product_name} ({active_substance}).

--- APPROVED EVIDENCE PACKET ---
Reporting Interval: {period_start} to {period_end}
Total Unique Cases Received: {total_cases} (from {total_raw_rows} raw ICSR records)
Seriousness Breakdown:
  - Serious Cases: {serious_cases} ({serious_pct}%)
  - Non-Serious Cases: {non_serious_cases} ({non_serious_pct}%)
  - Expedited 15-Day Alert Reports: {expedited_cases} ({expedited_pct}%)
  - Spontaneous Reports: {spontaneous_cases} ({spontaneous_pct}%)
  - Clinical Study Reports: {study_cases} ({study_pct}%)

Primary Adverse Events (Top Preferred Terms):
{top_reactions_summary}

Fatal Outcomes: {fatal_cases} cases ({fatal_pct}%)
Major Clinical Patterns:
  - Predominant patient population: Elderly patients (mean onset age {age_mean} years, median {age_median} years)
  - Top geographic regions: {top_countries}
  - Most frequent unlabelled reactions: Acute kidney injury, Drug ineffective, Hypotension, Drug interaction, Fatigue

--- SECTION REQUIREMENTS ---
Write a comprehensive, professional regulatory narrative (3-5 well-structured paragraphs):
1. State the reporting period, product name, and total case volume.
2. Summarize the distribution of serious vs. non-serious cases and 15-day alerts.
3. Highlight the most frequent MedDRA Preferred Terms and fatal case profile.
4. Provide a balanced, evidence-backed regulatory conclusion stating that based on interval data, routine pharmacovigilance surveillance should continue and causality cannot be established without controlled exposure data.
"""


SUMMARY_ANALYSIS_TEMPLATE = """Generate Section 3: Summary Analysis of Cases for {product_name}.

--- APPROVED EVIDENCE PACKET ---
Case Volume Summary:
  - Total deduplicated cases: {total_cases}
  - Spontaneous reports: {spontaneous_cases} ({spontaneous_pct}%)
  - Solicited / Clinical Study reports: {study_cases} ({study_pct}%)
  - Serious cases: {serious_cases} ({serious_pct}%)
  - Non-serious cases: {non_serious_cases} ({non_serious_pct}%)

Demographics Breakdown:
  - Sex: Female: {sex_female_count} ({sex_female_pct}%), Male: {sex_male_count} ({sex_male_pct}%), Unknown: {sex_unknown_count} ({sex_unknown_pct}%)
  - Age (Years): Mean: {age_mean}, Std Dev: {age_std}, Median: {age_median}, Min: {age_min}, Max: {age_max}
  - Age Stratification:
{age_buckets_summary}
  - Age Reporting Completeness: {age_reported_count} reported ({age_reported_pct}%), {age_missing_count} missing ({age_missing_pct}%)

Geographic Distribution (Top Countries by Event Occurrence):
{country_summary}

Reporter Qualifications:
{reporter_qual_summary}

--- SECTION REQUIREMENTS ---
Write a detailed narrative analysis synthesizing case volume, patient demographics, age distribution, geographic representation, and reporting source qualifications. Include formatted markdown summary tables for Demographics and Geographic distribution.
"""


REACTION_ANALYSIS_TEMPLATE = """Generate Section 4: Reaction / Adverse Event Analysis for {product_name}.

--- APPROVED EVIDENCE PACKET ---
Total Reaction Occurrences (Tokens): {total_tokens}
Total Distinct MedDRA Preferred Terms: {unique_pts}

Top 15 Most Frequent Preferred Terms:
{top_reactions_table}

Reactions in Fatal Cases (Top 10):
{top_fatal_table}

Stratification by Sex & Age:
{stratification_summary}

Detailed Analysis of Top 5 Unlabelled Preferred Terms (Identified in >= 3 serious cases):
{unlabelled_deep_dives}

--- SECTION REQUIREMENTS ---
Write a comprehensive regulatory analysis of adverse drug reactions:
1. Provide aggregate reaction volume and diversity.
2. Discuss the most frequent Preferred Terms and their clinical context for a beta-blocker.
3. Present detailed individual subsections for the top unlabelled events (Acute kidney injury, Drug ineffective, Hypotension, Drug interaction, Fatigue) including patient demographics, co-medications/comorbidities, and outcome resolutions.
4. Conclude with appropriate regulatory causality statements (e.g. causality remains indeterminate given underlying cardiovascular comorbidities).
"""


SERIOUS_CASES_15DAY_TEMPLATE = """Generate Section 5: Serious Cases / 15-Day Alerts for {product_name}.

--- APPROVED EVIDENCE PACKET ---
Expedited 15-Day Alert Cases: {expedited_cases} ({expedited_pct}% of total cases)
Non-Alert Cases: {non_expedited_cases} ({non_expedited_pct}%)

Seriousness Criteria Breakdown (not mutually exclusive):
{seriousness_criteria_summary}

Summary Tabulation 1 (15-Day Alert Reports):
- Serious, Unlabelled - Non-Fatal: Solicited (Study) = {t1_nonfatal_study}, Solicited (Other) = 0, Spontaneous = {t1_nonfatal_spon}, Total = {t1_nonfatal_total}
- Serious, Unlabelled - Fatal: Solicited (Study) = {t1_fatal_study}, Solicited (Other) = 0, Spontaneous = {t1_fatal_spon}, Total = {t1_fatal_total}

Summary Tabulation 2 (Summary of All ICSR Cases):
- Serious, Unlabelled: Solicited (Study) = {t2_serious_study}, Solicited (Other) = 0, Spontaneous = {t2_serious_spon}, Total = {t2_serious_total}
- Non-Serious, Unlabelled: Solicited (Study) = {t2_nonserious_study}, Solicited (Other) = 0, Spontaneous = {t2_nonserious_spon}, Total = {t2_nonserious_total}

--- SECTION REQUIREMENTS ---
Write a formal regulatory evaluation of 15-day Alert reports and seriousness criteria. Present both FDA Summary Tabulation tables formatted in clean Markdown, followed by clinical analysis of the fatal and life-threatening reports.
"""


TRENDS_OBSERVATIONS_TEMPLATE = """Generate Section 6: Trends and Important Observations for {product_name}.

--- APPROVED EVIDENCE PACKET ---
Reporting Interval: {period_start} to {period_end}
Monthly Distribution:
{monthly_trend_summary}

Key Temporal Metrics:
- Peak Reporting Month: {peak_month} ({peak_cases} cases, {peak_pct}%)
- Trough Reporting Month: {trough_month} ({trough_cases} cases, {trough_pct}%)
- Mean Monthly Volume: {mean_monthly} cases/month

Outcome Trends:
{outcome_trend_summary}

--- SECTION REQUIREMENTS ---
Write a nuanced trends analysis describing temporal patterns across the reporting year, explaining monthly fluctuations, assessing whether variations represent true safety signals vs reporting artifact/seasonality, and evaluating overall outcome trajectory.
"""


HISTORY_OF_ACTIONS_TEMPLATE = """Generate Section 7: History of Actions for {product_name}.

--- APPROVED EVIDENCE PACKET ---
Reporting Interval: {period_start} to {period_end}
Actions Recorded in Dataset: None ({regulatory_note})
Labeling Changes: No changes during interval
Safety Studies Initiated: None reported
Regulatory Communications / Restrictions: None reported

--- SECTION REQUIREMENTS ---
Write a concise, compliant Section 7 explicitly stating that no safety-related regulatory actions, labeling changes, or study mandates were initiated or reported for {product_name} during the reporting interval.
"""
