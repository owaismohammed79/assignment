import pandas as pd

from backend.db import connect
from backend.metrics.compute import aggregate_rows, dashboard_metrics, rates_from_totals


def test_unfiltered_rates_match_derived_columns():
    conn = connect()
    schools = pd.read_sql_query("SELECT * FROM school_response", conn)
    conn.close()
    for month, group in schools.groupby("month"):
        totals = aggregate_rows(group, "All", "All")
        rates = rates_from_totals(totals, "All")
        derived_enrollment = int(group["derived_enrollment"].sum())
        derived_attendance = int(group["derived_attendance"].sum())
        assert totals["enrollment"] == derived_enrollment
        assert totals["attendance"] == derived_attendance
        expected_attendance_pct = 100.0 * derived_attendance / (derived_enrollment * 2)
        assert abs(rates["attendance_pct"] - expected_attendance_pct) < 1e-9
        dashboard = dashboard_metrics(month)
        assert dashboard["kpis"]["enrollment"] == derived_enrollment
        assert dashboard["kpis"]["attendance"] == derived_attendance
        assert abs(dashboard["kpis"]["attendance_pct"] - round(expected_attendance_pct, 2)) < 0.011


def test_attendance_denominator_keeps_not_conducted_schools():
    conn = connect()
    schools = pd.read_sql_query("SELECT * FROM school_response WHERE month = '2025-07'", conn)
    conn.close()
    totals = aggregate_rows(schools, "All", "All")
    conducted = schools[schools["pbl_conducted"] == "Yes"]
    conducted_enrollment = int(conducted[["enroll_c6", "enroll_c7", "enroll_c8"]].sum().sum())
    assert totals["enrollment"] > conducted_enrollment
    rates = rates_from_totals(totals, "All")
    participating_only = 100.0 * totals["attendance"] / (conducted_enrollment * 2)
    assert rates["attendance_pct"] < participating_only


def test_evidence_percent_uses_total_schools():
    dashboard = dashboard_metrics("2025-07")
    expected = 100.0 * dashboard["kpis"]["evidence_pct"]
    # evidence % is Yes / total schools, not Yes / participating
    conn = connect()
    schools = pd.read_sql_query("SELECT * FROM school_response WHERE month = '2025-07'", conn)
    conn.close()
    evidence_yes = int((schools["evidence_submitted"] == "Yes").sum())
    total = len(schools)
    participating = int((schools["pbl_conducted"] == "Yes").sum())
    assert abs(dashboard["kpis"]["evidence_pct"] - round(100.0 * evidence_yes / total, 2)) < 0.011
    assert abs(dashboard["kpis"]["evidence_pct"] - round(100.0 * evidence_yes / participating, 2)) > 1


def test_july_month_over_month_is_na():
    dashboard = dashboard_metrics("2025-07")
    for key in ("participation_pct", "evidence_pct", "attendance_pct"):
        assert dashboard["month_over_month"][key]["direction"] == "n/a"
        assert dashboard["month_over_month"][key]["value"] is None
