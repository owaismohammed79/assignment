from __future__ import annotations

from typing import Any

import pandas as pd

from backend.db import connect
from backend.ingest.columns import ALL, GRADES, SUBJECTS
from backend.ingest.declare import (
    declared_grades,
    declared_subjects,
    school_in_grade_subject_filter,
)
from backend.risk.engine import classify_indicator, classify_overall, load_thresholds

MONTHS = ["2025-07", "2025-08", "2025-09"]
PREV_MONTH = {"2025-08": "2025-07", "2025-09": "2025-08"}
ATT_COLUMNS = [
    "att_c6_sci",
    "att_c6_math",
    "att_c7_sci",
    "att_c7_math",
    "att_c8_sci",
    "att_c8_math",
]
ENROLL_COLUMNS = ["enroll_c6", "enroll_c7", "enroll_c8"]


def _norm(value: str | None, default: str = ALL) -> str:
    if value is None or str(value).strip() == "":
        return default
    return str(value)


def subjects_in_filter(subject: str) -> int:
    return 1 if subject in SUBJECTS else 2


def row_sums(row: Any, grade: str, subject: str) -> tuple[int, int]:
    """Return enrollment and attendance for one school under the grade/subject filter."""
    if grade == ALL and subject == ALL:
        enrollment = int(row.enroll_c6 + row.enroll_c7 + row.enroll_c8)
        attendance = int(sum(getattr(row, col) for col in ATT_COLUMNS))
        return enrollment, attendance

    grades = declared_grades(row.classes)
    subjects = declared_subjects(row.subjects)
    selected_grades = [g for g in GRADES if (grade == ALL or g == grade) and g in grades]
    selected_subjects = [s for s in SUBJECTS if (subject == ALL or s == subject) and s in subjects]
    enrollment = 0
    attendance = 0
    for selected_grade in selected_grades:
        enrollment += int(getattr(row, f"enroll_c{selected_grade}"))
        for selected_subject in selected_subjects:
            suffix = "math" if selected_subject == "Math" else "sci"
            attendance += int(getattr(row, f"att_c{selected_grade}_{suffix}"))
    return enrollment, attendance


def aggregate_rows(frame: pd.DataFrame, grade: str = ALL, subject: str = ALL) -> dict[str, int]:
    total = 0
    participating = 0
    evidence = 0
    enrollment = 0
    attendance = 0
    for row in frame.itertuples(index=False):
        if grade != ALL or subject != ALL:
            if not school_in_grade_subject_filter(row.classes, row.subjects, row.pbl_conducted, grade, subject):
                continue
        total += 1
        if row.pbl_conducted == "Yes":
            participating += 1
        if row.evidence_submitted == "Yes":
            evidence += 1
        row_enrollment, row_attendance = row_sums(row, grade, subject)
        enrollment += row_enrollment
        attendance += row_attendance
    return {
        "total_schools": total,
        "participating_schools": participating,
        "evidence_schools": evidence,
        "enrollment": enrollment,
        "attendance": attendance,
    }


def rates_from_totals(totals: dict[str, int], subject: str = ALL) -> dict[str, float | None]:
    total = totals["total_schools"]
    enrollment = totals["enrollment"]
    attendance = totals["attendance"]
    denom = enrollment * subjects_in_filter(subject)
    return {
        "participation_pct": (100.0 * totals["participating_schools"] / total) if total else None,
        "evidence_pct": (100.0 * totals["evidence_schools"] / total) if total else None,
        "attendance_pct": (100.0 * attendance / denom) if denom else None,
    }


def _schools_df() -> pd.DataFrame:
    conn = connect()
    try:
        return pd.read_sql_query("SELECT * FROM school_response", conn)
    finally:
        conn.close()


def _apply_geo_filters(frame: pd.DataFrame, month: str | None, district: str, block: str) -> pd.DataFrame:
    sliced = frame
    if month:
        sliced = sliced[sliced["month"] == month]
    if district != ALL:
        sliced = sliced[sliced["district"] == district]
    if block != ALL:
        sliced = sliced[sliced["block"] == block]
    return sliced


