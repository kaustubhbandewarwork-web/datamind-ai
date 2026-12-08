"""Automatic dashboard composition: KPIs + chart specs + table."""
from __future__ import annotations

from typing import Any

import pandas as pd

from core.data_processor import Dataset, quality_report
from core.insight_engine import pick_date_column, pick_primary_category, pick_primary_metric
from dashboard.chart_generator import recommend_charts


def build_kpis(ds: Dataset) -> list[dict[str, Any]]:
    """KPI cards that adapt to whatever the dataset contains."""
    kpis: list[dict[str, Any]] = []
    quality = quality_report(ds)

    kpis.append({"label": "Rows", "value": f"{ds.rows:,}", "help": "Total records in the active dataset"})
    kpis.append({"label": "Columns", "value": f"{ds.columns}", "help": "Number of columns"})

    metric = pick_primary_metric(ds)
    if metric:
        series = pd.to_numeric(ds.df[metric], errors="coerce").dropna()
        if not series.empty:
            total = float(series.sum())
            kpis.append(
                {
                    "label": f"Total {metric}",
                    "value": f"{total:,.0f}" if abs(total) >= 1000 else f"{total:,.2f}",
                    "help": f"SUM({metric}) across {len(series):,} non-null rows",
                }
            )
            kpis.append(
                {
                    "label": f"Average {metric}",
                    "value": f"{float(series.mean()):,.2f}",
                    "help": f"MEAN({metric})",
                }
            )

    category = pick_primary_category(ds)
    if category:
        counts = ds.df[category].value_counts()
        if len(counts):
            kpis.append(
                {
                    "label": f"Top {category}",
                    "value": str(counts.index[0])[:28],
                    "help": f"Most frequent value in {category} ({int(counts.iloc[0]):,} records)",
                }
            )

    date_col = pick_date_column(ds)
    if date_col:
        dates = pd.to_datetime(ds.df[date_col], errors="coerce").dropna()
        if len(dates):
            kpis.append(
                {
                    "label": "Date range",
                    "value": f"{dates.min().date()} → {dates.max().date()}",
                    "help": f"Coverage of {date_col} ({int((dates.max() - dates.min()).days)} days)",
                }
            )

    kpis.append(
        {
            "label": "Quality score",
            "value": f"{quality['score']}/100",
            "help": f"{len(quality['issues'])} issue(s): "
            + (", ".join(i["issue"] for i in quality["issues"][:3]) or "none"),
        }
    )
    return kpis[:6]


def build_dashboard(ds: Dataset, max_charts: int = 8) -> dict[str, Any]:
    return {
        "dataset": ds.name,
        "kpis": build_kpis(ds),
        "charts": recommend_charts(ds, limit=max_charts),
        "table_columns": [str(c) for c in ds.df.columns][:12],
        "rows": ds.rows,
        "columns": ds.columns,
    }
