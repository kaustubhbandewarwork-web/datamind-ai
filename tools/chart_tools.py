"""Chart generation tools for the agent."""
from __future__ import annotations

from typing import Any

from dashboard.chart_generator import build_chart, recommend_charts
from core.data_processor import Dataset
from tools.base import ToolContext, ToolSpec


def _generate_chart(
    ctx: ToolContext,
    ds: Dataset,
    chart_type: str = "bar",
    x: str | None = None,
    y: str | None = None,
    agg: str = "sum",
    title: str = "",
    columns: list[str] | None = None,
    bins: int = 20,
) -> dict[str, Any]:
    kind = (chart_type or "bar").lower()
    if kind not in {"bar", "line", "area", "pie", "donut", "histogram", "scatter", "heatmap", "box"}:
        raise ValueError(
            f"Unsupported chart type '{chart_type}'. Use one of: bar, line, area, pie, donut, "
            "histogram, scatter, heatmap, box."
        )
    if kind in {"bar", "line", "area", "pie", "donut", "box"} and not x:
        numeric = ds.numeric_columns
        categorical = ds.categorical_columns
        if kind == "box":
            x = categorical[0] if categorical else None
            y = y or (numeric[0] if numeric else None)
        else:
            x = categorical[0] if categorical else None
            y = y or (numeric[0] if numeric else None)
        if not x:
            raise ValueError("This dataset has no categorical column for that chart type.")
    if kind == "histogram" and not x:
        x = y or (ds.numeric_columns[0] if ds.numeric_columns else None)
        if not x:
            raise ValueError("Histogram needs a numeric column.")
    if kind == "scatter" and (not x or not y):
        numeric = ds.numeric_columns
        if len(numeric) < 2:
            raise ValueError("Scatter plot needs two numeric columns.")
        x, y = numeric[0], numeric[1]
    if kind == "heatmap":
        columns = columns or ds.numeric_columns[:12]

    spec = {"type": kind, "x": x, "y": y, "agg": agg, "title": title}
    if columns:
        spec["columns"] = columns
    if kind == "histogram":
        spec["bins"] = bins

    fig, meta = build_chart(ds, spec)
    ctx.charts.append(meta)
    caption = meta.get("caption") or title or f"{kind} chart"

    return {
        "dataset": ds.name,
        "chart_type": kind,
        "x": x,
        "y": y,
        "aggregation": agg,
        "title": caption,
        "explanation": f"Rendered an interactive {kind} chart: {caption}.",
        "calculation": f"plotly {kind} chart over {ds.name}",
        "chart_index": len(ctx.charts) - 1,
    }


def _suggest_charts(ctx: ToolContext, ds: Dataset) -> dict[str, Any]:
    specs = recommend_charts(ds)
    return {
        "dataset": ds.name,
        "suggestions": specs,
        "count": len(specs),
        "calculation": "dtype-driven chart recommendation",
    }


TOOLS = [
    ToolSpec(
        name="generate_chart",
        description=(
            "Create an interactive chart for the user. Choose a chart type that fits the data: "
            "bar (rankings), line/area (trends over a date column), pie/donut (composition), "
            "histogram (distribution), scatter (two numeric columns), heatmap (correlations), "
            "box (spread by group)."
        ),
        parameters={
            "type": "object",
            "properties": {
                "dataset": {"type": "string", "description": "Optional dataset name or id."},
                "chart_type": {
                    "type": "string",
                    "enum": ["bar", "line", "area", "pie", "donut", "histogram", "scatter", "heatmap", "box"],
                },
                "x": {"type": "string", "description": "X axis / category column (or date column for line)."},
                "y": {"type": "string", "description": "Numeric metric column (optional)."},
                "agg": {"type": "string", "enum": ["sum", "mean", "median", "count", "min", "max"]},
                "title": {"type": "string"},
                "columns": {"type": "array", "items": {"type": "string"}, "description": "For heatmap: numeric columns."},
                "bins": {"type": "integer", "description": "For histogram."},
            },
            "required": ["chart_type"],
        },
        func=_generate_chart,
    ),
    ToolSpec(
        name="suggest_charts",
        description="List the charts that make sense for this dataset (does not render them).",
        parameters={
            "type": "object",
            "properties": {"dataset": {"type": "string"}},
            "required": [],
        },
        func=_suggest_charts,
    ),
]
