from __future__ import annotations

from typing import Any

from backend.config import load_config

LABEL_RANK = {"On Track": 3, "Behind": 2, "At Risk": 1, "Critical": 0}


def load_thresholds() -> dict[str, Any]:
    thresholds = load_config()["thresholds"]
    weights = thresholds["weights"]
    return {
        "version": thresholds["version"],
        "on_track_min": float(thresholds["on_track_min"]),
        "behind_min": float(thresholds["behind_min"]),
        "at_risk_min": float(thresholds["at_risk_min"]),
        "weights": {
            "participation": float(weights["participation"]),
            "attendance": float(weights["attendance"]),
            "evidence": float(weights["evidence"]),
        },
    }


def classify_value(pct: float, thresholds: dict[str, Any] | None = None) -> str:
    cfg = thresholds or load_thresholds()
    if pct >= cfg["on_track_min"]:
        return "On Track"
    if pct >= cfg["behind_min"]:
        return "Behind"
    if pct >= cfg["at_risk_min"]:
        return "At Risk"
    return "Critical"


def _reason_for_label(name: str, pct: float, label: str, cfg: dict[str, Any]) -> str:
    version = cfg["version"]
    shown = f"{pct:.1f}%"
    if label == "On Track":
        return f"On Track: {name} {shown} is at least {cfg['on_track_min']:.0f}% (thresholds {version})"
    if label == "Behind":
        return (
            f"Behind: {name} {shown} is below {cfg['on_track_min']:.0f}% "
            f"and at least {cfg['behind_min']:.0f}% (thresholds {version})"
        )
    if label == "At Risk":
        return (
            f"At Risk: {name} {shown} is below {cfg['behind_min']:.0f}% "
            f"and at least {cfg['at_risk_min']:.0f}% (thresholds {version})"
        )
    return f"Critical: {name} {shown} is below {cfg['at_risk_min']:.0f}% (thresholds {version})"


def classify_indicator(name: str, pct: float, thresholds: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = thresholds or load_thresholds()
    label = classify_value(pct, cfg)
    return {
        "name": name,
        "pct": round(pct, 2),
        "label": label,
        "reason": _reason_for_label(name, pct, label, cfg),
    }


def classify_overall(
    participation_pct: float,
    attendance_pct: float,
    evidence_pct: float,
    thresholds: dict[str, Any] | None = None,
) -> dict[str, Any]:
    cfg = thresholds or load_thresholds()
    weights = cfg["weights"]
    score = (
        weights["participation"] * participation_pct
        + weights["attendance"] * attendance_pct
        + weights["evidence"] * evidence_pct
    )
    indicators = {
        "participation": classify_indicator("participation", participation_pct, cfg),
        "attendance": classify_indicator("attendance", attendance_pct, cfg),
        "evidence": classify_indicator("evidence", evidence_pct, cfg),
    }
    label = classify_value(score, cfg)
    capped = False
    if any(item["label"] == "Critical" for item in indicators.values()) and LABEL_RANK[label] > LABEL_RANK["At Risk"]:
        label = "At Risk"
        capped = True

    weakest_name = min(
        ("participation", "attendance", "evidence"),
        key=lambda name: {"participation": participation_pct, "attendance": attendance_pct, "evidence": evidence_pct}[name],
    )
    weakest = indicators[weakest_name]
    reason = f"{label} (score {score:.1f}%): {weakest_name} {weakest['pct']:.1f}% is {weakest['label']}."
    if capped:
        reason += " Overall label capped at At Risk because an indicator is Critical."
    reason += f" (thresholds {cfg['version']})"
    return {
        "score": round(score, 2),
        "label": label,
        "reason": reason,
        "capped": capped,
        "weakest": weakest_name,
        "indicators": indicators,
        "thresholds_version": cfg["version"],
    }
