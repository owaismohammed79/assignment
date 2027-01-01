import pandas as pd

from backend.db import connect
from backend.metrics.compute import dashboard_metrics


def test_all_all_rollup_matches_unfiltered_dashboard():
    conn = connect()
    rollups = pd.read_sql_query(
        """
        SELECT * FROM geo_rollup
        WHERE district = 'All' AND block = 'All' AND grade = 'All' AND subject = 'All'
        """,
        conn,
    )
    conn.close()
    for _, row in rollups.iterrows():
        dashboard = dashboard_metrics(row["month"])
        assert int(row["total_schools"]) == dashboard["kpis"]["total_schools"]
        assert int(row["participating_schools"]) == dashboard["kpis"]["participating_schools"]
        assert int(row["enrollment"]) == dashboard["kpis"]["enrollment"]
        assert int(row["attendance"]) == dashboard["kpis"]["attendance"]
