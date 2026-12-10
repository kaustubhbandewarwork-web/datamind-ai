"""Plotly chart builders with a consistent visual theme."""
from __future__ import annotations

import math
from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from config import SETTINGS
from core.data_processor import Dataset
from core.insight_engine import pick_date_column, pick_primary_category, pick_primary_metric

PALETTE = [
    "#6366f1", "#22d3ee", "#f59e0b", "#ef4444", "#10b981",
    "#a855f7", "#3b82f6", "#ec4899", "#84cc16", "#f97316",
]
GRID = "#e5e7eb"
FONT = "Inter, Segoe UI, Arial, sans-serif"


def _theme(fig: go.Figure, title: str = "", height: int = 380) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(size=15, color="#111827", family=FONT), x=0.01),
        template="plotly_white",
        height=height,
        margin=dict(l=10, r=10, t=50, b=10),
        font=dict(family=FONT, size=12, color="#374151"),
        colorway=PALETTE,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        legend=dict(
            orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1,
            font=dict(size=10), itemsizing="constant",
        ),
        hoverlabel=dict(bgcolor="white", font_size=12, font_family=FONT),
    )
    fig.update_xaxes(gridcolor=GRID, zeroline=False, showline=False)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, showline=False)
    return fig


def _empty(title: str, message: str) -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(
        text=message,
        xref="paper", yref="paper", x=0.5, y=0.5, showarrow=False,
        font=dict(size=14, color="#6b7280"),
    )
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return _theme(fig, title, height=320)


def _aggregate(series: pd.Series, group: pd.Series, agg: str) -> pd.Series:
    func = (agg or "sum").lower()
    numeric = pd.to_numeric(series, errors="coerce")
    mapping = {
        "sum": numeric.groupby(group).sum,
        "mean": numeric.groupby(group).mean,
        "median": numeric.groupby(group).median,
        "count": numeric.groupby(group).count,
        "max": numeric.groupby(group).max,
        "min": numeric.groupby(group).min,
    }
    if func not in mapping:
        func = "sum"
    return mapping[func]().sort_values(ascending=False)


# --------------------------------------------------------------------------- #
# individual charts
# --------------------------------------------------------------------------- #
def bar_chart(ds: Dataset, x: str, y: str | None, agg: str = "sum", title: str = "") -> go.Figure:
    if x not in ds.df.columns:
        return _empty(title or "Bar chart", f"Column '{x}' not found.")
    if y and y in ds.df.columns:
        grouped = _aggregate(ds.df[y], ds.df[x], agg)
        grouped = grouped.head(SETTINGS.max_chart_categories)
        fig = px.bar(
            x=grouped.index.astype(str), y=grouped.values,
            labels={"x": x, "y": f"{agg}_{y}"},
            color=grouped.values, color_continuous_scale="Blues",
        )
        fig.update_layout(coloraxis_showscale=False)
        caption = f"{agg.title()} of {y} by {x}"
    else:
        counts = ds.df[x].value_counts().head(SETTINGS.max_chart_categories)
        fig = px.bar(x=counts.index.astype(str), y=counts.values, labels={"x": x, "y": "records"})
        caption = f"Record count by {x}"
    fig.update_traces(marker_line_width=0)
    return _theme(fig, title or caption)


def line_chart(ds: Dataset, date_column: str, y: str | None, agg: str = "sum", title: str = "") -> go.Figure:
    if date_column not in ds.df.columns:
        return _empty(title or "Trend", f"Column '{date_column}' not found.")
    dates = pd.to_datetime(ds.df[date_column], errors="coerce")
    mask = dates.notna()
    if mask.sum() < 2:
        return _empty(title or "Trend", "Not enough valid dates to build a trend.")
    span = (dates.max() - dates.min()).days
    freq = "D" if span <= 62 else "W" if span <= 400 else "M" if span <= 1200 else "Q"

    if y and y in ds.df.columns:
        values = pd.to_numeric(ds.df.loc[mask, y], errors="coerce")
        series = values.groupby(dates[mask].dt.to_period(freq)).sum()
        column = y
    else:
        series = dates[mask].groupby(dates[mask].dt.to_period(freq)).size()
        column = "records"

    series = series.sort_index()
    fig = px.line(
        x=[str(p) for p in series.index], y=series.values,
        labels={"x": date_column, "y": column}, markers=True,
    )
    fig.update_traces(line=dict(width=3, color=PALETTE[0]), marker=dict(size=6))
    return _theme(fig, title or f"{column.title()} over time")


