from __future__ import annotations

import logging
from typing import Any

import httpx

from backend.config import load_config
from backend.narrative.placeholders import ALLOWED_PLACEHOLDERS, validate_model_output

logger = logging.getLogger(__name__)


def _prompt(insights: dict[str, Any]) -> str:
    tones = insights["tones"]
    placeholders = ", ".join("{" + name + "}" for name in sorted(ALLOWED_PLACEHOLDERS))
    indicators = insights["metrics"]["indicators"]
    # Why: geography and month labels stay in placeholders so the model is not handed digit-bearing names.
    return f"""
Write a monthly program review summary.
Use only these placeholders for any figures, months, and geography names: {placeholders}.
Use the exact names. Write {{attendance_pct}}, not {{attendance}}. Write {{evidence_pct}}, not {{evidence}}. Write {{participation_pct}}, not {{participation}}.
Do not write any digits or numbers of your own.
Do not invent placeholder names.
Include these five headings exactly: Achievements, Month-over-month changes, Risks, Priority districts and blocks, Discussion points.
Follow these tone labels and do not choose a different tone:
- participation: {tones['participation_pct']['direction']}, {tones['participation_pct']['tone']}
- evidence: {tones['evidence_pct']['direction']}, {tones['evidence_pct']['tone']}
- attendance: {tones['attendance_pct']['direction']}, {tones['attendance_pct']['tone']}
Indicator labels:
- participation: {indicators['participation']['label']}
- evidence: {indicators['evidence']['label']}
- attendance: {indicators['attendance']['label']}
Current filter placeholders: {{month}}, {{previous_month}}, {{district}}, {{block}}, {{grade}}, {{subject}}.
Priority geography placeholders: {{priority_districts}} and {{priority_blocks}}.
Do not invent schools, districts, achievements, or evidence.
""".strip()


def call_groq(model: str, prompt: str) -> str:
    cfg = load_config()["ai"]
    headers = {
        "Authorization": f"Bearer {cfg['api_key']}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "temperature": 0.2,
        # Why: gpt-oss spends completion tokens on reasoning first. A low cap can return empty content.
        "max_completion_tokens": int(cfg.get("max_completion_tokens", 2048)),
        "reasoning_effort": cfg.get("reasoning_effort", "low"),
        "include_reasoning": False,
        "messages": [
            {
                "role": "system",
                "content": "You write review summaries using placeholders only. Never emit digits.",
            },
            {"role": "user", "content": prompt},
        ],
    }
    with httpx.Client(timeout=float(cfg["timeout_seconds"])) as client:
        response = client.post(f"{cfg['base_url']}/chat/completions", headers=headers, json=payload)
        if response.status_code == 429:
            raise RuntimeError("rate_limited")
        response.raise_for_status()
        data = response.json()
        content = data["choices"][0]["message"].get("content") or ""
        if not str(content).strip():
            raise RuntimeError("empty model content")
        return content


def generate_with_fallback(insights: dict[str, Any]) -> tuple[str | None, str, str | None]:
    cfg = load_config()["ai"]
    if not cfg["enabled"] or not cfg.get("api_key"):
        return None, "template", "AI is off or GROQ_API_KEY is missing"
    prompt = _prompt(insights)
    known_names = insights.get("known_names") or []
    models = list(cfg["models"])
    last_reason = "no model produced a usable summary"
    for index, model in enumerate(models):
        try:
            text = call_groq(model, prompt)
            ok, reason = validate_model_output(text, known_names=known_names)
            if not ok:
                last_reason = f"validation failure: {reason}"
                logger.info("Rejected %s output: %s", model, reason)
                # Why: a rejected 120b draft should still give 20b one chance before the template.
                if index == len(models) - 1:
                    return None, "template", last_reason
                continue
            return text, f"ai:{model}", None
        except Exception as exc:
            last_reason = str(exc)
            logger.info("Model %s failed: %s", model, exc)
            if index == len(models) - 1:
                return None, "template", last_reason
            continue
    return None, "template", last_reason
