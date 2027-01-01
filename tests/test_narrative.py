from backend.narrative.placeholders import validate_model_output
from backend.narrative.summary import clear_summary_cache, monthly_review_summary


VALID_SECTIONS = """
Achievements
Participation rose in {district} during {month}.
Month-over-month changes
Attendance moved with tone labels.
Risks
Evidence is behind.
Priority districts and blocks
{priority_districts} and {priority_blocks} need follow-up.
Discussion points
What support is needed?
"""


def test_placeholder_validator_rejects_invented_numbers():
    text = """
Achievements
Participation rose.
Month-over-month changes
Attendance improved by 4 points.
Risks
Evidence is behind.
Priority districts and blocks
District A needs follow-up.
Discussion points
What support is needed?
"""
    ok, reason = validate_model_output(text)
    assert ok is False
    assert "digit" in reason


def test_placeholder_validator_accepts_unicode_hyphen_heading():
    text = VALID_SECTIONS.replace("Month-over-month changes", "Month\u2011over\u2011month changes")
    ok, reason = validate_model_output(text)
    assert ok is True, reason


def test_placeholder_validator_allows_known_block_name_with_digits():
    text = VALID_SECTIONS.replace("{priority_blocks}", "District T - Block 001")
    ok, reason = validate_model_output(text, known_names=["District T - Block 001", "District T"])
    assert ok is True, reason


def test_placeholder_validator_still_rejects_invented_numbers_beside_known_block():
    text = VALID_SECTIONS.replace("{priority_blocks}", "District T - Block 001")
    text = text.replace("Attendance moved with tone labels.", "Attendance improved by 4 points.")
    ok, reason = validate_model_output(text, known_names=["District T - Block 001"])
    assert ok is False
    assert "digit" in reason


def test_placeholder_validator_rejects_unknown_placeholder():
    text = """
Achievements
Participation was {participation_pct} and {made_up_metric}.
Month-over-month changes
See deltas.
Risks
See labels.
Priority districts and blocks
See names.
Discussion points
Discuss.
"""
    ok, reason = validate_model_output(text)
    assert ok is False
    assert "invented" in reason


def test_template_fallback_when_ai_off():
    clear_summary_cache()
    payload = monthly_review_summary("2025-08", ai_enabled=False)
    assert payload["source"] == "template"
    assert payload["fallback_reason"]
    narrative = payload["narrative"].lower()
    for section in [
        "achievements",
        "month-over-month changes",
        "risks",
        "priority districts and blocks",
        "discussion points",
    ]:
        assert section in narrative
    assert "2025-08" in payload["narrative"]


def test_cache_key_includes_source(monkeypatch):
    clear_summary_cache()
    calls = {"n": 0}

    def fake_generate(insights):
        calls["n"] += 1
        text = VALID_SECTIONS
        return text, "ai:openai/gpt-oss-120b", None

    monkeypatch.setattr("backend.narrative.summary.generate_with_fallback", fake_generate)
    first = monthly_review_summary("2025-09", ai_enabled=True)
    second = monthly_review_summary("2025-09", ai_enabled=True)
    template = monthly_review_summary("2025-09", ai_enabled=False)
    assert first["source"] == "ai:openai/gpt-oss-120b"
    assert second["source"] == "ai:openai/gpt-oss-120b"
    assert template["source"] == "template"
    assert calls["n"] == 1
    assert "District" in first["narrative"] or "none" in first["narrative"].lower() or first["insights"]["priority_blocks"]