def _delta(current: float | None, previous: float | None) -> dict[str, Any]:
    if current is None or previous is None:
        return {"value": None, "direction": "n/a"}
    change = current - previous
    if abs(change) < 1e-9:
        direction = "flat"
    elif change > 0:
        direction = "up"
    else:
        direction = "down"
    return {"value": round(change, 2), "direction": direction}


def _indicator_payload(name: str, pct: float | None) -> dict[str, Any]:
    if pct is None:
        return {"name": name, "pct": None, "label": None, "reason": "No schools in the current filter."}
    classified = classify_indicator(name, pct)
    return classified


def dashboard_metrics(
    month: str,
    district: str | None = None,
    block: str | None = None,
    grade: str | None = None,
    subject: str | None = None,
) -> dict[str, Any]:
    district = _norm(district)
    block = _norm(block)
    grade = _norm(grade)
    subject = _norm(subject)
    schools = _schools_df()
    current = _apply_geo_filters(schools, month, district, block)
    totals = aggregate_rows(current, grade, subject)
    rates = rates_from_totals(totals, subject)

    previous_month = PREV_MONTH.get(month)
    previous_rates = None
    if previous_month:
        previous = _apply_geo_filters(schools, previous_month, district, block)
        previous_rates = rates_from_totals(aggregate_rows(previous, grade, subject), subject)

    trend = []
    for trend_month in MONTHS:
        month_totals = aggregate_rows(_apply_geo_filters(schools, trend_month, district, block), grade, subject)
        month_rates = rates_from_totals(month_totals, subject)
        trend.append(
            {
                "month": trend_month,
                "participation_pct": None if month_rates["participation_pct"] is None else round(month_rates["participation_pct"], 2),
                "evidence_pct": None if month_rates["evidence_pct"] is None else round(month_rates["evidence_pct"], 2),
                "attendance_pct": None if month_rates["attendance_pct"] is None else round(month_rates["attendance_pct"], 2),
            }
        )

    indicators = {
        "participation": _indicator_payload("participation", rates["participation_pct"]),
        "evidence": _indicator_payload("evidence", rates["evidence_pct"]),
        "attendance": _indicator_payload("attendance", rates["attendance_pct"]),
    }
    overall = None
    if all(rates[key] is not None for key in ("participation_pct", "evidence_pct", "attendance_pct")):
        overall = classify_overall(
            rates["participation_pct"],
            rates["attendance_pct"],
            rates["evidence_pct"],
        )

    mom = {
        "participation_pct": {"value": None, "direction": "n/a"}
        if previous_rates is None
        else _delta(rates["participation_pct"], previous_rates["participation_pct"]),
        "evidence_pct": {"value": None, "direction": "n/a"}
        if previous_rates is None
        else _delta(rates["evidence_pct"], previous_rates["evidence_pct"]),
        "attendance_pct": {"value": None, "direction": "n/a"}
        if previous_rates is None
        else _delta(rates["attendance_pct"], previous_rates["attendance_pct"]),
    }

    return {
        "filters": {
            "month": month,
            "district": district,
            "block": block,
            "grade": grade,
            "subject": subject,
        },
        "kpis": {
            "total_schools": totals["total_schools"],
            "participating_schools": totals["participating_schools"],
            "participation_pct": None if rates["participation_pct"] is None else round(rates["participation_pct"], 2),
            "evidence_pct": None if rates["evidence_pct"] is None else round(rates["evidence_pct"], 2),
            "enrollment": totals["enrollment"],
            "attendance": totals["attendance"],
            "attendance_pct": None if rates["attendance_pct"] is None else round(rates["attendance_pct"], 2),
        },
        "month_over_month": mom,
        "trend": trend,
        "indicators": indicators,
        "overall": overall,
        "thresholds_version": load_thresholds()["version"],
        "empty": totals["total_schools"] == 0,
    }


def filter_options(district: str | None = None) -> dict[str, Any]:
    schools = _schools_df()
    districts = sorted(schools["district"].unique().tolist())
    district = _norm(district)
    if district != ALL:
        blocks = sorted(schools.loc[schools["district"] == district, "block"].unique().tolist())
    else:
        blocks = []
    return {
        "months": MONTHS,
        "districts": districts,
        "blocks": blocks,
        "grades": [ALL, *GRADES],
        "subjects": [ALL, *SUBJECTS],
    }


