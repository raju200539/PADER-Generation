"""
Unit tests for deterministic analytics engine computations against ground truth.
"""

import pytest
from src.ingestion import load_icsr_dataset
from src.analytics import run_full_analytics


DATASET_PATH = "Bisoprolol_icsr_sample_1068rows.xlsx"


@pytest.fixture(scope="module")
def analytics_fixture():
    cases, summary = load_icsr_dataset(DATASET_PATH)
    analytics = run_full_analytics(cases, summary.total_raw_rows)
    return analytics, cases


def test_volume_analytics(analytics_fixture):
    analytics, _ = analytics_fixture
    vol = analytics.volume
    
    assert vol.total_cases == 1024
    assert vol.total_raw_rows == 1068
    assert vol.serious_cases == 1023
    assert vol.non_serious_cases == 1
    assert vol.serious_pct == 99.9
    assert vol.non_serious_pct == 0.1
    assert vol.expedited_15day_cases == 1023
    assert vol.spontaneous_cases == 1014
    assert vol.study_cases == 10


def test_seriousness_criteria(analytics_fixture):
    analytics, _ = analytics_fixture
    crit = analytics.volume.seriousness_criteria
    
    assert crit["death"]["count"] == 67
    assert crit["lifethreatening"]["count"] == 105
    assert crit["hospitalization"]["count"] == 480
    assert crit["disabling"]["count"] == 43
    assert crit["congenital_anomali"]["count"] == 7
    assert crit["other"]["count"] == 905


def test_demographics(analytics_fixture):
    analytics, _ = analytics_fixture
    demo = analytics.demographics
    
    assert demo.sex_distribution["female"]["count"] == 503
    assert demo.sex_distribution["male"]["count"] == 493
    assert demo.sex_distribution["unknown"]["count"] == 28
    
    assert demo.age_mean == 70.08
    assert demo.age_median == 73.0
    assert demo.age_min == 1.0
    assert demo.age_max == 104.0
    assert demo.age_reported_count == 941
    assert demo.age_missing_count == 83
    
    assert demo.age_buckets["Pediatric (<18)"]["count"] == 16
    assert demo.age_buckets["Adult (18-64)"]["count"] == 249
    assert demo.age_buckets["Elderly (65-84)"]["count"] == 526
    assert demo.age_buckets["Elderly (>=85)"]["count"] == 150


def test_reactions_and_top_pts(analytics_fixture):
    analytics, _ = analytics_fixture
    react = analytics.reactions
    
    assert react.total_reaction_occurrences == 3648
    assert react.unique_preferred_terms_count == 1122
    
    top_map = {t.term: t.count for t in react.top_reactions_overall}
    assert top_map["Acute kidney injury"] == 80
    assert top_map["Drug ineffective"] == 54
    assert top_map["Hypotension"] == 46
    assert top_map["Drug interaction"] == 43
    assert top_map["Dyspnoea"] == 38
    assert top_map["Bradycardia"] == 37
    assert top_map["Dizziness"] == 36
    assert top_map["Fatigue"] == 33


def test_summary_tabulations_fda(analytics_fixture):
    analytics, _ = analytics_fixture
    
    # Table 1: 15-Day Alert Reports
    t1_nonfatal = analytics.tabulation_15day[0]
    assert t1_nonfatal.category == "Serious, Unlabelled — Non-Fatal"
    assert t1_nonfatal.solicited_study == 10
    assert t1_nonfatal.spontaneous == 946
    assert t1_nonfatal.total == 956
    
    t1_fatal = analytics.tabulation_15day[1]
    assert t1_fatal.category == "Serious, Unlabelled — Fatal"
    assert t1_fatal.solicited_study == 0
    assert t1_fatal.spontaneous == 67
    assert t1_fatal.total == 67
    
    # Table 2: All ICSR Cases
    t2_serious = analytics.tabulation_all_icsr[0]
    assert t2_serious.total == 1023
    assert t2_serious.solicited_study == 10
    assert t2_serious.spontaneous == 1013
    
    t2_nonserious = analytics.tabulation_all_icsr[1]
    assert t2_nonserious.total == 1
    assert t2_nonserious.spontaneous == 1
