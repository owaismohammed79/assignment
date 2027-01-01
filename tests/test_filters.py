from backend.metrics.compute import dashboard_metrics, filter_options, geography_rows


def test_filters_change_dashboard_metrics():
    baseline = dashboard_metrics("2025-09")
    district = filter_options()["districts"][0]
    filtered = dashboard_metrics("2025-09", district=district)
    assert filtered["kpis"]["total_schools"] < baseline["kpis"]["total_schools"]

    grade = dashboard_metrics("2025-09", grade="6")
    assert grade["kpis"]["total_schools"] != baseline["kpis"]["total_schools"] or grade["kpis"]["enrollment"] != baseline["kpis"]["enrollment"]

    subject = dashboard_metrics("2025-09", subject="Math")
    assert subject["kpis"]["attendance"] != baseline["kpis"]["attendance"]


def test_block_options_depend_on_district():
    districts = filter_options()["districts"]
    first = filter_options(districts[0])
    second = filter_options(districts[1])
    assert first["blocks"]
    assert second["blocks"]
    assert set(first["blocks"]).isdisjoint(set(second["blocks"]))
    assert filter_options()["blocks"] == []


def test_grade_filter_recomputes_rankings():
    unfiltered = geography_rows("2025-09")
    grade = geography_rows("2025-09", grade="6")
    assert unfiltered["districts"]
    assert grade["districts"]
    assert unfiltered["districts"][0]["total_schools"] != grade["districts"][0]["total_schools"] or (
        unfiltered["districts"][0]["attendance"] != grade["districts"][0]["attendance"]
    )
