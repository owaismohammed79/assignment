from __future__ import annotations

import re

ALLOWED_PLACEHOLDERS = {
    "month",
    "previous_month",
    "participation_pct",
    "evidence_pct",
    "attendance_pct",
    "participation_delta",
    "evidence_delta",
    "attendance_delta",
    "total_schools",
    "participating_schools",
    "priority_districts",
    "priority_blocks",
    "overall_label",
    "overall_score",
    "thresholds_version",
}

REQUIRED_SECTIONS = [
    "achievements",
    "month-over-month changes",
    "risks",
    "priority districts and blocks",
    "discussion points",
]

PLACEHOLDER_RE = re.compile(r"\{([a-z0-9_]+)\}")
DIGIT_RE = re.compile(r"\d")


def extract_placeholders(text: str) -> set[str]:
    return set(PLACEHOLDER_RE.findall(text))


def validate_model_output(text: str) -> tuple[bool, str]:
    if DIGIT_RE.search(text):
        return False, "model output contains a digit"
    found = extract_placeholders(text)
    unknown = sorted(found - ALLOWED_PLACEHOLDERS)
    if unknown:
        return False, f"invented placeholders: {unknown}"
    lowered = text.lower()
    missing = [section for section in REQUIRED_SECTIONS if section not in lowered]
    if missing:
        return False, f"missing sections: {missing}"
    return True, "ok"


def fill_placeholders(text: str, values: dict[str, str]) -> str:
    def replace(match: re.Match[str]) -> str:
        key = match.group(1)
        if key not in values:
            raise KeyError(key)
        return values[key]

    return PLACEHOLDER_RE.sub(replace, text)
