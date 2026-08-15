"""
Ingestion module for loading and parsing ICSR safety datasets.
"""

from typing import List, Tuple, Dict, Any, Optional
import pandas as pd
import numpy as np
from datetime import datetime
from pathlib import Path

from src.ingestion.schema import ICSRCase, ICSRReaction, IngestionSummary


OUTCOME_SEVERITY_RANK = {
    "fatal": 5,
    "not recovered/not resolved/ongoing": 4,
    "recovered with sequelae": 3,
    "recovered/resolved with sequelae": 3,
    "recovering/resolving": 2,
    "recovered/resolved": 1,
    "unknown": 0
}


def _clean_str(val: Any) -> Optional[str]:
    """Clean string values and handle NaNs."""
    if pd.isna(val):
        return None
    s = str(val).strip()
    return s if s and s.lower() != 'nan' else None


def _clean_bool(val: Any, true_values=("yes", "true", "1", "serious")) -> bool:
    """Safely convert cell to boolean."""
    if pd.isna(val):
        return False
    s = str(val).strip().lower()
    return any(s == tv or s.startswith(tv) for tv in true_values)


def _clean_float(val: Any) -> Optional[float]:
    """Safely convert cell to float."""
    if pd.isna(val):
        return None
    try:
        return float(val)
    except (ValueError, TypeError):
        return None


def _get_first_non_null(group: pd.DataFrame, col: str) -> Any:
    """Extract first non-null value for a column across rows of a case."""
    if col not in group.columns:
        return None
    non_nulls = group[col].dropna()
    return non_nulls.iloc[0] if len(non_nulls) > 0 else None


def _parse_reactions_and_outcomes(group: pd.DataFrame) -> Tuple[List[ICSRReaction], str]:
    """
    Parse reactions and outcomes across all rows for a single case ID.
    Handles comma-separated PTs and outcomes within individual rows.
    """
    reactions: List[ICSRReaction] = []
    all_outcomes: List[str] = []
    
    for _, row in group.iterrows():
        pt_raw = _clean_str(row.get("patient_reaction_reactionmeddrapt"))
        out_raw = _clean_str(row.get("patient_reaction_reactionoutcome"))
        ver_raw = _clean_str(row.get("patient_reaction_reactionmeddraversionpt"))
        
        pts = [p.strip() for p in pt_raw.split(",")] if pt_raw else []
        outs = [o.strip() for o in out_raw.split(",")] if out_raw else []
        
        for i, pt in enumerate(pts):
            if not pt:
                continue
            outcome_val = outs[i] if i < len(outs) else (outs[0] if outs else "unknown")
            outcome_clean = outcome_val.lower().strip()
            
            reactions.append(ICSRReaction(
                preferred_term=pt,
                outcome=outcome_clean,
                meddra_version=ver_raw
            ))
            all_outcomes.append(outcome_clean)
            
    if not all_outcomes:
        worst_outcome = "unknown"
    else:
        worst_outcome = max(all_outcomes, key=lambda x: OUTCOME_SEVERITY_RANK.get(x, 0))
        
    return reactions, worst_outcome