def _rollup_rows(month: str, district: str, block: str, grade: str, subject: str) -> pd.DataFrame:
    conn = connect()
    try:
        return pd.read_sql_query(
            """
            SELECT * FROM geo_rollup
            WHERE month = ? AND district = ? AND block = ? AND grade = ? AND subject = ?
            """,
            conn,
            params=(month, district, block, grade, subject),
        )
    finally:
        conn.close()


def _geo_payload(row: pd.Series, subject: str, level: str) -> dict[str, Any]:
    totals = {
        "total_schools": int(row["total_schools"]),
        "participating_schools": int(row["participating_schools"]),
        "evidence_schools": int(row["evidence_schools"]),
        "enrollment": int(row["enrollment"]),
        "attendance": int(row["attendance"]),
    }
    rates = rates_from_totals(totals, subject)
    overall = None
    indicators = {}
    if all(rates[key] is not None for key in ("participation_pct", "evidence_pct", "attendance_pct")):
        overall = classify_overall(rates["participation_pct"], rates["attendance_pct"], rates["evidence_pct"])
        indicators = {
            "participation": classify_indicator("participation", rates["participation_pct"]),
            "evidence": classify_indicator("evidence", rates["evidence_pct"]),
            "attendance": classify_indicator("attendance", rates["attendance_pct"]),
        }
    name = row["district"] if level == "district" else row["block"]
    return {
        "level": level,
        "name": name,
        "district": row["district"],
        "block": row["block"],
        "total_schools": totals["total_schools"],
        "participating_schools": totals["participating_schools"],
        "participation_pct": None if rates["participation_pct"] is None else round(rates["participation_pct"], 2),
        "evidence_pct": None if rates["evidence_pct"] is None else round(rates["evidence_pct"], 2),
        "attendance_pct": None if rates["attendance_pct"] is None else round(rates["attendance_pct"], 2),
        "enrollment": totals["enrollment"],
        "attendance": totals["attendance"],
        "overall": overall,
        "indicators": indicators,
    }


def geography_rows(
    month: str,
    district: str | None = None,
    grade: str | None = None,
    subject: str | None = None,
) -> dict[str, Any]:
    district = _norm(district)
    grade = _norm(grade)
    subject = _norm(subject)
    conn = connect()
    try:
        districts = pd.read_sql_query(
            """
            SELECT * FROM geo_rollup
            WHERE month = ? AND block = 'All' AND district != 'All' AND grade = ? AND subject = ?
            """,
            conn,
            params=(month, grade, subject),
        )
        if district == ALL:
            blocks = pd.read_sql_query(
                """
                SELECT * FROM geo_rollup
                WHERE month = ? AND block != 'All' AND grade = ? AND subject = ?
                """,
                conn,
                params=(month, grade, subject),
            )
        else:
            blocks = pd.read_sql_query(
                """
                SELECT * FROM geo_rollup
                WHERE month = ? AND district = ? AND block != 'All' AND grade = ? AND subject = ?
                """,
                conn,
                params=(month, district, grade, subject),
            )
    finally:
        conn.close()

    district_rows = [_geo_payload(row, subject, "district") for _, row in districts.iterrows()]
    block_rows = [_geo_payload(row, subject, "block") for _, row in blocks.iterrows()]
    district_rows.sort(key=lambda item: (item["overall"]["score"] if item["overall"] else -1), reverse=True)
    block_rows.sort(key=lambda item: (item["overall"]["score"] if item["overall"] else -1), reverse=True)

    follow_up = [row for row in district_rows + block_rows if row["overall"] and row["overall"]["label"] in {"Critical", "At Risk"}]
    on_track_min = load_thresholds()["on_track_min"]
    follow_up.sort(
        key=lambda item: (
            0 if item["overall"]["label"] == "Critical" else 1,
            item["overall"]["score"] - on_track_min,
        )
    )
    return {
        "districts": district_rows,
        "blocks": block_rows,
        "top_districts": district_rows[:5],
        "bottom_districts": list(reversed(district_rows[-5:])) if district_rows else [],
        "follow_up": follow_up,
        "thresholds_version": load_thresholds()["version"],
    }
