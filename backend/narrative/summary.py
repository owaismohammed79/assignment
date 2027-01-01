from __future__ import annotations

import logging
from typing import Any

from backend.narrative.insights import build_insights, placeholder_values
from backend.narrative.llm import generate_with_fallback
from backend.narrative.placeholders import fill_placeholders
from backend.narrative.template import neutral_template

logger = logging.getLogger(__name__)
_CACHE: dict[tuple, dict[str, Any]] = {}


def clear_summary_cache() -> None:
    _CACHE.clear()


def _cache_base(
    month: str,
    district: str,
    block: str,
    grade: str,
    subject: str,
    ai_enabled: bool | None,
) -> tuple:
    return (month, district, block, grade, subject, ai_enabled)


def _lookup_cache(base: tuple, ai_requested: bool) -> dict[str, Any] | None:
    # Why: the cache key includes source so an AI draft and a template fallback stay distinct.
    if not ai_requested:
        return _CACHE.get(base + ("template",))
    for key, payload in _CACHE.items():
        if key[:-1] == base and str(payload.get("source", "")).startswith("ai:"):
            return payload
    # Why: a template fallback after an AI miss should not freeze later retries of the same filter.
    return None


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
    cache_base = _cache_base(
        filters["month"],
        filters["district"],
        filters["block"],
        filters["grade"],
        filters["subject"],
        ai_enabled,
    )
    ai_requested = ai_enabled is not False
    cached = _lookup_cache(cache_base, ai_requested)
    if cached:
        return cached

    source = "template"
    fallback_reason = None
    narrative = None
    if ai_requested:
        model_text, source, fallback_reason = generate_with_fallback(insights)
        if model_text:
            try:
                narrative = fill_placeholders(model_text, values)
            except KeyError as exc:
                narrative = None
                source = "template"
                fallback_reason = f"validation failure: missing placeholder value {exc}"
    else:
        fallback_reason = "AI narrative is off for this request"
    if narrative is None:
        narrative = neutral_template(values, insights)
        source = "template"
        if fallback_reason is None:
            fallback_reason = "template fallback"

    logger.info(
        "Monthly review source=%s fallback_reason=%s filters=%s",
        source,
        fallback_reason,
        filters,
    )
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
        "fallback_reason": fallback_reason,
        "thresholds_version": insights["metrics"]["thresholds_version"],
    }
    _CACHE[cache_base + (source,)] = payload
    return payload
