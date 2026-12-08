"""Analysis tools exposed to the agent - thin wrappers over the deterministic engine."""
from __future__ import annotations

from typing import Any

from core import analysis_engine as ae
from core.data_processor import Dataset, outlier_report
from tools.base import ToolContext, ToolSpec

_DATASET_PARAM = {
    "dataset": {
        "type": "string",
        "description": "Optional dataset name or id. Defaults to the active dataset.",
    }
}


def _stats(ctx: ToolContext, ds: Dataset, column: str, agg: str = "sum") -> dict[str, Any]:
    return {"dataset": ds.name, **ae.calculate_statistics(ds, column, agg)}


def _group(ctx: ToolContext, ds: Dataset, group_by: str, metric: str | None = None,
           agg: str = "sum", top_n: int | None = None) -> dict[str, Any]:
    return {"dataset": ds.name, **ae.group_and_aggregate(ds, group_by, metric, agg, top_n)}


def _compare(ctx: ToolContext, ds: Dataset, category_column: str, metric: str | None = None,
             categories: list[str] | None = None, agg: str = "sum") -> dict[str, Any]:
    return {"dataset": ds.name, **ae.compare_categories(ds, category_column, metric, categories, agg)}


def _filter(ctx: ToolContext, ds: Dataset, column: str, operator: str, value: Any = None,
            value2: Any = None, limit: int = 20) -> dict[str, Any]:
    return {"dataset": ds.name, **ae.filter_records(ds, column, operator, value, value2, limit)}


def _timeseries(ctx: ToolContext, ds: Dataset, date_column: str, metric: str | None = None,
                agg: str = "sum", freq: str | None = None) -> dict[str, Any]:
    return {"dataset": ds.name, **ae.analyse_time_series(ds, date_column, metric, agg, freq)}


def _corr(ctx: ToolContext, ds: Dataset, columns: list[str] | None = None,
          method: str = "pearson") -> dict[str, Any]:
    return {"dataset": ds.name, **ae.calculate_correlations(ds, columns, method)}


def _outliers(ctx: ToolContext, ds: Dataset, column: str | None = None) -> dict[str, Any]:
    return {"dataset": ds.name, **outlier_report(ds, column), "calculation": "IQR outlier detection"}


def _top(ctx: ToolContext, ds: Dataset, column: str, n: int = 10, by: str | None = None,
         ascending: bool = False, group_by: str | None = None, agg: str = "sum") -> dict[str, Any]:
    return {
        "dataset": ds.name,
        **ae.top_n(ds, column, n, by, ascending, group_by, agg),
    }


def _distribution(ctx: ToolContext, ds: Dataset, column: str, bins: int = 15) -> dict[str, Any]:
    return {"dataset": ds.name, **ae.distribution(ds, column, bins)}


