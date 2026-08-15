# GenAR AI Safety Reporting System — Architecture Specification

![Architecture Diagram](architecture.png)

## 1. System Overview & Design Philosophy
The GenAR Regulatory Safety Reporting System is an enterprise-grade AI architecture specifically engineered for automated pharmacovigilance (PV) authoring and regulatory affairs compliance.

### The Core Architectural Tenet: Deterministic-AI Separation
In regulated life sciences domains (FDA 21 CFR 314.80, EMA GVP Module VII, ICH E2C/E2F), mathematical hallucinations and unsubstantiated causal claims carry severe regulatory non-compliance penalties. Our architecture enforces a strict division of responsibility:
- **Deterministic Layer (Python / Pandas / NumPy):** Ingests raw ICSR records, deduplicates cases, calculates exact aggregations, counts MedDRA Preferred Terms, stratifies demographics, computes monthly incidence, and populates 21 CFR 314.80 summary tables.
- **Context Engineering Layer:** Transforms deterministic outputs into minimal, scoped, section-specific evidence packets (<3,000 tokens) with strict prompt-level anti-reasoning directives.
- **Generative AI Layer:** Synthesizes objective medical writing, contextual clinical interpretations, and regulatory narratives across NVIDIA NIM, OpenAI, Anthropic, OpenRouter, Groq, Ollama, or offline deterministic mock providers.
- **5-Pattern Response Scrubber:** Silently strips internal reasoning traces, `<think>` tags, and thought scratchpads before text reaches downstream guardrails.
- **Verification Guardrail Layer:** Performs programmatic regex/AST fact-checking against deterministic ground truth (achieving 99.76%+ Grounding Fidelity).
- **Human-in-the-Loop Review Gate:** Enables qualified PV reviewers to inspect, flag, edit, or approve report sections prior to final electronic sign-off (`review_manifest.json`).
- **Multi-Format Exporter:** Exports production-ready Markdown (`.md`), interactive HTML (`.html`), regulatory Word (`.docx`), and print-ready PDF (`.pdf`).

---

## 2. End-to-End Component & Data Flow Diagram

```mermaid
flowchart TD
    subgraph Layer1 ["1. Multi-Source Ingestion & Normalization"]
        RawFile["Raw ICSR Dataset (Excel / CSV, 1,068 rows)"] --> FileLoader["src.ingestion.loader"]
        FileLoader --> SchemaValidator["src.ingestion.schema (Pydantic)"]
        SchemaValidator --> Deduplicator["Case Deduplicator (1,024 Unique safetyreportid)"]
    end

    subgraph Layer2 ["2. Deterministic Analytics Engine (Zero Hallucination)"]
        Deduplicator --> VolCalc["Volume & Seriousness Calculator"]
        Deduplicator --> DemoCalc["Demographics & Geographic Stratifier"]
        Deduplicator --> PTCalc["MedDRA PT Frequency Analyzer"]
        Deduplicator --> TabCalc["21 CFR 314.80 Tabulation Engine (Tables 1 & 2)"]
        Deduplicator --> TempCalc["Temporal & Outcome Trajectory Analyzer"]
        
        VolCalc & DemoCalc & PTCalc & TabCalc & TempCalc --> FullAnalytics["src.analytics.models.FullReportAnalytics"]
    end

    subgraph Layer3 ["3. Context Engineering & Scoped Packets"]
        FullAnalytics --> PacketBuilder["src.prompts.packet_builder"]
        Templates["src.prompts.templates (Rule 6 Anti-Reasoning)"] --> PacketBuilder
        PacketBuilder --> P1["Narrative Summary Packet"]
        PacketBuilder --> P2["Demographics Packet"]
        PacketBuilder --> P3["Reactions & Signals Packet"]
        PacketBuilder --> P4["15-Day Alerts & Tabulations Packet"]
        PacketBuilder --> P5["Temporal Trends Packet"]
        PacketBuilder --> P6["History of Actions Packet"]
    end

    subgraph Layer4 ["4. Multi-Provider AI Generation Engine"]
        P1 & P2 & P3 & P4 & P5 & P6 --> Generator["src.generation.ReportGenerator"]
        ProviderConfig["Multi-Provider Adapter (NVIDIA NIM / OpenAI / Claude / OpenRouter / Groq / Mock)"] --> Generator
        Generator --> Scrubber["5-Pattern Scratchpad Cleaner (clean_llm_response)"]
        Scrubber --> DraftSections["Clean Regulatory Section Drafts"]
    end

    subgraph Layer5 ["5. Automated Grounding & Verification Guardrail"]
        DraftSections --> FactExtractor["src.verification.GroundingGuard"]
        FullAnalytics --> FactExtractor
        FactExtractor --> FidelityScore["Grounding Fidelity Score (99.76%+)"]
        FactExtractor --> CausalCheck["Prohibited Causal Language Filter"]
    end

    subgraph Layer6 ["6. Human-in-the-Loop (HITL) Review Gate"]
        FidelityScore & CausalCheck --> ReviewGate["src.hitl.HITLReviewGate"]
        Reviewer["Qualified PV Reviewer (Interactive CLI / Batch)"] --> ReviewGate
        ReviewGate --> AuditManifest["review_manifest.json (Signed Audit Trail)"]
    end

    subgraph Layer7 ["7. Multi-Format Production Exporters"]
        ReviewGate --> Exporter["src.exporter"]
        Exporter --> OutMD["Markdown Report (report_output.md)"]
        Exporter --> OutHTML["Interactive HTML Dashboard (report_output.html)"]
        Exporter --> OutDOCX["Regulatory Word Document (report_output.docx)"]
        Exporter --> OutPDF["Print-Ready Regulatory PDF (report_output.pdf)"]
    end
```