def load_icsr_dataset(file_path: str) -> Tuple[List[ICSRCase], IngestionSummary]:
    """
    Load an ICSR dataset from Excel (.xlsx) or CSV, validate fields,
    and deduplicate into structured ICSRCase instances.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Dataset file not found: {file_path}")
        
    if path.suffix.lower() in ['.xlsx', '.xls']:
        df = pd.read_excel(file_path)
    elif path.suffix.lower() == '.csv':
        df = pd.read_csv(file_path)
    else:
        raise ValueError(f"Unsupported file format: {path.suffix}. Expected .xlsx or .csv")
        
    df.columns = [str(c).strip() for c in df.columns]
    
    total_raw_rows = len(df)
    unique_report_ids = df['safetyreportid'].unique()
    unique_cases_count = len(unique_report_ids)
    
    cases: List[ICSRCase] = []
    products_found = set()
    quality_notes: List[str] = []
    
    for sid, group in df.groupby('safetyreportid', sort=False):
        first_row = group.iloc[0]
        reactions, worst_outcome = _parse_reactions_and_outcomes(group)
        
        prod = _clean_str(_get_first_non_null(group, "patient_drug_medicinalproduct"))
        if prod:
            products_found.add(prod)
        substance = _clean_str(_get_first_non_null(group, "patient_drug_activesubstance_activesubstancename"))
        
        ind_raw = _clean_str(_get_first_non_null(group, "patient_drug_drugindication"))
        indications = [i.strip() for i in ind_raw.split(",") if i.strip()] if ind_raw else []
        
        rec_date_str = _clean_str(_get_first_non_null(group, "receivedate"))
        receipt_date_str = _clean_str(_get_first_non_null(group, "receiptdate"))
        
        report_dt = None
        raw_rep_dt = _get_first_non_null(group, "report_date")
        if raw_rep_dt is not None and pd.notna(raw_rep_dt):
            try:
                report_dt = pd.to_datetime(raw_rep_dt).to_pydatetime()
            except Exception:
                pass
                
        age = _clean_float(_get_first_non_null(group, "patient_patientonsetage"))
        age_unit = _clean_str(_get_first_non_null(group, "patient_patientonsetageunit"))
        
        sex_raw = _clean_str(_get_first_non_null(group, "patient_patientsex"))
        sex = sex_raw.lower() if sex_raw else "unknown"
        
        occur_c = _clean_str(_get_first_non_null(group, "occurcountry"))
        primary_c = _clean_str(_get_first_non_null(group, "primarysource_reportercountry"))
        
        case = ICSRCase(
            safetyreportid=int(sid),
            safetyreportversion=int(first_row.get("safetyreportversion", 1)),
            receivedate=rec_date_str,
            receiptdate=receipt_date_str,
            report_date=report_dt,
            patient_sex=sex,
            patient_age=age,
            patient_age_unit=age_unit,
            patient_weight=_clean_float(_get_first_non_null(group, "patient_patientweight")),
            occur_country=occur_c.lower() if occur_c else None,
            primarysource_country=primary_c.lower() if primary_c else None,
            report_type=_clean_str(first_row.get("reporttype")),
            primarysource_qualification=_clean_str(first_row.get("primarysource_qualification")),
            sender_organization=_clean_str(first_row.get("sender_senderorganization")),
            receiver_organization=_clean_str(first_row.get("receiver_receiverorganization")),
            is_serious=_clean_bool(first_row.get("serious"), true_values=["serious", "yes", "1"]),
            fulfillexpeditecriteria=_clean_bool(first_row.get("fulfillexpeditecriteria"), true_values=["yes", "1"]),
            seriousness_death=_clean_bool(first_row.get("seriousnessdeath"), true_values=["yes", "1"]),
            seriousness_lifethreatening=_clean_bool(first_row.get("seriousnesslifethreatening"), true_values=["yes", "1"]),
            seriousness_hospitalization=_clean_bool(first_row.get("seriousnesshospitalization"), true_values=["yes", "1"]),
            seriousness_disabling=_clean_bool(first_row.get("seriousnessdisabling"), true_values=["yes", "1"]),
            seriousness_congenital_anomali=_clean_bool(first_row.get("seriousnesscongenitalanomali"), true_values=["yes", "1"]),
            seriousness_other=_clean_bool(first_row.get("seriousnessother"), true_values=["yes", "1"]),
            medicinal_product=prod,
            active_substance=substance,
            indications=indications,
            dosage_text=_clean_str(first_row.get("patient_drug_drugdosagetext")),
            administration_route=_clean_str(first_row.get("patient_drug_drugadministrationroute")),
            action_drug=_clean_str(first_row.get("patient_drug_actiondrug")),
            reactions=reactions,
            worst_outcome=worst_outcome,
            clinical_narrative=_clean_str(_get_first_non_null(group, "patient_summary_narrativeincludeclinical")),
            literature_reference=_clean_str(_get_first_non_null(group, "primarysource_literaturereference")),
            is_duplicate=pd.notna(first_row.get("duplicate")) and first_row.get("duplicate") == 1
        )
        cases.append(case)
        
    rec_dates = [c.receivedate for c in cases if c.receivedate]
    date_min = min(rec_dates) if rec_dates else None
    date_max = max(rec_dates) if rec_dates else None
    
    multi_rows = len(df) - unique_cases_count
    quality_notes.append(f"Deduplicated {total_raw_rows} rows into {unique_cases_count} unique case safety reports ({multi_rows} multi-reaction rows merged).")
    quality_notes.append(f"Reporting window identified from data: {date_min} to {date_max}.")
    
    summary = IngestionSummary(
        source_file=path.name,
        total_raw_rows=total_raw_rows,
        unique_cases=unique_cases_count,
        multi_reaction_rows_count=multi_rows,
        date_min=date_min,
        date_max=date_max,
        products_found=sorted(list(products_found)),
        data_quality_notes=quality_notes
    )
    
    return cases, summary
