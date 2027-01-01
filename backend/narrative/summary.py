from __future__ import annotations

import logging
from typing import Any

from backend.narrative.insights import build_insights, placeholder_values
from backend.narrative.llm import generate_with_fallback
from backend.narrative.placeholders import fill_placeholders
from backend.narrative.template import neutral_template

logger = logging.getLogger(__name__)
_CACHE: dict[tuple, dict[str, Any]] = {}


def monthly_review_summary(
    month: str,
    district: str | None = None,
    block: str | None = None,
    grade: str | None = None,
    subject: str | None = None,
    ai_enabled: bool | None = None,
) -> dict[str, Any]:
    insights = build_insights(month, district, block, grade, subject)
    values = placeholder_values(insights)
    filters = insights["metrics"]["filters"]
    cache_key = (
        filters["month"],
        filters["district"],
        filters["block"],
        filters["grade"],
        filters["subject"],
        ai_enabled,
    )
    if cache_key in _CACHE:
        return _CACHE[cache_key]

    source = "template"
    narrative = None
    if ai_enabled is not False:
        model_text, source = generate_with_fallback(insights)
        if model_text:
            try:
                narrative = fill_placeholders(model_text, values)
            except KeyError:
                narrative = None
                source = "template"
    if narrative is None:
        narrative = neutral_template(values, insights)
        source = "template"

    logger.info("Monthly review source=%s filters=%s", source, filters)
    payload = {
        "filters": filters,
        "insights": {
            "kpis": insights["metrics"]["kpis"],
            "month_over_month": insights["metrics"]["month_over_month"],
            "tones": insights["tones"],
            "indicators": insights["metrics"]["indicators"],
            "overall": insights["metrics"]["overall"],
            "priority_districts": insights["priority_districts"],
            "priority_blocks": insights["priority_blocks"],
        },
        "narrative": narrative,
        "source": source,
        "thresholds_version": insights["metrics"]["thresholds_version"],
    }
    _CACHE[cache_key] = payload
    return payload
