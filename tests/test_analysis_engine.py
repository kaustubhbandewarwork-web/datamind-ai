"""Tests for the deterministic analysis engine."""
from __future__ import annotations

import pandas as pd
import pytest

from core import analysis_engine as ae
from core.data_processor import build_dataset, quality_report


@pytest.fixture()
def ds():
    frame = pd.DataFrame(
        {
            "region": ["North", "South", "North", "East", "South", "North"],
            "product": ["A", "B", "A", "C", "B", "C"],
            "sales": [100.0, 200.0, 150.0, 50.0, 300.0, 120.0],
            "units": [1, 2, 3, 1, 4, 2],
            "date": pd.to_datetime(
                ["2024-01-05", "2024-01-20", "2024-02-10", "2024-02-15", "2024-03-01", "2024-03-20"]
            ),
        }
    )
    return build_dataset(frame, "test", "test.csv")


def test_calculate_statistics(ds):
    result = ae.calculate_statistics(ds, "sales", "sum")
    assert result["value"] == 920.0
    assert result["count"] == 6
    assert "calculation" in result


def test_calculate_mean(ds):
    result = ae.calculate_statistics(ds, "sales", "mean")
    assert result["value"] == pytest.approx(920 / 6, rel=1e-6)


def test_group_and_aggregate(ds):
    result = ae.group_and_aggregate(ds, "region", "sales", "sum")
    totals = {row["region"]: row["sum"] for row in result["rows"]}
    assert totals["North"] == 370.0
    assert totals["South"] == 500.0
    assert totals["East"] == 50.0


def test_group_and_aggregate_top_n(ds):
    result = ae.group_and_aggregate(ds, "region", "sales", "sum", top_n=2)
    assert len(result["rows"]) == 2
    assert result["rows"][0]["region"] in {"South", "North"}


def test_group_by_counts(ds):
    result = ae.group_and_aggregate(ds, "region", None, "count")
    counts = {row["region"]: row["record_count"] for row in result["rows"]}
    assert counts["North"] == 3


def test_value_counts(ds):
    result = ae.value_counts(ds, "region")
    assert result["rows"][0]["count"] == 3


def test_filter_records(ds):
    result = ae.filter_records(ds, "sales", ">", 150)
    assert result["matches"] == 2
    assert all(row["sales"] > 150 for row in result["rows"])


def test_filter_isnull(ds):
    frame = ds.df.copy()
    frame.loc[0, "sales"] = None
    ds2 = build_dataset(frame, "nulls", "nulls.csv")
    result = ae.filter_records(ds2, "sales", "isnull")
    assert result["matches"] == 1


def test_time_series(ds):
    result = ae.analyse_time_series(ds, "date", "sales", "sum", "M")
    assert result["periods"] >= 3
    assert result["growth_pct"] is not None
    assert result["peak"]["value"] == 420.0


def test_correlations(ds):
    result = ae.calculate_correlations(ds, ["sales", "units"])
    assert result["pairs"]
    assert -1 <= result["pairs"][0]["correlation"] <= 1


def test_distribution(ds):
    result = ae.distribution(ds, "sales", bins=4)
    assert sum(bin_["count"] for bin_ in result["rows"]) == 6


def test_top_n(ds):
    result = ae.top_n(ds, "sales", n=3)
    values = [row["sales"] for row in result["rows"]]
    assert values == sorted(values, reverse=True)
    assert len(values) == 3


def test_crosstab(ds):
    result = ae.crosstab(ds, "region", "product", "sales")
    assert result["rows"]
    assert "__group" in result["rows"][0]


def test_quality_report(ds):
    report = quality_report(ds)
    assert 0 <= report["score"] <= 100
    assert "missing" in report
    assert "duplicates" in report
    assert "outliers" in report


def test_unknown_column_raises(ds):
    with pytest.raises(ValueError):
        ae.calculate_statistics(ds, "does_not_exist")
