from __future__ import annotations

import re

ALLOWED_PLACEHOLDERS = {
    "month",
    "previous_month",
    "district",
    "block",
    "grade",
    "subject",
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
DASH_RE = re.compile(r"[\u2010\u2011\u2012\u2013\u2014\u2212]")


def extract_placeholders(text: str) -> set[str]:
    return set(PLACEHOLDER_RE.findall(text))


def strip_known_names(text: str, known_names: list[str] | tuple[str, ...] | None) -> str:
    """Remove known geography and month labels so their digits are not treated as invented figures."""
    cleaned = PLACEHOLDER_RE.sub(" ", text)
    if not known_names:
        return cleaned
    # Longest first so "District T - Block 001" is removed before "District T".
    for name in sorted({item for item in known_names if item}, key=len, reverse=True):
        cleaned = cleaned.replace(name, " ")
    return cleaned


def validate_model_output(
    text: str,
    known_names: list[str] | tuple[str, ...] | None = None,
) -> tuple[bool, str]:
    # Why: block names such as "District T - Block 001" and months such as 2025-09 contain digits
    # that the model is allowed to repeat. Invented metrics still fail the digit check.
    checked = strip_known_names(text, known_names)
    if DIGIT_RE.search(checked):
        return False, "model output contains a digit"
    found = extract_placeholders(text)
    unknown = sorted(found - ALLOWED_PLACEHOLDERS)
    if unknown:
        return False, f"invented placeholders: {unknown}"
    # Why: models often write Month‑over‑month with a Unicode hyphen, which is the same heading.
    lowered = DASH_RE.sub("-", text).lower()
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