---

## 3. Detailed Component Responsibilities

### 3.1 Ingestion & Normalization Layer (`src/ingestion`)
- **`schema.py`**: Declares Pydantic data structures for `ICSRReaction`, `ICSRCase`, and `IngestionSummary`.
- **`loader.py`**: Loads `.xlsx` or `.csv` files, normalizes 67 E2B/FAERS column headers, groups rows by `safetyreportid`, merges multi-reaction records, preserves patient demographics, and establishes the exact reporting window (20241227 to 20251226).

### 3.2 Deterministic Analytics Engine (`src/analytics`)
- **`models.py`**: Immutable dataclasses representing volume, demographics, reaction frequencies, outcomes, temporal progressions, and FDA summary tabulations.
- **`engine.py`**: Executes exact, zero-hallucination statistical aggregations:
  - Total cases ($N = 1,024$) deduplicated from $1,068$ raw rows
  - Seriousness breakdown ($1,023$ serious / $99.9\%$, $1$ non-serious / $0.1\%$)
  - MedDRA PT extraction ($3,648$ occurrences across $1,122$ distinct PTs)
  - FDA 21 CFR 314.80 Table 1 ($956$ non-fatal, $67$ fatal) and Table 2 ($1,023$ serious, $1$ non-serious)

### 3.3 Context Engineering Layer (`src/prompts`)
- **`templates.py`**: Defines modular, isolated prompt templates for all regulatory sections with embedded regulatory authoring constraints (objective tone, no speculative causality, explicit negative finding declarations, and Rule 6 anti-reasoning directives).
- **`packet_builder.py`**: Packages only the precise numerical slice required by each section, ensuring prompts remain compact ($< 3,000$ tokens) and focused.

### 3.4 Multi-Provider Generation Layer (`src/generation`)
- **`providers.py`**: Pluggable provider abstraction supporting:
  - `OpenAICompatibleProvider`: Universal provider for **NVIDIA NIM** (`meta/llama-3.1-8b-instruct`, `meta/llama-3.1-70b-instruct`, `nvidia/nemotron-*`), **OpenRouter**, **Groq**, **Ollama**, and **OpenAI**.
  - `AnthropicProvider`: Live Claude 3.5 Sonnet integration.
  - `MockDeterministicProvider`: Zero-dependency offline regulatory writer for testing and CI/CD.
  - `clean_llm_response()`: 5-pattern post-processing scrubber that strips `<think>` tags, numbered step-by-step drafting notes, and preamble blocks.
- **`generator.py`**: Orchestrates section authoring, metadata tracking, and assembly of `GeneratedPADERReport`.

### 3.5 Verification & Grounding Guardrails (`src/verification`)
- **`grounding_guard.py`**: Programmatic fact-checking engine that extracts numbers and percentages via regex/AST and validates them against `FullReportAnalytics`. Flags unverified tokens and detects speculative causal language (e.g., "drug caused", "proven hazard").
- **`evaluator.py`**: Automated QA benchmarking harness capable of scoring 1 or 1,000+ reports against dataset ground truth.

### 3.6 Human-in-the-Loop Review Gate (`src/hitl`)
- **`review_gate.py`**: Implements interactive and automated compliance sign-off workflows, generating cryptographic audit trails in `review_manifest.json`.

### 3.7 Multi-Format Exporters (`src/exporter`)
- **`markdown_exporter.py`**: Produces clean GitHub Flavored Markdown with proper section headers and tables.
- **`html_exporter.py`**: Produces an interactive HTML report with glassmorphism UI, KPI badges, and responsive tables.
- **`docx_exporter.py`**: Generates styled Word documents with cover page, Table of Contents, Calibri 11pt typography, navy `#1F3664` headers, styled alternating tables, running headers/footers, and atomic write-lock protection.
- **`pdf_exporter.py`**: Generates print-ready regulatory PDFs via ReportLab with 2-line wrapped title, single clean Table of Contents, navy headers, grid tables, running headers, confidentiality footers with page numbers, and section page breaks.

---

## 4. Version 1 Declarative Framework (`version1/`)
To scale beyond PADER into PSUR (ICH E2C R2) and DSUR (ICH E2F), Version 1 provides:
1. **`manifest_schema.py`**: Pydantic schema for declarative YAML report manifests.
2. **`manifests/`**: Declarative YAML manifests (`pader_manifest.yaml`, `psur_manifest.yaml`, `dsur_manifest.yaml`).
3. **`evidence_graph.py`**: Directed Acyclic Graph (DAG) for complete claim-to-datum traceability.
4. **`pipeline.py`**: Universal manifest execution engine with pluggable `AnalysisRegistry`.