def pie_chart(ds: Dataset, names: str, values: str | None, agg: str = "sum", donut: bool = True, title: str = "") -> go.Figure:
    if names not in ds.df.columns:
        return _empty(title or "Share", f"Column '{names}' not found.")
    if values and values in ds.df.columns:
        grouped = _aggregate(ds.df[values], ds.df[names], agg).head(12)
    else:
        grouped = ds.df[names].value_counts().head(12)
    grouped = grouped[grouped > 0]
    if grouped.empty:
        return _empty(title or "Share", "No positive values to plot.")
    fig = px.pie(
        names=grouped.index.astype(str), values=grouped.values,
        hole=0.55 if donut else 0.0, color_discrete_sequence=PALETTE,
    )
    fig.update_traces(textposition="inside", textinfo="percent+label")
    fig.update_layout(showlegend=False)  # slice labels already carry the names
    return _theme(fig, title or f"Share by {names}")


def histogram_chart(ds: Dataset, column: str, bins: int = 20, title: str = "") -> go.Figure:
    if column not in ds.df.columns:
        return _empty(title or "Distribution", f"Column '{column}' not found.")
    series = pd.to_numeric(ds.df[column], errors="coerce").dropna()
    if series.empty:
        return _empty(title or "Distribution", f"'{column}' has no numeric values.")
    fig = px.histogram(series, nbins=max(5, min(bins, 60)), labels={"value": column})
    fig.update_traces(marker_color=PALETTE[1], marker_line_width=1, marker_line_color="white")
    return _theme(fig, title or f"Distribution of {column}")


def scatter_chart(ds: Dataset, x: str, y: str, color: str | None = None, title: str = "") -> go.Figure:
    for col in [x, y]:
        if col not in ds.df.columns:
            return _empty(title or "Relationship", f"Column '{col}' not found.")
    frame = ds.df[[c for c in [x, y, color] if c]].copy()
    frame[x] = pd.to_numeric(frame[x], errors="coerce")
    frame[y] = pd.to_numeric(frame[y], errors="coerce")
    frame = frame.dropna(subset=[x, y]).head(3000)
    if frame.empty:
        return _empty(title or "Relationship", "No valid numeric pairs to plot.")
    fig = px.scatter(frame, x=x, y=y, color=color, opacity=0.7, color_discrete_sequence=PALETTE)
    return _theme(fig, title or f"{x} vs {y}")


def heatmap_chart(ds: Dataset, columns: list[str] | None = None, title: str = "") -> go.Figure:
    cols = columns or ds.numeric_columns
    cols = [c for c in cols if c in ds.df.columns][:15]
    if len(cols) < 2:
        return _empty(title or "Correlation", "At least two numeric columns are required.")
    corr = ds.df[cols].apply(pd.to_numeric, errors="coerce").corr().round(2)
    fig = go.Figure(
        data=go.Heatmap(
            z=corr.values, x=corr.columns.astype(str), y=corr.index.astype(str),
            colorscale="RdBu", zmid=0, zmin=-1, zmax=1,
            text=corr.values, texttemplate="%{text}",
            hovertemplate="%{y} × %{x}: %{z}<extra></extra>",
        )
    )
    return _theme(fig, title or "Correlation heatmap", height=440)


def box_chart(ds: Dataset, x: str, y: str, title: str = "") -> go.Figure:
    if x not in ds.df.columns or y not in ds.df.columns:
        return _empty(title or "Spread", "Required columns not found.")
    frame = ds.df[[x, y]].copy()
    frame[y] = pd.to_numeric(frame[y], errors="coerce")
    frame = frame.dropna()
    top_x = frame[x].value_counts().head(8).index
    frame = frame[frame[x].isin(top_x)]
    if frame.empty:
        return _empty(title or "Spread", "No values to plot.")
    fig = px.box(frame, x=x, y=y, color=x, color_discrete_sequence=PALETTE)
    return _theme(fig, title or f"{y} spread by {x}")


def area_chart(ds: Dataset, date_column: str, y: str | None, agg: str = "sum", title: str = "") -> go.Figure:
    fig = line_chart(ds, date_column, y, agg, title)
    for trace in fig.data:
        try:
            trace.update(fill="tozeroy", line=dict(width=2))
        except Exception:  # noqa: BLE001
            continue
    return fig


