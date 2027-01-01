from backend.narrative.placeholders import validate_model_output
from backend.narrative.summary import monthly_review_summary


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
    payload = monthly_review_summary("2025-08", ai_enabled=False)
    assert payload["source"] == "template"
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
