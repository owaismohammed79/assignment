from __future__ import annotations

from typing import Any

from backend.metrics.compute import dashboard_metrics, geography_rows


def _tone(direction: str) -> str:
    if direction == "up":
        return "positive"
    if direction == "down":
        return "concerned"
    if direction == "flat":
        return "neutral"
    return "n/a"


def build_insights(
    month: str,
    district: str | None = None,
    block: str | None = None,
    grade: str | None = None,
    subject: str | None = None,
) -> dict[str, Any]:
    metrics = dashboard_metrics(month, district, block, grade, subject)
    geo = geography_rows(month, district, grade, subject)
    mom = metrics["month_over_month"]
    tones = {}
    for key in ("participation_pct", "evidence_pct", "attendance_pct"):
        direction = mom[key]["direction"]
        tones[key] = {"direction": direction, "tone": _tone(direction)}

    priority_districts = [row["name"] for row in geo["follow_up"] if row["level"] == "district"][:5]
    priority_blocks = [row["name"] for row in geo["follow_up"] if row["level"] == "block"][:5]
    if not priority_districts:
        priority_districts = [row["name"] for row in geo["bottom_districts"][:3]]
    if not priority_blocks:
        priority_blocks = [row["name"] for row in geo["blocks"][-3:]]

    return {
        "metrics": metrics,
        "geography": geo,
        "tones": tones,
        "priority_districts": priority_districts,
        "priority_blocks": priority_blocks,
        "known_names": _known_names(metrics, geo, priority_districts, priority_blocks),
    }


def _known_names(
    metrics: dict[str, Any],
    geo: dict[str, Any],
    priority_districts: list[str],
    priority_blocks: list[str],
) -> list[str]:
    names = {
        "2025-07",
        "2025-08",
        "2025-09",
        "All",
        metrics["thresholds_version"],
        *priority_districts,
        *priority_blocks,
    }
    # Why: grade values are bare digits (6/7/8). Stripping them would hide invented numbers.
    for key, value in metrics["filters"].items():
        if key != "grade" and value:
            names.add(value)
    for row in geo["districts"] + geo["blocks"] + geo["follow_up"]:
        names.add(row["name"])
        names.add(row["district"])
        names.add(row["block"])
    return sorted(name for name in names if name)


def placeholder_values(insights: dict[str, Any]) -> dict[str, str]:
    kpis = insights["metrics"]["kpis"]
    mom = insights["metrics"]["month_over_month"]
    overall = insights["metrics"]["overall"] or {}
    filters = insights["metrics"]["filters"]

    def pct(value: float | None) -> str:
        return "n/a" if value is None else f"{value:.1f}%"

    def delta(item: dict[str, Any]) -> str:
        if item["value"] is None:
            return "n/a"
        return f"{item['value']:+.1f} pts"

    previous = {"2025-08": "2025-07", "2025-09": "2025-08"}.get(filters["month"], "n/a")
    return {
        "month": filters["month"],
        "previous_month": previous,
        "district": "all districts" if filters["district"] == "All" else filters["district"],
        "block": "all blocks" if filters["block"] == "All" else filters["block"],
        "grade": "all grades" if filters["grade"] == "All" else filters["grade"],
        "subject": "all subjects" if filters["subject"] == "All" else filters["subject"],
        "participation_pct": pct(kpis["participation_pct"]),
        "evidence_pct": pct(kpis["evidence_pct"]),
        "attendance_pct": pct(kpis["attendance_pct"]),
        "participation_delta": delta(mom["participation_pct"]),
        "evidence_delta": delta(mom["evidence_pct"]),
        "attendance_delta": delta(mom["attendance_pct"]),
        "total_schools": str(kpis["total_schools"]),
        "participating_schools": str(kpis["participating_schools"]),
        "priority_districts": ", ".join(insights["priority_districts"]) or "none",
        "priority_blocks": ", ".join(insights["priority_blocks"]) or "none",
        "overall_label": overall.get("label", "n/a"),
        "overall_score": "n/a" if not overall else f"{overall['score']:.1f}%",
        "thresholds_version": insights["metrics"]["thresholds_version"],
    }