TOOLS = [
    ToolSpec(
        name="calculate_statistics",
        description=(
            "Compute one aggregate over one numeric column: sum, mean, median, count, min, max, "
            "std or nunique. Use this for questions like 'what is the total sales'."
        ),
        parameters={
            "type": "object",
            "properties": {
                **_DATASET_PARAM,
                "column": {"type": "string", "description": "Numeric column name."},
                "agg": {
                    "type": "string",
                    "enum": ["sum", "mean", "median", "count", "min", "max", "std", "nunique"],
                    "description": "Aggregation to apply (default sum).",
                },
            },
            "required": ["column"],
        },
        func=_stats,
    ),
    ToolSpec(
        name="group_and_aggregate",
        description=(
            "Group rows by a categorical column and aggregate a numeric metric. "
            "Answers questions like 'revenue by city' or 'sales by product, top 10'."
        ),
        parameters={
            "type": "object",
            "properties": {
                **_DATASET_PARAM,
                "group_by": {"type": "string", "description": "Categorical column to group by."},
                "metric": {"type": "string", "description": "Numeric column to aggregate (optional; omit for record counts)."},
                "agg": {"type": "string", "enum": ["sum", "mean", "median", "count", "min", "max", "std", "nunique"]},
                "top_n": {"type": "integer", "description": "Keep only the top N groups."},
            },
            "required": ["group_by"],
        },
        func=_group,
    ),
    ToolSpec(
        name="compare_categories",
        description=(
            "Compare specific category values against each other, e.g. 'compare IT and HR departments'. "
            "Accepts a list of category values to include."
        ),
        parameters={
            "type": "object",
            "properties": {
                **_DATASET_PARAM,
                "category_column": {"type": "string", "description": "Column holding the categories."},
                "metric": {"type": "string", "description": "Numeric metric to compare (optional)."},
                "categories": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Category values to compare (optional; omit to compare all).",
                },
                "agg": {"type": "string", "enum": ["sum", "mean", "median", "count", "min", "max"]},
            },
            "required": ["category_column"],
        },
        func=_compare,
    ),
    ToolSpec(
        name="filter_records",
        description=(
            "Filter rows with a condition and return matching rows plus counts. Operators: "
            ">, >=, <, <=, ==, !=, contains, between, isnull, notnull. "
            "Example: customers with purchases above 50000 -> column=purchases, operator='>', value=50000."
        ),
        parameters={
            "type": "object",
            "properties": {
                **_DATASET_PARAM,
                "column": {"type": "string"},
                "operator": {
                    "type": "string",
                    "enum": [">", ">=", "<", "<=", "==", "!=", "contains", "between", "isnull", "notnull"],
                },
                "value": {"type": ["string", "number", "null"]},
                "value2": {"type": ["string", "number", "null"], "description": "Upper bound for 'between'."},
                "limit": {"type": "integer", "description": "Max rows to return (default 20)."},
            },
            "required": ["column", "operator"],
        },
        func=_filter,
    ),
    ToolSpec(
        name="analyse_time_series",
        description=(
            "Aggregate a metric over time using a date column. Answers 'monthly revenue', "
            "'yearly growth', 'which month had the lowest profit'."
        ),
        parameters={
            "type": "object",
            "properties": {
                **_DATASET_PARAM,
                "date_column": {"type": "string"},
                "metric": {"type": "string", "description": "Numeric metric (optional)."},
                "agg": {"type": "string", "enum": ["sum", "mean", "median", "count", "min", "max"]},
                "freq": {"type": "string", "enum": ["D", "W", "M", "Q", "Y"]},
            },
            "required": ["date_column"],
        },
        func=_timeseries,
    ),
    ToolSpec(
        name="calculate_correlations",
        description="Correlation matrix and the strongest pairs between numeric columns.",
        parameters={
            "type": "object",
            "properties": {
                **_DATASET_PARAM,
                "columns": {"type": "array", "items": {"type": "string"}},
                "method": {"type": "string", "enum": ["pearson", "spearman", "kendall"]},
            },
            "required": [],
        },
        func=_corr,
    ),
    ToolSpec(
        name="detect_outliers",
        description="Find statistical outliers with the IQR method, optionally for one column.",
        parameters={
            "type": "object",
            "properties": {
                **_DATASET_PARAM,
                "column": {"type": "string", "description": "Optional numeric column."},
            },
            "required": [],
        },
        func=_outliers,
    ),
    ToolSpec(
        name="top_n_records",
        description=(
            "Return the top (or bottom) records by a column, either raw rows or grouped. "
            "Use for 'show top 10 products', 'highest paid employees'."
        ),
        parameters={
            "type": "object",
            "properties": {
                **_DATASET_PARAM,
                "column": {"type": "string"},
                "n": {"type": "integer"},
                "by": {"type": "string", "description": "Optional metric column to sort by."},
                "ascending": {"type": "boolean", "description": "true for bottom N."},
                "group_by": {"type": "string", "description": "Optional group column for aggregated top N."},
                "agg": {"type": "string", "enum": ["sum", "mean", "median", "count", "min", "max"]},
            },
            "required": ["column"],
        },
        func=_top,
    ),
    ToolSpec(
        name="distribution",
        description="Histogram style distribution of a numeric column (bin counts).",
        parameters={
            "type": "object",
            "properties": {
                **_DATASET_PARAM,
                "column": {"type": "string"},
                "bins": {"type": "integer"},
            },
            "required": ["column"],
        },
        func=_distribution,
    ),
]
