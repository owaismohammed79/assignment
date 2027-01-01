from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

from backend.config import load_config, package_root
from backend.db import connect
from backend.ingest.columns import ALL, GRADES, MONTH_FILES, SUBJECTS
from backend.ingest.declare import (
    declared_grades,
    declared_subjects,
    is_not_conducted,
    school_in_grade_subject_filter,
)
from backend.ingest.schema import (
    SchemaError,
    validate_evidence_csv,
    validate_finance_csv,
    validate_performance_csv,
    validate_school_csv,
)
from backend.metrics.compute import aggregate_rows


SCHOOL_TABLE_COLUMNS = [
    "month",
    "reporting_month",
    "timestamp",
    "school_name",
    "school_code",
    "district",
    "block",
    "pbl_conducted",
    "evidence_submitted",
    "classes",
    "subjects",
    "enroll_c6",
    "att_c6_sci",
    "att_c6_math",
    "enroll_c7",
    "att_c7_sci",
    "att_c7_math",
    "enroll_c8",
    "att_c8_sci",
    "att_c8_math",
    "derived_enrollment",
    "derived_attendance",
    "derived_attendance_rate",
    "derived_risk_status",
]


def _school_dir() -> Path:
    cfg = load_config()
    return package_root() / cfg["data"]["school_csv_dir"]


def _grant_dir() -> Path:
    cfg = load_config()
    return package_root() / cfg["data"]["grant_csv_dir"]


def load_school_frames() -> pd.DataFrame:
    frames = []
    for month, filename in MONTH_FILES.items():
        path = _school_dir() / filename
        frame = validate_school_csv(path)
        months = set(frame["reporting_month"].astype(str).unique())
        if months != {month}:
            raise SchemaError(
                f"{filename}: expected reporting_month {month}, found {sorted(months)}."
            )
        frame = frame.copy()
        frame["month"] = month
        frames.append(frame)
    merged = pd.concat(frames, ignore_index=True)
    return merged[SCHOOL_TABLE_COLUMNS]


