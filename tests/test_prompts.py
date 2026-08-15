"""
Unit tests for context engineering, scoped packet assembly, and prompt templates.
"""

import pytest
from src.ingestion import load_icsr_dataset
from src.analytics import run_full_analytics
from src.prompts import (
    get_section_prompt_and_packet,
    SYSTEM_PROMPT
)


DATASET_PATH = "Bisoprolol_icsr_sample_1068rows.xlsx"


@pytest.fixture(scope="module")
def analytics_fixture():
    cases, summary = load_icsr_dataset(DATASET_PATH)
    analytics = run_full_analytics(cases, summary.total_raw_rows)
    return analytics


def test_system_prompt_regulatory_rules():
    """Verify system prompt contains essential regulatory constraints."""
    assert "STRICT GROUNDING" in SYSTEM_PROMPT
    assert "REGULATORY TONE" in SYSTEM_PROMPT
    assert "SIGNAL DISTINCTION" in SYSTEM_PROMPT
    assert "NEGATIVE FINDINGS" in SYSTEM_PROMPT


def test_section_packet_scoping(analytics_fixture):
    """Verify each section only receives scoped data without raw data dumps."""
    analytics = analytics_fixture
    
    sections = [
        "narrative_summary",
        "summary_analysis",
        "reaction_analysis",
        "serious_cases",
        "trends_observations",
        "history_actions"
    ]
    
    for sec_id in sections:
        data = get_section_prompt_and_packet(sec_id, analytics)
        assert "system_prompt" in data
        assert "user_prompt" in data
        assert "evidence_packet" in data
        
        user_p = data["user_prompt"]
        packet = data["evidence_packet"]
        
        # Verify minimal packet size (not raw 1068 rows dump)
        assert len(user_p) < 6000
        assert "product_name" in packet
