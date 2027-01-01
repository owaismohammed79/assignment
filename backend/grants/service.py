from __future__ import annotations

import calendar
from datetime import date, datetime
from typing import Any

import pandas as pd

from backend.config import load_config, package_root
from backend.db import connect
from backend.metrics.compute import MONTHS, aggregate_rows, rates_from_totals
from backend.risk.engine import classify_overall, load_thresholds


def _parse_date(value: str) -> date:
    return datetime.strptime(value, "%Y-%m-%d").date()


def time_elapsed_pct(period_start: str, period_end: str, reporting_month: str) -> dict[str, Any]:
    start = _parse_date(period_start)
    end = _parse_date(period_end)
    year, month = [int(part) for part in reporting_month.split("-")]
    month_end = date(year, month, calendar.monthrange(year, month)[1])
    as_of = min(month_end, end)
    total_days = (end - start).days + 1
    elapsed_days = (as_of - start).days + 1
    pct = 100.0 * elapsed_days / total_days
    return {
        "elapsed_days": elapsed_days,
        "total_days": total_days,
        "time_elapsed_pct": pct,
        "as_of": as_of.isoformat(),
    }


def classify_pace(utilization_pct: float, time_elapsed_pct_value: float) -> dict[str, Any]:
    band = float(load_config()["finance"]["pace_band_pts"])
    gap = utilization_pct - time_elapsed_pct_value
    if gap > band:
        label = "Overspent"
    elif gap < -band:
        label = "Underspent"
    else:
        label = "On pace"
    reason = (
        f"{label}: {utilization_pct:.1f}% spent vs {time_elapsed_pct_value:.1f}% of period elapsed "
        f"({gap:+.1f} pts)."
    )
    return {
        "label": label,
        "gap_pts": round(gap, 2),
        "band_pts": band,
        "reason": reason,
    }


def parse_milestones(summary: str) -> list[dict[str, str]]:
    items = []
    for chunk in str(summary).split("|"):
        text = chunk.strip()
        if not text:
            continue
        if ":" not in text:
            items.append({"milestone": text, "status": "", "owner": ""})
            continue
        name, rest = text.split(":", 1)
        rest = rest.strip()
        owner = ""
        status = rest
        if rest.endswith(")") and "(" in rest:
            status, owner = rest.rsplit("(", 1)
            status = status.strip()
            owner = owner[:-1].strip()
        items.append({"milestone": name.strip(), "status": status, "owner": owner})
    return items


def list_grants() -> list[dict[str, Any]]:
    conn = connect()
    try:
        rows = pd.read_sql_query(
            """
            SELECT DISTINCT grant_id, donor, grant_name, period_start, period_end, covered_districts
            FROM grant_finance
            ORDER BY grant_id
            """,
            conn,
        )
    finally:
        conn.close()
    grants = []
    for _, row in rows.iterrows():
        grants.append(
            {
                "grant_id": row["grant_id"],
                "donor": row["donor"],
                "grant_name": row["grant_name"],
                "period_start": row["period_start"],
                "period_end": row["period_end"],
                "covered_districts": [part.strip() for part in str(row["covered_districts"]).split(";")],
                "short_label": row["grant_id"].replace("GRANT_", "").replace("_2025", ""),
            }
        )
    return grants


def _match_badge(computed: float, reported: float, tolerance: float = 0.00015) -> str:
    return "match" if abs(computed - reported) <= tolerance else "mismatch"


