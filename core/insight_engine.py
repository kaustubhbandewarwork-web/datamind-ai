"""
Rule-based insight generation.

The engine inspects a dataset and produces *verified* observations.  Each
insight is stored as three clearly separated pieces:

* ``fact``            - a number/statement computed from the data,
* ``explanation``     - a cautious, data-backed interpretation,
* ``recommendation``  - an optional suggested next step.

Because everything is derived from pandas results, the insight engine works
without any LLM API key.  When an LLM *is* configured, it may be used to
rewrite these facts in nicer language - but never to invent new numbers.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

from config import SETTINGS
from core.data_processor import Dataset, missing_report, outlier_report, quality_report

METRIC_HINTS = (
    "revenue",
    "sales",
    "amount",
    "profit",
    "price",
    "total",
    "value",
    "cost",
    "salary",
    "income",
    "quantity",
    "qty",
    "units",
    "score",
    "marks",
    "budget",
    "spend",
)

CATEGORY_HINTS = (
    "city",
    "region",
    "state",
    "country",
    "category",
    "product",
    "department",
    "dept",
    "segment",
    "customer",
    "name",
    "team",
    "channel",
    "gender",
    "branch",
    "store",
)

DATE_HINTS = ("date", "day", "month", "year", "created", "order_date", "timestamp", "period")


# --------------------------------------------------------------------------- #
# column selection heuristics
# --------------------------------------------------------------------------- #
def pick_primary_metric(ds: Dataset) -> str | None:
    numeric = ds.numeric_columns
    if not numeric:
        return None
    for hint in METRIC_HINTS:
        for col in numeric:
            if hint in col.lower():
                return col
    # fall back to the numeric column with the widest spread
    scores = {}
    for col in numeric:
        series = pd.to_numeric(ds.df[col], errors="coerce").dropna()
        scores[col] = float(series.std()) if len(series) > 1 else 0.0
    return max(scores, key=scores.get) if scores else numeric[0]


def pick_primary_category(ds: Dataset) -> str | None:
    candidates = ds.categorical_columns
    if not candidates:
        return None
    for hint in CATEGORY_HINTS:
        for col in candidates:
            if hint in col.lower() and 1 < ds.df[col].nunique() <= 100:
                return col
    scored = []
    for col in candidates:
        n = ds.df[col].nunique(dropna=True)
        if 1 < n <= min(50, max(2, len(ds.df) // 2)):
            scored.append((n, col))
    if not scored:
        return candidates[0]
    scored.sort()
    return scored[0][1]


def pick_date_column(ds: Dataset) -> str | None:
    if not ds.datetime_columns:
        return None
    for hint in DATE_HINTS:
        for col in ds.datetime_columns:
            if hint in col.lower():
                return col
    return ds.datetime_columns[0]


# --------------------------------------------------------------------------- #
# insight objects
# --------------------------------------------------------------------------- #
def _insight(
    *,
    title: str,
    kind: str,
    fact: str,
    explanation: str,
    recommendation: str | None,
    calculation: str,
    columns: list[str],
    values: dict[str, Any],
    priority: int,
) -> dict[str, Any]:
    return {
        "title": title,
        "type": kind,
        "fact": fact,
        "explanation": explanation,
        "recommendation": recommendation,
        "evidence": {
            "calculation": calculation,
            "columns": columns,
            "values": values,
        },
        "priority": priority,
    }


def _fmt(value: Any) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, (int, np.integer)):
        return f"{int(value):,}"
    if isinstance(value, (float, np.floating)):
        if math.isnan(value) or math.isinf(value):
            return "n/a"
        if abs(value) >= 1000:
            return f"{value:,.2f}"
        return f"{value:,.4g}"
    return str(value)


# --------------------------------------------------------------------------- #
# generators
# --------------------------------------------------------------------------- #
def _ranking_insights(ds: Dataset, metric: str, category: str) -> list[dict[str, Any]]:
    insights: list[dict[str, Any]] = []
    series = pd.to_numeric(ds.df[metric], errors="coerce")
    grouped = series.groupby(ds.df[category], dropna=True).sum().sort_values(ascending=False)
    if grouped.empty:
        return insights

    total = float(grouped.sum())
    top_label, top_value = grouped.index[0], float(grouped.iloc[0])
    low_label, low_value = grouped.index[-1], float(grouped.iloc[-1])
    top_share = round(top_value / total * 100, 2) if total else None

    insights.append(
        _insight(
            title=f"Top performer: {top_label}",
            kind="ranking",
            fact=f"'{top_label}' has the highest total {metric} at {_fmt(top_value)}.",
            explanation=f"It contributes {top_share}% of the overall {metric} ({_fmt(total)}).",
            recommendation=f"Study what drives {top_label} and check if it can be replicated elsewhere.",
            calculation=f"SUM({metric}) grouped by {category}, sorted descending",
            columns=[category, metric],
            values={"labels": [str(x) for x in grouped.index[:10].tolist()],
                    "values": [round(float(v), 4) for v in grouped.values[:10]],
                    "top": str(top_label), "top_value": round(top_value, 4),
                    "total": round(total, 4), "top_share_pct": top_share},
            priority=1,
        )
    )

    if len(grouped) > 1:
        insights.append(
            _insight(
                title=f"Lowest performer: {low_label}",
                kind="ranking",
                fact=f"'{low_label}' has the lowest total {metric} at {_fmt(low_value)}.",
                explanation=f"The gap between best and worst is {_fmt(top_value - low_value)} "
                f"({round(top_value / low_value, 2) if low_value else 'n/a'}x).",
                recommendation=f"Review pricing, stock or staffing for {low_label}.",
                calculation=f"SUM({metric}) grouped by {category}, ascending",
                columns=[category, metric],
                values={"low": str(low_label), "low_value": round(low_value, 4)},
                priority=3,
            )
        )

    if len(grouped) >= 3:
        top3 = round(float(grouped.head(3).sum()) / total * 100, 2) if total else None
        insights.append(
            _insight(
                title="Revenue concentration",
                kind="distribution",
                fact=f"The top 3 {category} values account for {top3}% of total {metric}.",
                explanation="A high share means performance depends on a few groups.",
                recommendation="Reduce dependency by growing the long tail."
                if top3 and top3 > 60
                else "Distribution looks reasonably balanced.",
                calculation=f"SUM of top 3 groups / total SUM({metric}) x 100",
                columns=[category, metric],
                values={"top3_share_pct": top3, "groups": int(len(grouped))},
                priority=4,
            )
        )

    return insights


def _trend_insights(ds: Dataset, date_col: str, metric: str | None) -> list[dict[str, Any]]:
    insights: list[dict[str, Any]] = []
    dates = pd.to_datetime(ds.df[date_col], errors="coerce")
    mask = dates.notna()
    if mask.sum() < 4:
        return insights

    freq = "M" if (dates.max() - dates.min()).days > 90 else "W"
    label = "month" if freq == "M" else "week"

    if metric:
        values = pd.to_numeric(ds.df.loc[mask, metric], errors="coerce")
        series = values.groupby(dates[mask].dt.to_period(freq)).sum()
        unit = metric
    else:
        series = dates[mask].groupby(dates[mask].dt.to_period(freq)).size()
        unit = "records"

    series = series.sort_index()
    if len(series) < 2:
        return insights

    first, last = float(series.iloc[0]), float(series.iloc[-1])
    growth = round((last - first) / abs(first) * 100, 2) if first else None
    peak_period, peak_value = str(series.idxmax()), float(series.max())
    low_period, low_value = str(series.idxmin()), float(series.min())
    direction = "grew" if growth is not None and growth > 0 else "declined"

    insights.append(
        _insight(
            title=f"{unit.title()} trend over time",
            kind="trend",
            fact=f"{unit.title()} {direction} from {_fmt(first)} to {_fmt(last)} between "
            f"{series.index[0]} and {series.index[-1]}"
            + (f" ({growth:+.1f}%)." if growth is not None else "."),
            explanation=f"Best {label}: {peak_period} ({_fmt(peak_value)}); "
            f"weakest {label}: {low_period} ({_fmt(low_value)}).",
            recommendation="Investigate seasonality and plan capacity around peak periods."
            if growth is not None and growth > 10
            else "Review the periods with weak performance for root causes.",
            calculation=f"SUM({unit}) per {label} of {date_col}",
            columns=[date_col] + ([metric] if metric else []),
            values={
                "periods": [str(p) for p in series.index.tolist()],
                "values": [round(float(v), 4) for v in series.values.tolist()],
                "growth_pct": growth,
                "peak": peak_period,
                "peak_value": round(peak_value, 4),
            },
            priority=2,
        )
    )
    return insights


def _correlation_insights(ds: Dataset) -> list[dict[str, Any]]:
    numeric = ds.numeric_columns
    if len(numeric) < 2:
        return []
    frame = ds.df[numeric].apply(pd.to_numeric, errors="coerce")
    corr = frame.corr()
    best_pair = None
    best_value = 0.0
    for i, a in enumerate(numeric):
        for b in numeric[i + 1:]:
            value = corr.loc[a, b]
            if pd.isna(value):
                continue
            if abs(value) > abs(best_value):
                best_value, best_pair = float(value), (a, b)
    if not best_pair or abs(best_value) < 0.5:
        return []

    a, b = best_pair
    strength = "strong" if abs(best_value) >= 0.7 else "moderate"
    direction = "positive" if best_value > 0 else "negative"
    return [
        _insight(
            title=f"{strength.title()} {direction} relationship",
            kind="correlation",
            fact=f"{a} and {b} show a {strength} {direction} correlation (r = {round(best_value, 3)}).",
            explanation="Correlation is not causation - verify with domain knowledge before acting.",
            recommendation=f"Explore {a} vs {b} together in the dashboard to spot the pattern.",
            calculation=f"Pearson correlation between {a} and {b}",
            columns=[a, b],
            values={"r": round(best_value, 3), "column_a": a, "column_b": b},
            priority=5,
        )
    ]


def _quality_insights(ds: Dataset) -> list[dict[str, Any]]:
    insights: list[dict[str, Any]] = []
    report = quality_report(ds)
    missing = report["missing"]
    if missing["total_missing"]:
        worst = missing["columns"][0]
        insights.append(
            _insight(
                title="Missing data needs attention",
                kind="quality",
                fact=f"{missing['total_missing']:,} cells are empty ({missing['missing_pct']}% of the dataset).",
                explanation=f"'{worst['column']}' is the most affected column with "
                f"{worst['missing']:,} missing values ({worst['missing_pct']}%).",
                recommendation="Decide per column whether to drop, fill or investigate the missing records.",
                calculation="COUNT(NULL) per column / total cells x 100",
                columns=[worst["column"]],
                values={"total_missing": missing["total_missing"],
                        "missing_pct": missing["missing_pct"],
                        "worst_column": worst["column"]},
                priority=4,
            )
        )

    if report["duplicates"]["duplicate_rows"]:
        insights.append(
            _insight(
                title="Duplicate rows detected",
                kind="quality",
                fact=f"{report['duplicates']['duplicate_rows']:,} rows are exact duplicates "
                f"({report['duplicates']['duplicate_pct']}%).",
                explanation="Duplicates can inflate totals and skew averages.",
                recommendation="Remove duplicates before publishing KPIs.",
                calculation="COUNT(rows where all columns repeat)",
                columns=list(map(str, ds.df.columns[:6])),
                values={"duplicates": report["duplicates"]["duplicate_rows"]},
                priority=4,
            )
        )

    outliers = outlier_report(ds)
    if outliers["results"]:
        top = max(outliers["results"], key=lambda r: r["outliers"])
        insights.append(
            _insight(
                title=f"Outliers in {top['column']}",
                kind="outlier",
                fact=f"{top['outliers']:,} values in {top['column']} fall outside "
                f"[{top['lower_bound']}, {top['upper_bound']}].",
                explanation="Extreme values can be genuine spikes or data-entry errors.",
                recommendation="Check a few outlier rows before excluding them.",
                calculation=f"IQR method (x{SETTINGS.outlier_iqr_multiplier})",
                columns=[top["column"]],
                values=top,
                priority=6,
            )
        )
    return insights


def _top_record_insight(ds: Dataset, metric: str) -> list[dict[str, Any]]:
    series = pd.to_numeric(ds.df[metric], errors="coerce")
    if series.dropna().empty:
        return []
    idx = series.idxmax()
    row = ds.df.loc[idx].astype(object).to_dict()
    compact = {str(k): (round(float(v), 4) if isinstance(v, (int, float, np.number)) else str(v))
               for k, v in list(row.items())[:8]}
    return [
        _insight(
            title=f"Highest {metric} record",
            kind="record",
            fact=f"The single highest {metric} is {_fmt(float(series.max()))}.",
            explanation=f"Record details: {', '.join(f'{k}={v}' for k, v in compact.items())}",
            recommendation=None,
            calculation=f"MAX({metric}) row lookup",
            columns=[metric],
            values={"value": round(float(series.max()), 4), "row": compact},
            priority=5,
        )
    ]


def generate_insights(ds: Dataset) -> list[dict[str, Any]]:
    """Return a prioritised list of verified insights for a dataset."""
    if ds.df is None or ds.df.empty:
        return []

    metric = pick_primary_metric(ds)
    category = pick_primary_category(ds)
    date_col = pick_date_column(ds)

    insights: list[dict[str, Any]] = []
    if metric and category:
        insights += _ranking_insights(ds, metric, category)
    if date_col:
        insights += _trend_insights(ds, date_col, metric)
    insights += _correlation_insights(ds)
    if metric:
        insights += _top_record_insight(ds, metric)
    insights += _quality_insights(ds)

    # de-duplicate by title, then prioritise
    seen: set[str] = set()
    unique: list[dict[str, Any]] = []
    for item in insights:
        if item["title"] in seen:
            continue
        seen.add(item["title"])
        unique.append(item)

    unique.sort(key=lambda x: x["priority"])
    return unique[: SETTINGS.max_insights]


def summarize_dataset(ds: Dataset) -> str:
    """A deterministic, human readable description of the dataset."""
    if ds.df is None or ds.df.empty:
        if ds.document_text:
            words = len(ds.document_text.split())
            return f"'{ds.name}' is a text document with about {words:,} words."
        return ""

    metric = pick_primary_metric(ds)
    category = pick_primary_category(ds)
    date_col = pick_date_column(ds)
    missing = missing_report(ds)

    parts = [
        f"'{ds.name}' contains {ds.rows:,} rows and {ds.columns} columns "
        f"({len(ds.numeric_columns)} numeric, {len(ds.datetime_columns)} date, "
        f"{len(ds.categorical_columns)} categorical)."
    ]
    if missing["total_missing"]:
        parts.append(
            f"Data quality: {missing['total_missing']:,} empty cells "
            f"({missing['missing_pct']}%), affecting {missing['columns_with_missing']} column(s)."
        )
    else:
        parts.append("Data quality: no missing values found.")

    if metric and category:
        grouped = (
            pd.to_numeric(ds.df[metric], errors="coerce")
            .groupby(ds.df[category], dropna=True)
            .sum()
            .sort_values(ascending=False)
        )
        if not grouped.empty:
            parts.append(
                f"The biggest {category} by {metric} is '{grouped.index[0]}' with "
                f"{_fmt(float(grouped.iloc[0]))}."
            )
    if date_col:
        dates = pd.to_datetime(ds.df[date_col], errors="coerce").dropna()
        if not dates.empty:
            parts.append(
                f"Time coverage runs from {dates.min().date()} to {dates.max().date()}."
            )
    return " ".join(parts)
