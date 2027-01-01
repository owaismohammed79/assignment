from backend.config import load_config
from backend.risk.engine import classify_indicator, classify_overall, load_thresholds


def test_weights_sum_to_one():
    weights = load_config()["thresholds"]["weights"]
    total = weights["participation"] + weights["attendance"] + weights["evidence"]
    assert abs(total - 1.0) < 1e-9


def test_risk_boundaries():
    cfg = load_thresholds()
    assert classify_indicator("attendance", 75, cfg)["label"] == "On Track"
    assert classify_indicator("attendance", 60, cfg)["label"] == "Behind"
    assert classify_indicator("attendance", 35, cfg)["label"] == "At Risk"
    assert classify_indicator("attendance", 34.999, cfg)["label"] == "Critical"
    assert "below 60%" in classify_indicator("attendance", 52.6, cfg)["reason"]
    assert "thresholds v1" in classify_indicator("attendance", 52.6, cfg)["reason"]


def test_overall_reason_names_score_and_weakest_indicator():
    result = classify_overall(80.0, 70.0, 41.0)
    assert result["weakest"] == "evidence"
    assert "score" in result["reason"]
    assert "evidence" in result["reason"]
    assert result["indicators"]["evidence"]["label"] == "At Risk"


def test_critical_indicator_caps_overall_label():
    result = classify_overall(100.0, 100.0, 34.0)
    assert result["indicators"]["evidence"]["label"] == "Critical"
    assert result["score"] >= 60
    assert result["label"] == "At Risk"
    assert result["capped"] is True