def grant_report(grant_id: str, month: str) -> dict[str, Any]:
    conn = connect()
    try:
        finance = pd.read_sql_query(
            "SELECT * FROM grant_finance WHERE grant_id = ? AND reporting_month = ?",
            conn,
            params=(grant_id, month),
        )
        performance = pd.read_sql_query(
            "SELECT * FROM grant_performance WHERE grant_id = ? AND reporting_month = ?",
            conn,
            params=(grant_id, month),
        )
        districts = pd.read_sql_query(
            "SELECT district FROM grant_district WHERE grant_id = ? ORDER BY district",
            conn,
            params=(grant_id,),
        )
        evidence = pd.read_sql_query(
            "SELECT * FROM evidence_media WHERE grant_id = ? AND reporting_month = ?",
            conn,
            params=(grant_id, month),
        )
        schools = pd.read_sql_query("SELECT * FROM school_response WHERE month = ?", conn, params=(month,))
    finally:
        conn.close()

    if finance.empty or performance.empty:
        raise KeyError(f"No grant rows for {grant_id} in {month}")

    district_names = districts["district"].tolist()
    scoped = schools[schools["district"].isin(district_names)]
    totals = aggregate_rows(scoped, "All", "All")
    rates = rates_from_totals(totals, "All")
    perf = performance.iloc[0]

    computed_completion = totals["participating_schools"] / totals["total_schools"] if totals["total_schools"] else 0
    computed_evidence = totals["evidence_schools"] / totals["total_schools"] if totals["total_schools"] else 0
    computed_attendance = (
        totals["attendance"] / (totals["enrollment"] * 2) if totals["enrollment"] else 0
    )

    outcomes = {
        "districts": district_names,
        "schools": totals["total_schools"],
        "completed": totals["participating_schools"],
        "evidence_schools": totals["evidence_schools"],
        "enrollment": totals["enrollment"],
        "attendance": totals["attendance"],
        "completion_pct": round(100 * computed_completion, 2),
        "evidence_pct": round(100 * computed_evidence, 2),
        "attendance_pct": round(100 * computed_attendance, 2),
        "badges": {
            "completion": _match_badge(computed_completion, float(perf["pbl_completion_rate"])),
            "evidence": _match_badge(computed_evidence, float(perf["evidence_submission_rate"])),
            "attendance": _match_badge(computed_attendance, float(perf["attendance_rate"])),
            "schools": "match" if totals["total_schools"] == int(perf["sampled_school_records"]) else "mismatch",
        },
        "file_rates": {
            "completion_pct": round(100 * float(perf["pbl_completion_rate"]), 2),
            "evidence_pct": round(100 * float(perf["evidence_submission_rate"]), 2),
            "attendance_pct": round(100 * float(perf["attendance_rate"]), 2),
        },
    }

    approved = int(finance["approved_budget_units"].sum())
    utilized = int(finance["cumulative_utilized_units"].sum())
    utilization_pct = 100.0 * utilized / approved if approved else 0.0
    elapsed = time_elapsed_pct(str(finance.iloc[0]["period_start"]), str(finance.iloc[0]["period_end"]), month)
    pace = classify_pace(utilization_pct, elapsed["time_elapsed_pct"])
    lines = []
    for _, row in finance.iterrows():
        line_util = 100.0 * int(row["cumulative_utilized_units"]) / int(row["approved_budget_units"])
        lines.append(
            {
                "budget_line": row["budget_line"],
                "approved_budget_units": int(row["approved_budget_units"]),
                "monthly_utilized_units": int(row["monthly_utilized_units"]),
                "cumulative_utilized_units": int(row["cumulative_utilized_units"]),
                "utilization_pct": round(line_util, 2),
            }
        )

    overall = classify_overall(rates["participation_pct"], rates["attendance_pct"], rates["evidence_pct"])
    milestones = parse_milestones(str(perf["milestone_summary"]))

    evidence_assets = []
    media_records = []
    evidence_root = package_root() / load_config()["data"]["evidence_root"]
    for _, row in evidence.iterrows():
        item = {
            "record_id": row["record_id"],
            "record_type": row["record_type"],
            "title": row["title"],
            "caption": row["summary_or_caption"],
            "file_name": row["file_name"],
            "relative_path": row["relative_path"],
            "usage_note": row["usage_note"],
            "district": row["district"],
            "image_url": f"/api/evidence/{row['record_id']}/image",
            "synthetic_tag": "Synthetic, not a real record",
            "file_exists": (evidence_root / row["relative_path"]).exists(),
        }
        if row["record_type"] == "image":
            evidence_assets.append(item)
        else:
            media_records.append(item)

    mismatches = [name for name, badge in outcomes["badges"].items() if badge == "mismatch"]
    facts_section = _fact_summary(
        grant_name=str(perf["grant_name"]),
        month=month,
        outcomes=outcomes,
        utilization_pct=utilization_pct,
        pace=pace,
        elapsed=elapsed,
        overall=overall,
        milestones=milestones,
        evidence_assets=evidence_assets,
        media_records=media_records,
        mismatches=mismatches,
        report_status=str(perf["report_status"]),
    )
    sources = _sources(
        grant_id=grant_id,
        month=month,
        outcomes=outcomes,
        utilization_pct=utilization_pct,
        approved=approved,
        utilized=utilized,
        milestones=milestones,
        evidence_assets=evidence_assets,
        media_records=media_records,
        elapsed=elapsed,
    )

    return {
        "grant_id": grant_id,
        "grant_name": perf["grant_name"],
        "donor": perf["donor"],
        "month": month,
        "report_status": perf["report_status"],
        "report_due_date": perf["report_due_date"],
        "finance": {
            "approved_budget_units": approved,
            "cumulative_utilized_units": utilized,
            "utilization_pct": round(utilization_pct, 2),
            "time_elapsed_pct": round(elapsed["time_elapsed_pct"], 2),
            "elapsed_days": elapsed["elapsed_days"],
            "total_days": elapsed["total_days"],
            "pace": pace,
            "lines": lines,
        },
        "outcomes": outcomes,
        "milestones": milestones,
        "risk": {
            "money_status": pace["label"],
            "money_reason": pace["reason"],
            "results_status": overall["label"],
            "results_reason": overall["reason"],
            "results_score": overall["score"],
            "indicators": overall["indicators"],
            "file_risk_status": perf["risk_status"],
        },
        "evidence_assets": evidence_assets,
        "media_records": media_records,
        "no_evidence_message": None
        if evidence_assets or media_records
        else f"No evidence assets or synthetic media records are indexed for {grant_id} in {month}.",
        "report": {
            "facts": facts_section,
            "sources": sources,
            "ai_used": False,
        },
        "thresholds_version": load_thresholds()["version"],
        "months": MONTHS,
    }


