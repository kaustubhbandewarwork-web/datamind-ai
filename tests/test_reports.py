"""Tests for insight generation, dashboards and report exports."""
from __future__ import annotations

import pandas as pd
import pytest

from core.data_processor import build_dataset
from core.insight_engine import generate_insights, summarize_dataset
from dashboard.chart_generator import build_chart, recommend_charts
from dashboard.dashboard_generator import build_dashboard
from reports.report_generator import REPORTLAB_AVAILABLE, build_report


@pytest.fixture()
def ds():
    frame = pd.DataFrame(
        {
            "region": ["North", "South", "North", "East", "South", "North", "West", "East"],
            "product": ["A", "B", "A", "C", "B", "C", "A", "B"],
            "sales": [100.0, 200.0, 150.0, 50.0, 300.0, 120.0, 90.0, 80.0],
            "profit": [10.0, 40.0, 15.0, 5.0, 60.0, 12.0, 9.0, 8.0],
            "date": pd.to_datetime(
                [
                    "2024-01-05", "2024-01-20", "2024-02-10", "2024-02-15",
                    "2024-03-01", "2024-03-20", "2024-04-01", "2024-04-15",
                ]
            ),
        }
    )
    return build_dataset(frame, "sales", "sales.csv")


def test_generate_insights(ds):
    insights = generate_insights(ds)
    assert insights
    for item in insights:
        assert {"title", "type", "fact", "priority"} <= set(item)
        assert item["fact"]


def test_insight_priorities_sorted(ds):
    insights = generate_insights(ds)
    priorities = [i["priority"] for i in insights]
    assert priorities == sorted(priorities)


def test_summarize_dataset(ds):
    summary = summarize_dataset(ds)
    assert "8" in summary
    assert "sales" in summary.lower()


def test_recommend_charts(ds):
    specs = recommend_charts(ds)
    assert specs
    assert all("type" in spec for spec in specs)


def test_build_each_chart(ds):
    for spec in recommend_charts(ds):
        fig, meta = build_chart(ds, spec)
        assert fig is not None
        assert meta["type"]


def test_chart_missing_column_is_graceful(ds):
    fig, meta = build_chart(ds, {"type": "bar", "x": "nope", "y": "sales"})
    assert fig is not None
    assert "not found" in str(fig.layout.annotations[0].text).lower()


def test_dashboard(ds):
    dash = build_dashboard(ds)
    assert dash["kpis"]
    assert dash["charts"]
    assert dash["rows"] == 8


def test_csv_report(ds):
    data, filename, mime = build_report(ds, "csv")
    assert filename.endswith(".csv")
    assert mime == "text/csv"
    assert b"region" in data


def test_excel_report(ds):
    data, filename, mime = build_report(ds, "excel")
    assert filename.endswith(".xlsx")
    assert data[:2] == b"PK"  # zip signature
    assert len(data) > 2000


@pytest.mark.skipif(not REPORTLAB_AVAILABLE, reason="reportlab not installed")
def test_pdf_report(ds):
    data, filename, mime = build_report(ds, "pdf")
    assert filename.endswith(".pdf")
    assert mime == "application/pdf"
    assert data[:4] == b"%PDF"
    assert len(data) > 3000


def test_unsupported_report_format(ds):
    with pytest.raises(ValueError):
        build_report(ds, "docx")