def _create_tables(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        DROP TABLE IF EXISTS school_response;
        DROP TABLE IF EXISTS grant_finance;
        DROP TABLE IF EXISTS grant_performance;
        DROP TABLE IF EXISTS grant_district;
        DROP TABLE IF EXISTS evidence_media;
        DROP TABLE IF EXISTS geo_rollup;

        CREATE TABLE school_response (
            month TEXT NOT NULL,
            reporting_month TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            school_name TEXT NOT NULL,
            school_code TEXT NOT NULL,
            district TEXT NOT NULL,
            block TEXT NOT NULL,
            pbl_conducted TEXT NOT NULL,
            evidence_submitted TEXT NOT NULL,
            classes TEXT NOT NULL,
            subjects TEXT NOT NULL,
            enroll_c6 INTEGER NOT NULL,
            att_c6_sci INTEGER NOT NULL,
            att_c6_math INTEGER NOT NULL,
            enroll_c7 INTEGER NOT NULL,
            att_c7_sci INTEGER NOT NULL,
            att_c7_math INTEGER NOT NULL,
            enroll_c8 INTEGER NOT NULL,
            att_c8_sci INTEGER NOT NULL,
            att_c8_math INTEGER NOT NULL,
            derived_enrollment INTEGER NOT NULL,
            derived_attendance INTEGER NOT NULL,
            derived_attendance_rate REAL NOT NULL,
            derived_risk_status TEXT NOT NULL,
            PRIMARY KEY (month, school_code)
        );

        CREATE TABLE grant_finance (
            grant_id TEXT NOT NULL,
            donor TEXT NOT NULL,
            grant_name TEXT NOT NULL,
            period_start TEXT NOT NULL,
            period_end TEXT NOT NULL,
            covered_districts TEXT NOT NULL,
            reporting_month TEXT NOT NULL,
            budget_line TEXT NOT NULL,
            approved_budget_units INTEGER NOT NULL,
            monthly_utilized_units INTEGER NOT NULL,
            cumulative_utilized_units INTEGER NOT NULL,
            cumulative_utilization_rate REAL NOT NULL,
            finance_note TEXT NOT NULL,
            PRIMARY KEY (grant_id, reporting_month, budget_line)
        );

        CREATE TABLE grant_performance (
            grant_id TEXT NOT NULL,
            donor TEXT NOT NULL,
            grant_name TEXT NOT NULL,
            reporting_month TEXT NOT NULL,
            period_end_date TEXT NOT NULL,
            report_due_date TEXT NOT NULL,
            report_status TEXT NOT NULL,
            covered_districts TEXT NOT NULL,
            sampled_school_records INTEGER NOT NULL,
            schools_completed_pbl INTEGER NOT NULL,
            pbl_completion_rate REAL NOT NULL,
            schools_with_evidence INTEGER NOT NULL,
            evidence_submission_rate REAL NOT NULL,
            total_enrollment INTEGER NOT NULL,
            total_attendance INTEGER NOT NULL,
            attendance_rate REAL NOT NULL,
            risk_status TEXT NOT NULL,
            milestone_summary TEXT NOT NULL,
            draft_report_text TEXT NOT NULL,
            PRIMARY KEY (grant_id, reporting_month)
        );

        CREATE TABLE grant_district (
            grant_id TEXT NOT NULL,
            district TEXT NOT NULL,
            PRIMARY KEY (grant_id, district)
        );

        CREATE TABLE evidence_media (
            record_id TEXT PRIMARY KEY,
            record_type TEXT NOT NULL,
            grant_id TEXT NOT NULL,
            donor TEXT NOT NULL,
            reporting_month TEXT NOT NULL,
            district TEXT NOT NULL,
            title TEXT NOT NULL,
            summary_or_caption TEXT NOT NULL,
            file_name TEXT NOT NULL,
            relative_path TEXT NOT NULL,
            usage_note TEXT NOT NULL
        );

        CREATE TABLE geo_rollup (
            month TEXT NOT NULL,
            district TEXT NOT NULL,
            block TEXT NOT NULL,
            grade TEXT NOT NULL,
            subject TEXT NOT NULL,
            total_schools INTEGER NOT NULL,
            participating_schools INTEGER NOT NULL,
            evidence_schools INTEGER NOT NULL,
            enrollment INTEGER NOT NULL,
            attendance INTEGER NOT NULL,
            PRIMARY KEY (month, district, block, grade, subject)
        );
        """
    )


def _insert_df(conn: sqlite3.Connection, table: str, frame: pd.DataFrame) -> None:
    frame.to_sql(table, conn, if_exists="append", index=False)


def _grant_district_rows(finance: pd.DataFrame) -> pd.DataFrame:
    rows = []
    seen = set()
    for _, row in finance.iterrows():
        grant_id = row["grant_id"]
        for district in str(row["covered_districts"]).split(";"):
            name = district.strip()
            key = (grant_id, name)
            if name and key not in seen:
                seen.add(key)
                rows.append({"grant_id": grant_id, "district": name})
    return pd.DataFrame(rows)


def _filter_slice(frame: pd.DataFrame, district: str, block: str, grade: str, subject: str) -> pd.DataFrame:
    sliced = frame
    if district != ALL:
        sliced = sliced[sliced["district"] == district]
    if block != ALL:
        sliced = sliced[sliced["block"] == block]
    if grade == ALL and subject == ALL:
        return sliced
    mask = [
        school_in_grade_subject_filter(row.classes, row.subjects, row.pbl_conducted, grade, subject)
        for row in sliced.itertuples(index=False)
    ]
    return sliced.loc[mask]


def build_rollups(schools: pd.DataFrame) -> pd.DataFrame:
    rows = []
    months = sorted(schools["month"].unique())
    grades = [ALL, *GRADES]
    subjects = [ALL, *SUBJECTS]
    for month in months:
        month_df = schools[schools["month"] == month]
        districts = [ALL, *sorted(month_df["district"].unique())]
        for grade in grades:
            for subject in subjects:
                for district in districts:
                    district_df = month_df if district == ALL else month_df[month_df["district"] == district]
                    blocks = [ALL]
                    if district != ALL:
                        blocks.extend(sorted(district_df["block"].unique()))
                    elif district == ALL:
                        blocks = [ALL]
                    for block in blocks:
                        sliced = _filter_slice(district_df, ALL if district == ALL else district, block, grade, subject)
                        totals = aggregate_rows(sliced, grade, subject)
                        rows.append(
                            {
                                "month": month,
                                "district": district,
                                "block": block,
                                "grade": grade,
                                "subject": subject,
                                "total_schools": totals["total_schools"],
                                "participating_schools": totals["participating_schools"],
                                "evidence_schools": totals["evidence_schools"],
                                "enrollment": totals["enrollment"],
                                "attendance": totals["attendance"],
                            }
                        )
    return pd.DataFrame(rows)


def _validation_log(schools: pd.DataFrame) -> list[str]:
    notes = []
    enroll_sum = schools[["enroll_c6", "enroll_c7", "enroll_c8"]].sum(axis=1)
    att_sum = schools[
        ["att_c6_sci", "att_c6_math", "att_c7_sci", "att_c7_math", "att_c8_sci", "att_c8_math"]
    ].sum(axis=1)
    enroll_mismatch = int((enroll_sum != schools["derived_enrollment"]).sum())
    att_mismatch = int((att_sum != schools["derived_attendance"]).sum())
    notes.append(f"Derived enrollment mismatches: {enroll_mismatch}")
    notes.append(f"Derived attendance mismatches: {att_mismatch}")
    undeclared = 0
    for row in schools.itertuples(index=False):
        grades = declared_grades(row.classes)
        subjects = declared_subjects(row.subjects)
        recorded = 0
        declared = 0
        for grade, enroll_col in (("6", "enroll_c6"), ("7", "enroll_c7"), ("8", "enroll_c8")):
            for subject, suffix in (("Science", "sci"), ("Math", "math")):
                value = getattr(row, f"att_c{grade}_{suffix}")
                recorded += value
                if grade in grades and subject in subjects:
                    declared += value
        if recorded != declared:
            undeclared += 1
    notes.append(f"Rows with attendance outside declared classes/subjects: {undeclared}")
    not_conducted = int((schools["pbl_conducted"] == "No").sum())
    notes.append(f"PBL not conducted rows: {not_conducted}")
    return notes


def import_all(db_file: Path | None = None) -> dict:
    schools = load_school_frames()
    finance = validate_finance_csv(_grant_dir() / "01_Grant_Profile_and_Finance.csv")
    performance = validate_performance_csv(_grant_dir() / "02_Grant_Performance_and_Report_Material.csv")
    evidence = validate_evidence_csv(_grant_dir() / "03_Evidence_and_Media_Index.csv")
    grant_district = _grant_district_rows(finance)
    rollups = build_rollups(schools)

    conn = connect(db_file)
    try:
        _create_tables(conn)
        _insert_df(conn, "school_response", schools)
        _insert_df(conn, "grant_finance", finance)
        _insert_df(conn, "grant_performance", performance)
        _insert_df(conn, "grant_district", grant_district)
        _insert_df(conn, "evidence_media", evidence)
        _insert_df(conn, "geo_rollup", rollups)
        conn.commit()
    finally:
        conn.close()

    summary = {
        "school_rows": int(len(schools)),
        "months": sorted(schools["month"].unique().tolist()),
        "districts": int(schools["district"].nunique()),
        "blocks": int(schools["block"].nunique()),
        "finance_rows": int(len(finance)),
        "performance_rows": int(len(performance)),
        "evidence_rows": int(len(evidence)),
        "evidence_images": int((evidence["record_type"] == "image").sum()),
        "evidence_news": int((evidence["record_type"] == "news_clipping").sum()),
        "grant_district_rows": int(len(grant_district)),
        "rollup_rows": int(len(rollups)),
        "validation": _validation_log(schools),
    }
    return summary
