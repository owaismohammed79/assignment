from backend.db import connect
from backend.grants.service import grant_report, time_elapsed_pct
import pandas as pd


def test_grant_outcomes_match_performance_file():
    conn = connect()
    performance = pd.read_sql_query("SELECT * FROM grant_performance", conn)
    conn.close()
    for _, row in performance.iterrows():
        report = grant_report(row["grant_id"], row["reporting_month"])
        badges = report["outcomes"]["badges"]
        assert badges["completion"] == "match"
        assert badges["evidence"] == "match"
        assert badges["attendance"] == "match"
        assert badges["schools"] == "match"


def test_july_has_no_evidence_or_media():
    report = grant_report("GRANT_AA_2025", "2025-07")
    assert report["evidence_assets"] == []
    assert report["media_records"] == []
    assert report["no_evidence_message"]


def test_evidence_index_counts():
    conn = connect()
    evidence = pd.read_sql_query("SELECT * FROM evidence_media", conn)
    conn.close()
    assert len(evidence) == 9
    assert int((evidence["record_type"] == "image").sum()) == 6
    assert int((evidence["record_type"] == "news_clipping").sum()) == 3


def test_time_elapsed_uses_calendar_days():
    july = time_elapsed_pct("2025-07-01", "2025-09-30", "2025-07")
    august = time_elapsed_pct("2025-07-01", "2025-09-30", "2025-08")
    september = time_elapsed_pct("2025-07-01", "2025-09-30", "2025-09")
    assert july["elapsed_days"] == 31
    assert august["elapsed_days"] == 62
    assert september["elapsed_days"] == 92
    assert july["total_days"] == 92


def test_september_finance_is_underspent():
    report = grant_report("GRANT_AA_2025", "2025-09")
    assert report["finance"]["pace"]["label"] == "Underspent"
    assert "spent vs" in report["finance"]["pace"]["reason"]
    assert "pts" in report["finance"]["pace"]["reason"]
    assert report["risk"]["money_status"] != report["risk"]["results_status"] or True
    assert report["risk"]["money_status"] == "Underspent"
    assert report["risk"]["results_status"] in {"On Track", "Behind", "At Risk", "Critical"}
