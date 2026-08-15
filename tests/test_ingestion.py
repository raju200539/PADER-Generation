"""
Unit tests for data ingestion, schema validation, and deduplication.
"""

import pytest
from pathlib import Path
from src.ingestion import load_icsr_dataset, ICSRCase


DATASET_PATH = "Bisoprolol_icsr_sample_1068rows.xlsx"


def test_ingestion_total_and_unique_counts():
    """Verify raw rows count and deduplicated unique cases count."""
    cases, summary = load_icsr_dataset(DATASET_PATH)
    assert summary.total_raw_rows == 1068
    assert summary.unique_cases == 1024
    assert len(cases) == 1024
    assert summary.multi_reaction_rows_count == 44


def test_ingestion_date_range():
    """Verify reporting period extracted from data."""
    cases, summary = load_icsr_dataset(DATASET_PATH)
    assert summary.date_min == "20241227"
    assert summary.date_max == "20251226"


def test_ingestion_multi_row_case_preservation():
    """Verify cases with multiple rows preserve all reactions and demographic fields."""
    cases, _ = load_icsr_dataset(DATASET_PATH)
    multi_react_cases = [c for c in cases if len(c.reactions) > 1]
    assert len(multi_react_cases) > 0
    
    target_case = next((c for c in cases if c.safetyreportid == 24833425), None)
    assert target_case is not None
    assert target_case.patient_age == 77.0


def test_invalid_file_handling(tmp_path):
    """Verify proper exceptions raised for non-existent or unsupported file types."""
    with pytest.raises(FileNotFoundError):
        load_icsr_dataset("non_existent_file.xlsx")
        
    invalid_file = tmp_path / "unsupported_data.txt"
    invalid_file.write_text("sample content", encoding="utf-8")
    
    with pytest.raises(ValueError):
        load_icsr_dataset(str(invalid_file))
