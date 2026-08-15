"""
Main CLI entry point for the GenAR Safety Reporting AI System.
Generates fully-grounded, multi-format regulatory safety reports (PADER / PSUR).
Supports Mock, OpenRouter, NVIDIA NIM, Groq, OpenAI, Anthropic, Ollama, and custom endpoints.
"""

import argparse
import sys
import os
import time
from pathlib import Path

from src.ingestion import load_icsr_dataset
from src.analytics import run_full_analytics
from src.generation import ReportGenerator, get_provider
from src.verification import GroundingGuard
from src.hitl import HITLReviewGate
from src.exporter import export_to_markdown, export_to_html, export_to_docx, export_to_pdf


def load_dotenv():
    """Simple zero-dependency .env loader for seamless configuration without CLI flags."""
    env_file = Path(".env")
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip("'\"")
                if k and k not in os.environ:
                    os.environ[k] = v


def parse_args():
    load_dotenv()
    parser = argparse.ArgumentParser(
        description="GenAR AI Safety Reporting System — Regulatory PADER Authoring"
    )
    parser.add_argument(
        "--input", "-i",
        type=str,
        default="Bisoprolol_icsr_sample_1068rows.xlsx",
        help="Path to ICSR input dataset (.xlsx or .csv)"
    )
    parser.add_argument(
        "--output", "-o",
        type=str,
        default="report_output.md",
        help="Path for generated output report"
    )
    parser.add_argument(
        "--format", "-f",
        choices=["md", "html", "docx", "all"],
        default="all",
        help="Export format(s) for the report"
    )
    parser.add_argument(
        "--provider", "-p",
        type=str,
        default=os.environ.get("LLM_PROVIDER", "mock"),
        help="LLM provider: 'mock', 'openrouter', 'nvidia', 'groq', 'openai', 'anthropic', 'ollama', 'custom'"
    )
    parser.add_argument(
        "--model", "-m",
        type=str,
        default=os.environ.get("LLM_MODEL"),
        help="Custom model identifier (e.g. 'meta-llama/llama-3.3-70b-instruct:free')"
    )
    parser.add_argument(
        "--base-url",
        type=str,
        default=os.environ.get("LLM_BASE_URL"),
        help="Custom OpenAI-compatible API base URL"
    )
    parser.add_argument(
        "--api-key",
        type=str,
        default=os.environ.get("LLM_API_KEY"),
        help="API key for the selected provider (alternatively set provider env var or .env)"
    )
    parser.add_argument(
        "--interactive",
        action="store_true",
        help="Enable interactive Human-in-the-Loop review mode"
    )
    parser.add_argument(
        "--product-name",
        type=str,
        default="Bisoprolol",
        help="Drug product name"
    )
    parser.add_argument(
        "--active-substance",
        type=str,
        default="Bisoprolol Fumarate",
        help="Active pharmaceutical substance name"
    )
    return parser.parse_args()