def _fact_summary(
    grant_name: str,
    month: str,
    outcomes: dict[str, Any],
    utilization_pct: float,
    pace: dict[str, Any],
    elapsed: dict[str, Any],
    overall: dict[str, Any],
    milestones: list[dict[str, str]],
    evidence_assets: list[dict[str, Any]],
    media_records: list[dict[str, Any]],
    mismatches: list[str],
    report_status: str,
) -> str:
    district_text = ", ".join(outcomes["districts"])
    lines = [
        f"{grant_name} — {month}",
        f"Covered districts: {district_text}.",
        (
            f"Computed outcomes from the school table: completion {outcomes['completion_pct']:.1f}%, "
            f"evidence {outcomes['evidence_pct']:.1f}%, attendance {outcomes['attendance_pct']:.1f}% "
            f"({outcomes['schools']} schools)."
        ),
        (
            f"Finance: {utilization_pct:.1f}% of approved units used "
            f"({elapsed['elapsed_days']}/{elapsed['total_days']} days elapsed). {pace['reason']}"
        ),
        f"Program-results risk: {overall['reason']}",
        f"Money status is reported separately from program-results risk. File report status: {report_status}.",
        "Milestones:",
    ]
    for item in milestones:
        owner = f", owner {item['owner']}" if item["owner"] else ""
        lines.append(f"- {item['milestone']}: {item['status']}{owner}")
    if mismatches:
        lines.append(
            "Mismatch against the performance file: " + ", ".join(mismatches) + ". Computed figures are used above."
        )
    else:
        lines.append("Computed completion, evidence, and attendance match the performance file.")
    if not evidence_assets and not media_records:
        lines.append("No evidence assets or synthetic media records are available for this grant and month.")
    else:
        if evidence_assets:
            lines.append("Evidence assets:")
            for item in evidence_assets:
                lines.append(f"- {item['record_id']} ({item['file_name']}): {item['caption']}")
        if media_records:
            lines.append("Synthetic media records:")
            for item in media_records:
                lines.append(f"- {item['record_id']} ({item['file_name']}): {item['caption']}")
    return "\n".join(lines)


def _sources(
    grant_id: str,
    month: str,
    outcomes: dict[str, Any],
    utilization_pct: float,
    approved: int,
    utilized: int,
    milestones: list[dict[str, str]],
    evidence_assets: list[dict[str, Any]],
    media_records: list[dict[str, Any]],
    elapsed: dict[str, Any],
) -> list[str]:
    sources = [
        (
            f"Completion rate {outcomes['completion_pct']:.1f}% computed from school_response "
            f"for {grant_id} districts in {month} ({outcomes['completed']}/{outcomes['schools']})."
        ),
        (
            f"Evidence rate {outcomes['evidence_pct']:.1f}% computed from school_response "
            f"({outcomes['evidence_schools']}/{outcomes['schools']})."
        ),
        (
            f"Attendance rate {outcomes['attendance_pct']:.1f}% computed as attendance "
            f"{outcomes['attendance']} / (enrollment {outcomes['enrollment']} × 2)."
        ),
        (
            f"Utilization {utilization_pct:.1f}% computed from grant_finance "
            f"({utilized}/{approved} cumulative units)."
        ),
        (
            f"Time elapsed {elapsed['elapsed_days']}/{elapsed['total_days']} calendar days "
            f"in the grant period."
        ),
    ]
    for item in milestones:
        sources.append(f"Milestone: {item['milestone']} — {item['status']} ({item['owner']}).")
    for item in evidence_assets + media_records:
        sources.append(f"Evidence/media {item['record_id']}: {item['file_name']} ({item['relative_path']}).")
    if not evidence_assets and not media_records:
        sources.append(f"No evidence or media records indexed for {grant_id} in {month}.")
    return sources
