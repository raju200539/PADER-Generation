"""
Human-in-the-Loop (HITL) Review and Approval Gate.
Enables pharmacovigilance safety reviewers to inspect evidence packets,
flag sections, record clinical feedback, and approve final reports.
"""

from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timezone
import json
from pydantic import BaseModel, Field

from src.ingestion.schema import ICSRCase
from src.generation.generator import GeneratedPADERReport, GeneratedSection
from src.verification.grounding_guard import GroundingGuard


class ReviewDecision(BaseModel):
    """Represents a review decision on an individual section."""
    section_id: str
    is_approved: bool
    reviewer_name: str
    reviewer_comments: Optional[str] = None
    reviewed_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class ReportAuditManifest(BaseModel):
    """Complete audit trail of the report review and sign-off process."""
    report_product: str
    report_version: str
    overall_status: str  # APPROVED, FLAGGED, PENDING
    decisions: List[ReviewDecision]
    audit_notes: List[str]
    signed_off_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class HITLReviewGate:
    """Coordinates human review workflows for regulatory reports."""

    def __init__(self, reviewer_name: str = "Qualified Pharmacovigilance Reviewer"):
        self.reviewer_name = reviewer_name

    def review_report(self, report: GeneratedPADERReport, interactive: bool = False, cases: Optional[List[ICSRCase]] = None, case_ids: Optional[List[int]] = None) -> Tuple[GeneratedPADERReport, ReportAuditManifest]:
        """
        Execute review workflow.
        In interactive mode, prompts the user via CLI.
        In automated/batch mode, validates grounding and applies auto-approval with audit tracking.
        """
        guard = GroundingGuard(report.analytics, cases=cases, case_ids=case_ids)
        decisions: List[ReviewDecision] = []
        audit_notes: List[str] = []
        all_approved = True

        for section in report.sections:
            fact_res = guard.verify_text(section.content_markdown)
            
            if interactive:
                print(f"\n=======================================================")
                print(f"REVIEWING: {section.title}")
                print(f"Grounding Score: {fact_res.grounding_fidelity_score}% | Verified: {fact_res.verified_claims_count}")
                print(f"-------------------------------------------------------")
                print(section.content_markdown[:300] + ("..." if len(section.content_markdown) > 300 else ""))
                print(f"-------------------------------------------------------")
                choice = input("Action: [A]pprove / [F]lag / [E]dit / [R]egenerate (default: A): ").strip().upper()
                if not choice:
                    choice = "A"
                    
                if choice == "A":
                    section.is_approved = True
                    decisions.append(ReviewDecision(
                        section_id=section.section_id,
                        is_approved=True,
                        reviewer_name=self.reviewer_name,
                        reviewer_comments="Approved during interactive safety review."
                    ))
                else:
                    comments = input("Enter reviewer comments/rationale: ").strip()
                    section.is_approved = False
                    section.reviewer_notes = comments
                    all_approved = False
                    decisions.append(ReviewDecision(
                        section_id=section.section_id,
                        is_approved=False,
                        reviewer_name=self.reviewer_name,
                        reviewer_comments=comments
                    ))
            else:
                is_ok = fact_res.is_fully_grounded
                section.is_approved = is_ok
                if not is_ok:
                    all_approved = False
                    note = f"Section flagged due to {fact_res.unverified_claims_count} unverified tokens."
                    section.reviewer_notes = note
                    audit_notes.append(f"{section.section_id}: {note}")
                else:
                    audit_notes.append(f"{section.section_id}: Grounding verified ({fact_res.grounding_fidelity_score}%).")
                    
                decisions.append(ReviewDecision(
                    section_id=section.section_id,
                    is_approved=is_ok,
                    reviewer_name=self.reviewer_name,
                    reviewer_comments="Automated compliance check passed." if is_ok else "Flagged for manual inspection."
                ))

        manifest = ReportAuditManifest(
            report_product=report.product_name,
            report_version=report.version,
            overall_status="APPROVED" if all_approved else "FLAGGED",
            decisions=decisions,
            audit_notes=audit_notes
        )
        
        return report, manifest