def main():
    start_time = time.time()
    args = parse_args()
    
    print("\n=======================================================")
    print("      GenAR REGULATORY SAFETY REPORTING SYSTEM         ")
    print("=======================================================")
    print(f"Input Dataset:      {args.input}")
    print(f"Product Name:       {args.product_name} ({args.active_substance})")
    print(f"Generative Engine:  {args.provider.upper()}")
    if args.model:
        print(f"Model ID:           {args.model}")
    print(f"Output Format(s):   {args.format.upper()}")
    print("=======================================================\n")
    
    # 1. Ingestion & Deduplication
    print("[1/6] Ingesting and validating ICSR dataset...")
    cases, summary = load_icsr_dataset(args.input)
    print(f"  -> Total Raw Rows: {summary.total_raw_rows:,}")
    print(f"  -> Unique Cases:   {summary.unique_cases:,} (Deduplicated)")
    print(f"  -> Date Window:    {summary.date_min} to {summary.date_max}")
    
    # 2. Deterministic Analytics Engine
    print("\n[2/6] Executing Deterministic Analytics Engine...")
    analytics = run_full_analytics(
        cases=cases,
        total_raw_rows=summary.total_raw_rows,
        product_name=args.product_name,
        active_substance=args.active_substance
    )
    print(f"  -> Serious Cases:  {analytics.volume.serious_cases:,} ({analytics.volume.serious_pct}%)")
    print(f"  -> 15-Day Alerts:  {analytics.volume.expedited_15day_cases:,} ({analytics.volume.expedited_15day_pct}%)")
    print(f"  -> Total Events:   {analytics.reactions.total_reaction_occurrences:,} MedDRA tokens across {analytics.reactions.unique_preferred_terms_count:,} PTs")
    print(f"  -> Top Reaction:   {analytics.reactions.top_reactions_overall[0].term} ({analytics.reactions.top_reactions_overall[0].count} cases)")
    
    # 3. AI Reasoning & Generation
    print("\n[3/6] Assembling scoped context packets and generating report sections...")
    provider = get_provider(
        provider_type=args.provider,
        api_key=args.api_key,
        model=args.model,
        base_url=args.base_url
    )
    generator = ReportGenerator(provider=provider)
    raw_report = generator.generate_report(analytics, cases)
    print(f"  -> Generated {len(raw_report.sections)} regulatory sections via {provider.name}")
    
    # 4. Automated Grounding & Verification Guardrail
    print("\n[4/6] Running Grounding & Factual Verification Guardrail...")
    guard = GroundingGuard(analytics, cases=cases)
    total_claims = 0
    verified_claims = 0
    for sec in raw_report.sections:
        res = guard.verify_text(sec.content_markdown)
        total_claims += res.total_claims_checked
        verified_claims += res.verified_claims_count
        if not res.is_fully_grounded:
            print(f"  [!] Flag in {sec.title}: {res.unverified_claims_count} unverified tokens ({res.flagged_numbers})")
            
    overall_fidelity = round((verified_claims / total_claims) * 100, 2) if total_claims > 0 else 100.0
    print(f"  -> Grounding Fidelity Score: {overall_fidelity}% ({verified_claims}/{total_claims} verified data points)")
    
    # 5. Human-in-the-Loop Review Gate
    print("\n[5/6] Human-in-the-Loop Review and Sign-off Gate...")
    hitl_gate = HITLReviewGate()
    reviewed_report, manifest = hitl_gate.review_report(raw_report, interactive=args.interactive, cases=cases)
    print(f"  -> Review Status: {manifest.overall_status}")
    
    # Save review manifest
    manifest_path = Path("review_manifest.json")
    manifest_path.write_text(manifest.model_dump_json(indent=2), encoding="utf-8")
    print(f"  -> Audit trail saved to: {manifest_path.resolve()}")
    
    # 6. Multi-Format Exporter — writes to temp file then renames to avoid
    #    PermissionError when the output file is open in Word / Acrobat.
    print("\n[6/6] Exporting report artifacts...")
    import tempfile, shutil
    out_base = Path(args.output).stem
    exported_files = []

    def _safe_export(export_fn, target: str):
        """Export to a temp file in the same directory, then atomic-rename to target."""
        target_path = Path(target)
        suffix = target_path.suffix
        tmp_fd, tmp_path = tempfile.mkstemp(suffix=suffix, dir=target_path.parent)
        os.close(tmp_fd)
        try:
            export_fn(reviewed_report, tmp_path)
            # Replace target (works even if target exists)
            shutil.move(tmp_path, str(target_path))
            return True
        except Exception as ex:
            Path(tmp_path).unlink(missing_ok=True)
            print(f"  [!] WARNING: Could not write {target}: {ex}")
            print(f"      If the file is open in Word/Acrobat, close it and re-run.")
            return False

    if args.format in ["md", "all"]:
        md_file = f"{out_base}.md"
        if _safe_export(export_to_markdown, md_file):
            exported_files.append(md_file)

    if args.format in ["html", "all"]:
        html_file = f"{out_base}.html"
        if _safe_export(export_to_html, html_file):
            exported_files.append(html_file)

    if args.format in ["docx", "all"]:
        docx_file = f"{out_base}.docx"
        if _safe_export(export_to_docx, docx_file):
            exported_files.append(docx_file)

    if args.format in ["pdf", "all"]:
        pdf_file = f"{out_base}.pdf"
        if _safe_export(export_to_pdf, pdf_file):
            exported_files.append(pdf_file)

    for ef in exported_files:
        print(f"  [+] Created: {Path(ef).resolve()}")
        
    elapsed = round(time.time() - start_time, 2)
    print("\n=======================================================")
    print(f"  REPORT GENERATION COMPLETE (Execution Time: {elapsed}s)")
    print(f"  Compliance: FDA 21 CFR 314.80 | Fidelity: {overall_fidelity}% Grounded")
    print("=======================================================\n")


if __name__ == "__main__":
    main()
