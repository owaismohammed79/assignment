from __future__ import annotations

from pathlib import Path

import pandas as pd

from backend.ingest.columns import (
    EVIDENCE_COLUMNS,
    FINANCE_COLUMNS,
    PERFORMANCE_COLUMNS,
    SCHOOL_COLUMN_MAP,
    SCHOOL_NUMERIC_COLUMNS,
    SCHOOL_SOURCE_COLUMNS,
    SCHOOL_TEXT_COLUMNS,
)


class SchemaError(ValueError):
    """Raised when a source CSV does not match the expected schema."""


def _read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise SchemaError(f"Missing file: {path}")
    try:
        return pd.read_csv(path)
    except Exception as exc:  # pragma: no cover - pandas parse errors
        raise SchemaError(f"Could not read {path.name}: {exc}") from exc


def _require_columns(df: pd.DataFrame, expected: list[str], path: Path) -> None:
    actual = list(df.columns)
    if actual != expected:
        missing = [col for col in expected if col not in actual]
        extra = [col for col in actual if col not in expected]
        raise SchemaError(
            f"{path.name} schema mismatch. "
            f"Expected {len(expected)} columns in a fixed order. "
            f"Missing: {missing or 'none'}. Extra: {extra or 'none'}. "
            f"Got: {actual}"
        )


def _require_numeric(df: pd.DataFrame, columns: list[str], path: Path) -> None:
    for column in columns:
        converted = pd.to_numeric(df[column], errors="coerce")
        if converted.isna().any():
            bad = int(converted.isna().sum())
            raise SchemaError(
                f"{path.name}: column '{column}' must be numeric; {bad} value(s) could not be parsed."
            )


def _require_text(df: pd.DataFrame, columns: list[str], path: Path) -> None:
    for column in columns:
        if df[column].isna().any():
            raise SchemaError(f"{path.name}: column '{column}' has empty values.")
        if not pd.api.types.is_string_dtype(df[column]) and df[column].dtype != object:
            # pandas may still load mixed values as object; reject clearly numeric text columns
            if pd.api.types.is_numeric_dtype(df[column]):
                raise SchemaError(
                    f"{path.name}: column '{column}' must be text, got {df[column].dtype}."
                )


def validate_school_csv(path: Path) -> pd.DataFrame:
    df = _read_csv(path)
    _require_columns(df, SCHOOL_SOURCE_COLUMNS, path)
    renamed = df.rename(columns=SCHOOL_COLUMN_MAP)
    _require_numeric(renamed, SCHOOL_NUMERIC_COLUMNS, path)
    _require_text(renamed, SCHOOL_TEXT_COLUMNS, path)
    yes_no = {"Yes", "No"}
    for column in ("pbl_conducted", "evidence_submitted"):
        values = set(renamed[column].astype(str).unique())
        if not values.issubset(yes_no):
            raise SchemaError(
                f"{path.name}: column '{column}' must contain only Yes/No, got {sorted(values)}."
            )
    if renamed.empty:
        raise SchemaError(f"{path.name}: file has no data rows.")
    return renamed


def validate_simple_csv(path: Path, expected: list[str], numeric: list[str], text: list[str]) -> pd.DataFrame:
    df = _read_csv(path)
    _require_columns(df, expected, path)
    _require_numeric(df, numeric, path)
    _require_text(df, text, path)
    if df.empty:
        raise SchemaError(f"{path.name}: file has no data rows.")
    return df


def validate_finance_csv(path: Path) -> pd.DataFrame:
    return validate_simple_csv(
        path,
        FINANCE_COLUMNS,
        [
            "approved_budget_units",
            "monthly_utilized_units",
            "cumulative_utilized_units",
            "cumulative_utilization_rate",
        ],
        [
            "grant_id",
            "donor",
            "grant_name",
            "period_start",
            "period_end",
            "covered_districts",
            "reporting_month",
            "budget_line",
            "finance_note",
        ],
    )


def validate_performance_csv(path: Path) -> pd.DataFrame:
    return validate_simple_csv(
        path,
        PERFORMANCE_COLUMNS,
        [
            "sampled_school_records",
            "schools_completed_pbl",
            "pbl_completion_rate",
            "schools_with_evidence",
            "evidence_submission_rate",
            "total_enrollment",
            "total_attendance",
            "attendance_rate",
        ],
        [
            "grant_id",
            "donor",
            "grant_name",
            "reporting_month",
            "period_end_date",
            "report_due_date",
            "report_status",
            "covered_districts",
            "risk_status",
            "milestone_summary",
            "draft_report_text",
        ],
    )


def validate_evidence_csv(path: Path) -> pd.DataFrame:
    return validate_simple_csv(
        path,
        EVIDENCE_COLUMNS,
        [],
        EVIDENCE_COLUMNS,
    )
