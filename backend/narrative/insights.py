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
    }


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
