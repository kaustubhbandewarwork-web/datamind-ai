"""Tests for the agent tool layer (schemas + execution)."""
from __future__ import annotations

import pandas as pd
import pytest

from core.agent import TOOL_REGISTRY, build_tool_registry
from core.data_processor import build_dataset
from core.registry import DataRegistry
from tools.base import ToolContext


@pytest.fixture()
def ctx():
    frame = pd.DataFrame(
        {
            "region": ["North", "South", "North", "East"],
            "product": ["A", "B", "A", "C"],
            "sales": [100.0, 200.0, 150.0, 50.0],
            "profit": [10.0, 40.0, 15.0, 5.0],
            "date": pd.to_datetime(["2024-01-05", "2024-01-20", "2024-02-10", "2024-02-15"]),
        }
    )
    reg = DataRegistry()
    reg.add(build_dataset(frame, "sales", "sales.csv"))
    return ToolContext(registry=reg)


def test_registry_contains_core_tools():
    names = set(build_tool_registry())
    expected = {
        "inspect_dataset",
        "get_dataset_summary",
        "calculate_statistics",
        "group_and_aggregate",
        "filter_records",
        "analyse_time_series",
        "calculate_correlations",
        "detect_outliers",
        "top_n_records",
        "generate_chart",
        "suggest_charts",
        "document_overview",
        "search_document",
        "export_report",
    }
    assert expected <= names
    for spec in TOOL_REGISTRY.values():
        assert spec.description
        assert spec.parameters["type"] == "object"


def test_execute_inspect(ctx):
    result = TOOL_REGISTRY["inspect_dataset"].execute(ctx, {})
    assert result["rows"] == 4
    assert result["columns"] == 5
    names = {item["name"] for item in result["columns_detail"]}
    assert {"region", "sales", "profit"} <= names


def test_execute_statistics(ctx):
    result = TOOL_REGISTRY["calculate_statistics"].execute(
        ctx, {"column": "sales", "agg": "sum"}
    )
    assert result["value"] == 500.0


def test_execute_group(ctx):
    result = TOOL_REGISTRY["group_and_aggregate"].execute(
        ctx, {"group_by": "region", "metric": "sales", "agg": "sum"}
    )
    totals = {row["region"]: row["sum"] for row in result["rows"]}
    assert totals["North"] == 250.0


def test_execute_filter(ctx):
    result = TOOL_REGISTRY["filter_records"].execute(
        ctx, {"column": "sales", "operator": ">", "value": 150}
    )
    assert result["matches"] == 1


def test_execute_chart(ctx):
    result = TOOL_REGISTRY["generate_chart"].execute(
        ctx, {"chart_type": "bar", "x": "region", "y": "sales"}
    )
    assert result["chart_type"] == "bar"
    assert len(ctx.charts) == 1


def test_execute_report(ctx):
    result = TOOL_REGISTRY["export_report"].execute(ctx, {"format": "csv"})
    assert result["download_ready"] is True
    assert result["filename"] in ctx.files
    assert ctx.files[result["filename"]]["bytes"]


def test_execute_unknown_column_returns_error(ctx):
    with pytest.raises(ValueError):
        TOOL_REGISTRY["calculate_statistics"].execute(ctx, {"column": "missing_col"})


def test_document_search():
    reg = DataRegistry()
    doc = build_dataset(
        pd.DataFrame(),
        "report",
        "report.txt",
        source_kind="document",
        document_text=(
            "Revenue grew by 12 percent. The East region underperformed. "
            "Recommendations: invest in East region sales."
        ),
    )
    reg.add(doc)
    tool_ctx = ToolContext(registry=reg)
    result = TOOL_REGISTRY["search_document"].execute(tool_ctx, {"query": "East region"})
    assert result["found"] is True
    assert result["snippets"]
    assert "East" in result["snippets"][0]["text"]
