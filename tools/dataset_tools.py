"""Dataset level tools: inspection, summaries, quality checks."""
from __future__ import annotations

from typing import Any

import pandas as pd

from core.data_processor import (
    Dataset,
    duplicate_report,
    missing_report,
    outlier_report,
    quality_report,
)
from core.insight_engine import summarize_dataset
from tools.base import ToolContext, ToolSpec, table_preview

_DATASET_PARAM = {
    "dataset": {
        "type": "string",
        "description": "Optional dataset name or id. Defaults to the active dataset.",
    }
}


def _overview(ctx: ToolContext, ds: Dataset) -> dict[str, Any]:
    return {
        "dataset": ds.name,
        "filename": ds.filename,
        "sheet": ds.sheet,
        "rows": ds.rows,
        "columns": ds.columns,
        "memory_kb": ds.memory_kb,
        "column_types": {
            "numeric": ds.numeric_columns,
            "datetime": ds.datetime_columns,
            "categorical": ds.categorical_columns,
            "text": ds.text_columns,
        },
        "columns_detail": [
            {
                "name": p.name,
                "kind": p.kind,
                "dtype": p.pandas_dtype,
                "missing": p.missing,
                "missing_pct": p.missing_pct,
                "unique": p.unique,
                "sample": p.sample_values[:3],
            }
            for p in ds.profiles
        ],
        "sample_rows": table_preview(ds, 5),
        "auto_conversions": ds.conversions,
        "warnings": ds.warnings,
        "calculation": "df.shape + per-column dtype profiling",
    }


def _summary(ctx: ToolContext, ds: Dataset) -> dict[str, Any]:
    quality = quality_report(ds)
    return {
        "dataset": ds.name,
        "narrative": summarize_dataset(ds),
        "rows": ds.rows,
        "columns": ds.columns,
        "quality_score": quality["score"],
        "issues": quality["issues"],
        "numeric_columns": ds.numeric_columns,
        "datetime_columns": ds.datetime_columns,
        "categorical_columns": ds.categorical_columns,
        "calculation": "rule-based dataset summary",
    }


def _missing(ctx: ToolContext, ds: Dataset, column: str | None = None) -> dict[str, Any]:
    report = missing_report(ds)
    if column:
        for row in report["columns"]:
            if row["column"].lower() == column.lower():
                return {**row, "dataset": ds.name, "calculation": "COUNT(NULL) in column"}
        raise ValueError(f"Column '{column}' not found. Available: {', '.join(map(str, ds.df.columns))}")
    return {"dataset": ds.name, **report, "calculation": "COUNT(NULL) per column"}


def _duplicates(ctx: ToolContext, ds: Dataset) -> dict[str, Any]:
    report = duplicate_report(ds)
    return {"dataset": ds.name, **report, "calculation": "pandas df.duplicated()"}


def _describe_column(ctx: ToolContext, ds: Dataset, column: str) -> dict[str, Any]:
    resolved = ds.find_column(column)
    if not resolved:
        raise ValueError(f"Column '{column}' not found. Available: {', '.join(map(str, ds.df.columns))}")
    profile = ds.column(resolved)
    series = ds.df[resolved]
    extra: dict[str, Any] = {}
    if profile.kind == "categorical":
        counts = series.value_counts().head(10)
        extra["value_counts"] = [
            {"value": str(k), "count": int(v)} for k, v in counts.items()
        ]
    if profile.kind == "numeric":
        numeric = pd.to_numeric(series, errors="coerce").dropna()
        extra["quantiles"] = {
            "q1": round(float(numeric.quantile(0.25)), 4),
            "median": round(float(numeric.quantile(0.5)), 4),
            "q3": round(float(numeric.quantile(0.75)), 4),
        }
    return {
        "dataset": ds.name,
        "column": resolved,
        "kind": profile.kind,
        "dtype": profile.pandas_dtype,
        "non_null": profile.non_null,
        "missing": profile.missing,
        "missing_pct": profile.missing_pct,
        "unique": profile.unique,
        "stats": profile.stats,
        **extra,
        "calculation": f"profile of column {resolved}",
    }


def _list_datasets(ctx: ToolContext) -> dict[str, Any]:
    items = []
    for ds in ctx.registry.all():
        items.append(
            {
                "id": ds.id,
                "name": ds.name,
                "filename": ds.filename,
                "rows": ds.rows,
                "columns": ds.columns,
                "active": ds.id == ctx.registry.active_id,
            }
        )
    return {"datasets": items, "count": len(items), "calculation": "session registry"}


TOOLS = [
    ToolSpec(
        name="inspect_dataset",
        description=(
            "Show the structure of a dataset: number of rows/columns, column names, data types, "
            "missing counts, sample rows and any automatic type conversions."
        ),
        parameters={"type": "object", "properties": {**_DATASET_PARAM}, "required": []},
        func=_overview,
    ),
    ToolSpec(
        name="get_dataset_summary",
        description=(
            "Return a plain-language summary of the dataset plus a data quality score and a list "
            "of data quality issues. Use this to explain a dataset to a non-technical user."
        ),
        parameters={"type": "object", "properties": {**_DATASET_PARAM}, "required": []},
        func=_summary,
    ),
    ToolSpec(
        name="find_missing_values",
        description="Report missing values per column, or the exact missing count for one column.",
        parameters={
            "type": "object",
            "properties": {
                **_DATASET_PARAM,
                "column": {"type": "string", "description": "Optional single column to inspect."},
            },
            "required": [],
        },
        func=_missing,
    ),
    ToolSpec(
        name="detect_duplicates",
        description="Count exact duplicate rows and return a few duplicate examples.",
        parameters={"type": "object", "properties": {**_DATASET_PARAM}, "required": []},
        func=_duplicates,
    ),
    ToolSpec(
        name="describe_column",
        description="Detailed statistics for one column (distribution, top values, quartiles).",
        parameters={
            "type": "object",
            "properties": {
                **_DATASET_PARAM,
                "column": {"type": "string", "description": "Column name."},
            },
            "required": ["column"],
        },
        func=_describe_column,
    ),
    ToolSpec(
        name="list_datasets",
        description="List every dataset loaded in this session and which one is active.",
        parameters={"type": "object", "properties": {}, "required": []},
        func=_list_datasets,
        needs_dataset=False,
    ),
]
