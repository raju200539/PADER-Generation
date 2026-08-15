"""
Integration and pipeline tests for end-to-end report generation and Version 1 manifest execution.
"""

import pytest
from pathlib import Path
from src.ingestion import load_icsr_dataset
from src.analytics import run_full_analytics
from src.generation import ReportGenerator, get_provider
from src.verification import GroundingGuard, evaluate_report_file
from src.exporter import export_to_markdown, export_to_html, export_to_docx
from version1.pipeline import ManifestReportPipeline


DATASET_PATH = "Bisoprolol_icsr_sample_1068rows.xlsx"


def test_v0_end_to_end_generation(tmp_path):
    """Test full V0 pipeline execution and multi-format exports."""
    cases, summary = load_icsr_dataset(DATASET_PATH)
    analytics = run_full_analytics(cases, summary.total_raw_rows)
    
    generator = ReportGenerator(provider=get_provider("mock"))
    report = generator.generate_report(analytics, cases)
    
    assert len(report.sections) == 8
    
    # Export files
    md_path = str(tmp_path / "test_report.md")
    html_path = str(tmp_path / "test_report.html")
    docx_path = str(tmp_path / "test_report.docx")
    
    export_to_markdown(report, md_path)
    export_to_html(report, html_path)
    export_to_docx(report, docx_path)
    
    assert Path(md_path).exists() and Path(md_path).stat().st_size > 1000
    assert Path(html_path).exists() and Path(html_path).stat().st_size > 1000
    assert Path(docx_path).exists() and Path(docx_path).stat().st_size > 1000
    
    # Run evaluation harness on generated markdown
    eval_res = evaluate_report_file(md_path, DATASET_PATH)
    assert eval_res.overall_quality_passed is True
    assert eval_res.grounding_fidelity_score >= 98.0
    assert eval_res.total_sections == 8
    assert len(eval_res.sections_present) == 8


def test_v1_manifest_pipeline_execution():
    """Test Version 1 declarative manifest pipeline and evidence graph."""
    pipeline = ManifestReportPipeline.from_yaml("version1/manifests/pader_manifest.yaml")
    report = pipeline.execute(DATASET_PATH)
    
    assert report.product_name == "Bisoprolol"
    assert len(report.sections) == 8
    assert len(pipeline.evidence_graph.nodes) >= 15
    assert len(pipeline.evidence_graph.edges) >= 10
    
    # Verify upstream lineage query
    trail = pipeline.evidence_graph.get_grounding_audit_trail("claim_narrative_summary")
    assert trail["lineage_depth"] >= 3
