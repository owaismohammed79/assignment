from __future__ import annotations

from typing import Any


def neutral_template(values: dict[str, str], insights: dict[str, Any]) -> str:
    indicators = insights["metrics"]["indicators"]
    lines = [
        "Achievements",
        (
            f"In {{month}}, {{participating_schools}} of {{total_schools}} schools conducted PBL. "
            f"Participation was {{participation_pct}}, evidence submission was {{evidence_pct}}, "
            f"and attendance was {{attendance_pct}}."
        ),
        "",
        "Month-over-month changes",
        (
            "Compared with {previous_month}, participation changed by {participation_delta}, "
            "evidence submission changed by {evidence_delta}, and attendance changed by {attendance_delta}."
        ),
        "",
        "Risks",
        (
            f"Overall status is {{overall_label}} with score {{overall_score}} "
            f"(thresholds {{thresholds_version}}). "
            f"Participation is {indicators['participation']['label']}, "
            f"evidence is {indicators['evidence']['label']}, "
            f"and attendance is {indicators['attendance']['label']}."
        ),
        "",
        "Priority districts and blocks",
        "Priority districts: {priority_districts}. Priority blocks: {priority_blocks}.",
        "",
        "Discussion points",
        "Review the priority districts and blocks listed above.",
        "Compare evidence submission with participation for the current filter.",
        "Check attendance against enrollment for the current filter.",
    ]
    text = "\n".join(lines)
    for key, value in values.items():
        text = text.replace("{" + key + "}", value)
    return text
