"""
Version 1 Generic Manifest-Driven Reporting Pipeline.
Dynamically executes arbitrary regulatory report authoring tasks based on declarative YAML manifests.
"""

from typing import Dict, Any, List, Optional
from pathlib import Path
import yaml
from jinja2 import Template

from src.ingestion.loader import load_icsr_dataset
from src.ingestion.schema import ICSRCase
from src.analytics.engine import run_full_analytics
from src.analytics.models import FullReportAnalytics
from src.generation.providers import BaseLLMProvider, get_provider
from src.generation.generator import GeneratedSection, GeneratedPADERReport
from src.verification.grounding_guard import GroundingGuard
from version1.manifest_schema import ReportManifest, SectionManifest
from version1.evidence_graph import EvidenceGraph


class AnalysisRegistry:
    """Pluggable registry of reusable deterministic analysis calculators."""
    
    @staticmethod
    def resolve_analyses(required_keys: List[str], analytics: FullReportAnalytics, cases: List[ICSRCase]) -> Dict[str, Any]:
        """Extract and bundle requested analytical slices."""
        data_packet = {}
        for key in required_keys:
            if key == "volume":
                data_packet["volume"] = analytics.volume.model_dump()
            elif key == "demographics":
                data_packet["demographics"] = analytics.demographics.model_dump()
            elif key == "reactions":
                data_packet["reactions"] = analytics.reactions.model_dump()
            elif key == "outcomes":
                data_packet["outcomes"] = analytics.outcomes.model_dump()
            elif key == "temporal":
                data_packet["temporal"] = analytics.temporal.model_dump()
            elif key == "tabulations":
                data_packet["tabulation_15day"] = [r.model_dump() for r in analytics.tabulation_15day]
                data_packet["tabulation_all_icsr"] = [r.model_dump() for r in analytics.tabulation_all_icsr]
            elif key == "history_of_actions":
                data_packet["history_of_actions"] = analytics.history_of_actions.model_dump()
            elif key == "case_listing":
                data_packet["indexed_case_count"] = len(cases)
        return data_packet


class ManifestReportPipeline:
    """Universal report generation engine powered by declarative manifests."""
    
    def __init__(self, manifest: ReportManifest, provider: Optional[BaseLLMProvider] = None):
        self.manifest = manifest
        self.provider = provider or get_provider("mock")
        self.evidence_graph = EvidenceGraph(report_id=f"{manifest.report_type_id}-report")

    @classmethod
    def from_yaml(cls, yaml_path: str, provider: Optional[BaseLLMProvider] = None) -> "ManifestReportPipeline":
        """Load pipeline from a YAML manifest file."""
        content = Path(yaml_path).read_text(encoding="utf-8")
        data = yaml.safe_load(content)
        manifest = ReportManifest(**data)
        return cls(manifest=manifest, provider=provider)

    def execute(self, dataset_path: str, product_name: str = "Bisoprolol", active_substance: str = "Bisoprolol Fumarate") -> GeneratedPADERReport:
        """Execute the manifest-defined reporting workflow."""
        # 1. Ingest dataset
        cases, summary = load_icsr_dataset(dataset_path)
        
        # Track raw dataset in evidence graph
        raw_node = self.evidence_graph.add_node(
            node_id="raw_icsr_dataset",
            node_type="RAW_DATA",
            label=f"Dataset: {Path(dataset_path).name}",
            value={"rows": summary.total_raw_rows, "cases": summary.unique_cases}
        )
        
        # 2. Run deterministic analytics
        analytics = run_full_analytics(cases, summary.total_raw_rows, product_name=product_name, active_substance=active_substance)
        
        # Track metric nodes in evidence graph
        metric_node_vol = self.evidence_graph.add_node(
            node_id="metric_volume",
            node_type="DETERMINISTIC_METRIC",
            label="Volume Analytics",
            value=analytics.volume.model_dump(),
            parents=[raw_node.node_id]
        )
        metric_node_react = self.evidence_graph.add_node(
            node_id="metric_reactions",
            node_type="DETERMINISTIC_METRIC",
            label="Reaction Analytics",
            value=analytics.reactions.model_dump(),
            parents=[raw_node.node_id]
        )
        
        # 3. Generate each manifest-declared section
        sections: List[GeneratedSection] = []
        guard = GroundingGuard(analytics, cases=cases)
        
        for sec_manifest in self.manifest.sections:
            # Resolve requested analyses
            packet_data = AnalysisRegistry.resolve_analyses(sec_manifest.required_analyses, analytics, cases)
            packet_data["product_name"] = product_name
            packet_data["active_substance"] = active_substance
            
            # Track packet node
            packet_node = self.evidence_graph.add_node(
                node_id=f"packet_{sec_manifest.section_id}",
                node_type="SECTION_PACKET",
                label=f"Evidence Packet: {sec_manifest.title}",
                value=packet_data,
                parents=[metric_node_vol.node_id, metric_node_react.node_id]
            )
            
            # Render prompt template
            try:
                tmpl = Template(sec_manifest.prompt_template)
                rendered_prompt = tmpl.render(**packet_data)
            except Exception:
                rendered_prompt = sec_manifest.prompt_template
                
            system_prompt = f"You are a regulatory writer generating {sec_manifest.title} under {self.manifest.regulatory_framework}."
            
            # Generate section text
            generated_content = self.provider.generate(
                system_prompt=system_prompt,
                user_prompt=rendered_prompt
            )
            
            # Grounding verification
            fact_res = guard.verify_text(generated_content)
            
            # Track claim node
            self.evidence_graph.add_node(
                node_id=f"claim_{sec_manifest.section_id}",
                node_type="REPORT_CLAIM",
                label=f"Generated Section: {sec_manifest.title}",
                value=generated_content[:150] + "...",
                parents=[packet_node.node_id],
                metadata={"grounding_score": fact_res.grounding_fidelity_score, "verified": fact_res.is_fully_grounded}
            )
            
            sections.append(GeneratedSection(
                section_id=sec_manifest.section_id,
                section_number=sec_manifest.section_number,
                title=sec_manifest.title,
                content_markdown=generated_content,
                evidence_packet=packet_data,
                provider_name=self.provider.name,
                is_approved=fact_res.is_fully_grounded
            ))
            
        return GeneratedPADERReport(
            product_name=product_name,
            active_substance=active_substance,
            reporting_period_start=analytics.reporting_period_start,
            reporting_period_end=analytics.reporting_period_end,
            sections=sections,
            analytics=analytics,
            provider_used=self.provider.name
        )
