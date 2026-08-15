"""
Evidence Graph and Lineage Tracking Engine.
Builds a Directed Acyclic Graph (DAG) establishing complete bidirectional traceability
from raw ICSR dataset rows -> deterministic metrics -> prompt packets -> generated report claims.
"""

from typing import List, Dict, Any, Optional, Set
from pydantic import BaseModel, Field
from datetime import datetime, timezone
import json


class EvidenceNode(BaseModel):
    """Represents a node in the evidence lineage graph."""
    node_id: str
    node_type: str  # 'RAW_DATA', 'TRANSFORM', 'DETERMINISTIC_METRIC', 'SECTION_PACKET', 'REPORT_CLAIM'
    label: str
    value: Any
    metadata: Dict[str, Any] = Field(default_factory=dict)
    parents: List[str] = Field(default_factory=list, description="IDs of upstream dependency nodes")


class EvidenceEdge(BaseModel):
    """Represents a directed link between evidence nodes."""
    source_id: str
    target_id: str
    relation: str  # 'AGGREGATED_INTO', 'PACKAGED_FOR', 'CITED_BY', 'VALIDATED_AGAINST'


class EvidenceGraph(BaseModel):
    """Full lineage graph for a regulatory report."""
    report_id: str
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    nodes: Dict[str, EvidenceNode] = Field(default_factory=dict)
    edges: List[EvidenceEdge] = Field(default_factory=list)

    def add_node(self, node_id: str, node_type: str, label: str, value: Any, parents: Optional[List[str]] = None, metadata: Optional[Dict[str, Any]] = None) -> EvidenceNode:
        """Register a node and link incoming parent edges."""
        p_list = parents or []
        node = EvidenceNode(
            node_id=node_id,
            node_type=node_type,
            label=label,
            value=value,
            metadata=metadata or {},
            parents=p_list
        )
        self.nodes[node_id] = node
        for p in p_list:
            self.edges.append(EvidenceEdge(source_id=p, target_id=node_id, relation="DERIVED_FROM"))
        return node

    def trace_upstream_lineage(self, node_id: str) -> List[EvidenceNode]:
        """Traverse upstream parents to retrieve complete derivation path to raw source."""
        lineage = []
        visited = set()
        queue = [node_id]
        
        while queue:
            curr_id = queue.pop(0)
            if curr_id in visited or curr_id not in self.nodes:
                continue
            visited.add(curr_id)
            node = self.nodes[curr_id]
            lineage.append(node)
            for parent_id in node.parents:
                if parent_id not in visited:
                    queue.append(parent_id)
                    
        return lineage

    def get_grounding_audit_trail(self, claim_node_id: str) -> Dict[str, Any]:
        """Export human-readable verification trace for a specific report claim."""
        if claim_node_id not in self.nodes:
            raise KeyError(f"Claim node '{claim_node_id}' not found in evidence graph.")
            
        upstream = self.trace_upstream_lineage(claim_node_id)
        return {
            "claim": self.nodes[claim_node_id].model_dump(),
            "lineage_depth": len(upstream),
            "derivation_path": [n.model_dump() for n in upstream]
        }
