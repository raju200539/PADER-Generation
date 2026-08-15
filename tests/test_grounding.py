"""
Unit tests for GroundingGuard and fact-checking logic.
"""

import pytest
from src.ingestion import load_icsr_dataset
from src.analytics import run_full_analytics
from src.verification import GroundingGuard


DATASET_PATH = "Bisoprolol_icsr_sample_1068rows.xlsx"


@pytest.fixture(scope="module")
def guard_fixture():
    cases, summary = load_icsr_dataset(DATASET_PATH)
    analytics = run_full_analytics(cases, summary.total_raw_rows)
    guard = GroundingGuard(analytics, cases=cases)
    return guard


def test_valid_grounded_text(guard_fixture):
    """Verify clean grounded text passes with 100% fidelity."""
    guard = guard_fixture
    valid_text = (
        "During the reporting interval, 1,024 cases were received for Bisoprolol. "
        "Of these, 1,023 cases (99.9%) were serious and 1 case was non-serious. "
        "A total of 80 cases reported Acute kidney injury and 54 cases reported Drug ineffective."
    )
    res = guard.verify_text(valid_text)
    assert res.is_fully_grounded is True
    assert res.grounding_fidelity_score == 100.0
    assert len(res.flagged_numbers) == 0
    assert len(res.unsupported_assertions) == 0


def test_hallucinated_numbers_detection(guard_fixture):
    """Verify invented numbers are detected and flagged."""
    guard = guard_fixture
    hallucinated_text = (
        "During the reporting period, 9,999 cases were received for Bisoprolol. "
        "Exactly 888 patients experienced sudden cardiac arrest."
    )
    res = guard.verify_text(hallucinated_text)
    assert res.is_fully_grounded is False
    assert res.unverified_claims_count >= 2
    assert any("9,999" in fn or "9999" in fn for fn in res.flagged_numbers)
    assert any("888" in fn for fn in res.flagged_numbers)


def test_prohibited_causal_phrase_detection(guard_fixture):
    """Verify speculative causal assertions are flagged as regulatory violations."""
    guard = guard_fixture
    speculative_text = (
        "This interval data proves that bisoprolol causes acute kidney injury in all patients."
    )
    res = guard.verify_text(speculative_text)
    assert res.is_fully_grounded is False
    assert len(res.unsupported_assertions) > 0
    assert "proves that bisoprolol causes" in res.unsupported_assertions[0].lower()
