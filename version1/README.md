# Version 1: Universal Regulatory Reporting Architecture (Design & Implementation)

## 1. Architectural Vision: Beyond PADER to Universal Safety Authoring
The core challenge in regulatory AI engineering is not building a hardcoded "PADER generator"—it is designing an extensible, traceable, deterministic-AI hybrid system capable of generating any periodic or clinical safety report (**PADER, PSUR/PBRER, DSUR, CSR**) purely through **declarative configuration and data pipelines**, without rewriting core application logic.

```mermaid
flowchart TD
    subgraph DataSources ["Multi-Source Ingestion Layer"]
        D1["Spontaneous ICSRs (E2B / FAERS)"]
        D2["Clinical Trials Safety DB (EDC)"]
        D3["Company Core Data Sheet (CCDS / RSI)"]
        D4["Patient Exposure & Sales Metrics"]
    end

    subgraph CoreRegistry ["Pluggable Analysis Registry (Deterministic)"]
        A1["Volume & Seriousness Calculator"]
        A2["MedDRA PT Frequency & Disproportionality"]
        A3["Demographic Stratifier"]
        A4["Temporal & Outcome Trend Analyzer"]
        A5["Summary Tabulator (FDA / ICH Tables)"]
    end

    subgraph DeclarativeManifests ["Declarative Report Manifests (YAML)"]
        M1["pader_manifest.yaml (FDA 21 CFR 314.80)"]
        M2["psur_manifest.yaml (ICH E2C / GVP VII)"]
        M3["dsur_manifest.yaml (ICH E2F Clinical)"]
        M4["csr_manifest.yaml (ICH E3)"]
    end

    subgraph ExecutionEngine ["Manifest-Driven Pipeline & Evidence DAG"]
        DeclarativeManifests --> PipelineEngine["ManifestReportPipeline"]
        DataSources --> CoreRegistry
        CoreRegistry --> PipelineEngine
        PipelineEngine --> EvidenceGraph["Evidence DAG Lineage Engine"]
        PipelineEngine --> ScopedPackets["Scoped Context Builder"]
    end

    subgraph AIGeneration ["Generative Layer & Guardrails"]
        ScopedPackets --> MultiLLM["LLM Reasoner (Temperature = 0.1)"]
        MultiLLM --> GroundingGuard["Automated Grounding Guardrail"]
        GroundingGuard --> HITLReview["HITL Review Gate (Sign-off Manifest)"]
        HITLReview --> MultiFormatExport["Multi-Format Exporter (MD, HTML, DOCX, PDF)"]
    end
```

---

## 2. Core Architectural Pillars of Version 1

### Pillar 1: Declarative Section Manifests (`version1/manifest_schema.py`)
Each report type is expressed as a declarative YAML specification containing:
- **`required_data_sources`**: List of input schemas required (e.g. ICSRs, exposure estimates, product labeling).
- **`required_analyses`**: Explicit dependency declaration for each section, decoupling the analysis calculators from the prompt layer.
- **`prompt_template`**: Jinja2 templated prompt populated only with the approved analytical slice.
- **`grounding_policy`**: Configurable tolerance thresholds, prohibited causal phrases, and mandatory negative finding declarations.

### Pillar 2: Pluggable Analysis Registry (`version1/pipeline.py`)
Deterministic statistical routines are decoupled from report types and registered as modular, stateless analyzers:
- The same `compute_volume_analytics` and `compute_reaction_analytics` routines power FDA PADER Table 1 as well as EU PSUR summary tabulations and DSUR trial event tables.
- Adding a new analytical capability (e.g. PRR/ROR disproportionality scores or Kaplan-Meier time-to-onset) requires implementing a single calculator registered in `AnalysisRegistry`—all report manifests immediately gain access to it.

### Pillar 3: Bidirectional Evidence Lineage Graph (`version1/evidence_graph.py`)
Every data point in the generated report is tracked in a Directed Acyclic Graph (DAG):
$$\text{Raw Dataset Row} \longrightarrow \text{Deterministic Metric} \longrightarrow \text{Section Context Packet} \longrightarrow \text{Report Claim / Sentence}$$
- **Click-to-Source Traceability**: Reviewers can click any generated sentence or cell in the HTML export to inspect the exact upstream calculation and raw ICSR identifiers that produced it.
- **Audit Lineage Export**: Generates compliant audit trails (`review_manifest.json`) verifying 100% data provenance for regulatory inspectors.

### Pillar 4: Continuous Automated Quality Assurance & Evaluation (`src/verification/evaluator.py`)
To scale to thousands of periodic reports without manual verification bottlenecks:
- **Numerical AST / Regex Extraction**: Parses all quantitative assertions from generated text and performs set-theoretic membership checks against the deterministic knowledge store.
- **Causal Overreach Filter**: Detects and rejects unauthorized causal inferences (e.g., claiming a drug *causes* an event without epidemiological comparator arms).
- **Factual Fidelity Metric ($F \ge 98\%$)**: Enforces automated CI/CD gating before reports can be submitted for human review.

---

## 3. Generalization Comparison Matrix

| Regulatory Report Type | Target Regulatory Authority | Core Data Sources | Key Analyses Required | Supported in V1 via Manifest? |
|---|---|---|---|---|
| **FDA PADER** | US FDA (21 CFR 314.80) | Postmarketing ICSRs | 15-day alerts, spontaneous vs study counts, top PTs, actions | **Yes** (`pader_manifest.yaml`) |
| **ICH PSUR / PBRER** | EMA / Health Canada / PMDA | ICSRs, Exposure, SmPC | Cumulative & interval tabulations, benefit-risk balance | **Yes** (`psur_manifest.yaml`) |
| **ICH DSUR** | Global IND/CTA Authorities | Clinical trials DB, IB | SUSAR analysis, Phase 1-3 trial progress, trial dropouts | **Yes** (`dsur_manifest.yaml`) |
| **Clinical Study Report (CSR)**| Global Registration Files | Patient CRF data, SAP | Efficacy endpoints, safety lab tables, individual narratives| **Extensible** (manifest + CRF loader) |

---

## 4. Summary of Version 1 Artifacts
1. `version1/manifest_schema.py`: Pydantic schema for declarative report and section definitions.
2. `version1/manifests/pader_manifest.yaml`: Complete PADER manifest.
3. `version1/manifests/psur_manifest.yaml`: Complete PSUR/PBRER manifest.
4. `version1/manifests/dsur_manifest.yaml`: Complete DSUR development safety manifest.
5. `version1/evidence_graph.py`: Full DAG evidence lineage engine.
6. `version1/pipeline.py`: Universal manifest execution engine with pluggable `AnalysisRegistry`.