# --------------------------------------------------------------------------- #
# generic dispatcher
# --------------------------------------------------------------------------- #
CHART_TYPES = {
    "bar": bar_chart,
    "line": line_chart,
    "area": area_chart,
    "pie": pie_chart,
    "donut": lambda ds, names=None, values=None, agg="sum", title="": pie_chart(ds, names, values, agg, True, title),
    "histogram": histogram_chart,
    "scatter": scatter_chart,
    "heatmap": heatmap_chart,
    "box": box_chart,
}


def build_chart(ds: Dataset, spec: dict[str, Any]) -> tuple[go.Figure, dict[str, Any]]:
    kind = (spec.get("type") or "bar").lower()
    title = spec.get("title") or ""
    x = spec.get("x")
    y = spec.get("y")
    agg = spec.get("agg") or "sum"

    if kind == "bar":
        fig = bar_chart(ds, x, y, agg, title)
    elif kind in {"line", "area"}:
        fig = CHART_TYPES[kind](ds, x, y, agg, title)
    elif kind in {"pie", "donut"}:
        fig = pie_chart(ds, x, y, agg, kind == "donut", title)
    elif kind == "histogram":
        fig = histogram_chart(ds, x, spec.get("bins", 20), title)
    elif kind == "scatter":
        fig = scatter_chart(ds, x, y, spec.get("color"), title)
    elif kind == "heatmap":
        fig = heatmap_chart(ds, spec.get("columns"), title)
    elif kind == "box":
        fig = box_chart(ds, x, y, title)
    else:
        fig = _empty(title or "Chart", f"Unknown chart type '{kind}'.")

    meta = {**spec, "type": kind, "caption": fig.layout.title.text or title}
    return fig, meta


# --------------------------------------------------------------------------- #
# automatic chart recommendation
# --------------------------------------------------------------------------- #
def recommend_charts(ds: Dataset, limit: int = 8) -> list[dict[str, Any]]:
    """Pick meaningful charts for whatever columns the dataset happens to have."""
    specs: list[dict[str, Any]] = []
    if ds.df is None or ds.df.empty:
        return specs

    metric = pick_primary_metric(ds)
    category = pick_primary_category(ds)
    date_col = pick_date_column(ds)
    numeric = ds.numeric_columns
    categories = [
        c for c in ds.categorical_columns
        if 1 < ds.df[c].nunique() <= 30
    ]

    if metric and category:
        specs.append(
            {"type": "bar", "x": category, "y": metric, "agg": "sum",
             "title": f"{metric.title()} by {category}", "reason": "ranking of a key metric"}
        )
        specs.append(
            {"type": "donut", "x": category, "y": metric, "agg": "sum",
             "title": f"Share of {metric} by {category}", "reason": "composition"}
        )

    if date_col and metric:
        specs.append(
            {"type": "line", "x": date_col, "y": metric, "agg": "sum",
             "title": f"{metric.title()} trend over time", "reason": "time trend"}
        )
    elif date_col:
        specs.append(
            {"type": "line", "x": date_col, "y": None, "agg": "count",
             "title": "Records over time", "reason": "activity volume"}
        )

    secondary_cats = [c for c in categories if c != category][:2]
    for cat in secondary_cats:
        if metric:
            specs.append(
                {"type": "bar", "x": cat, "y": metric, "agg": "mean",
                 "title": f"Average {metric} by {cat}", "reason": "secondary breakdown"}
            )

    if len(numeric) >= 2:
        specs.append(
            {"type": "scatter", "x": numeric[0], "y": numeric[1],
             "title": f"{numeric[0]} vs {numeric[1]}", "reason": "relationship between metrics"}
        )
    if len(numeric) >= 3:
        specs.append(
            {"type": "heatmap", "columns": numeric[:12],
             "title": "Correlation heatmap", "reason": "metric relationships"}
        )
    if numeric:
        specs.append(
            {"type": "histogram", "x": metric or numeric[0], "bins": 24,
             "title": f"Distribution of {metric or numeric[0]}", "reason": "value distribution"}
        )
    if category and numeric:
        specs.append(
            {"type": "box", "x": category, "y": metric or numeric[0],
             "title": f"Spread of {metric or numeric[0]} by {category}", "reason": "variability by group"}
        )

    # de-duplicate on (type, x, y)
    seen = set()
    unique = []
    for spec in specs:
        key = (spec["type"], spec.get("x"), spec.get("y"))
        if key in seen:
            continue
        seen.add(key)
        unique.append(spec)
    return unique[:limit]
