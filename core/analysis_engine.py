"""
Deterministic analysis engine.

Every number that DataMind AI shows to a user is produced here (or by the
tool layer built on top of it) using pandas / NumPy.  The language model is
only ever allowed to *describe* these results - it never computes them.

Every public function returns a dict containing:

* ``value`` / ``rows`` - the verified result,
* ``calculation``    - a human readable description of the operation,
* ``columns_used``   - the exact columns involved.

That makes every insight traceable back to the uploaded data.
"""
from __future__ import annotations

import math
from typing import Any, Iterable

import numpy as np
import pandas as pd

from config import SETTINGS
from core.data_processor import Dataset

AGG_FUNCS = {
    "sum": "sum",
    "total": "sum",
    "mean": "mean",
    "average": "mean",
    "avg": "mean",
    "median": "median",
    "count": "count",
    "min": "min",
    "minimum": "min",
    "max": "max",
    "maximum": "max",
    "std": "std",
    "stddev": "std",
    "nunique": "nunique",
    "distinct": "nunique",
}

FREQ_LABELS = {
    "D": "day",
    "W": "week",
    "M": "month",
    "Q": "quarter",
    "Y": "year",
}


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def _clean_number(value: Any, digits: int = 4) -> Any:
    if value is None:
        return None
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        if math.isnan(value) or math.isinf(value):
            return None
        return round(float(value), digits)
    if isinstance(value, (pd.Timestamp,)):
        return value.isoformat()[:10]
    return value


def _records(df: pd.DataFrame, limit: int | None = None) -> list[dict[str, Any]]:
    limit = limit or SETTINGS.agent_max_rows_returned
    out = []
    for row in df.head(limit).astype(object).to_dict(orient="records"):
        out.append({str(k): _clean_number(v) for k, v in row.items()})
    return out


def _require_column(ds: Dataset, column: str) -> str:
    resolved = ds.find_column(column)
    if not resolved:
        raise ValueError(
            f"Column '{column}' was not found. Available columns: {', '.join(map(str, ds.df.columns))}"
        )
    return resolved


def _numeric_series(ds: Dataset, column: str) -> pd.Series:
    col = _require_column(ds, column)
    return pd.to_numeric(ds.df[col], errors="coerce")


def _resolve_agg(agg: str) -> str:
    key = (agg or "sum").strip().lower()
    if key not in AGG_FUNCS:
        raise ValueError(
            f"Unsupported aggregation '{agg}'. Use one of: {', '.join(sorted(set(AGG_FUNCS)))}"
        )
    return AGG_FUNCS[key]


def infer_freq(dates: pd.Series) -> str:
    """Pick a sensible time bucket from the observed date range."""
    span = (dates.max() - dates.min()).days if len(dates) else 0
    if span <= 62:
        return "D"
    if span <= 400:
        return "W"
    if span <= 1200:
        return "M"
    if span <= 5000:
        return "Q"
    return "Y"


# --------------------------------------------------------------------------- #
# statistics
# --------------------------------------------------------------------------- #
def calculate_statistics(ds: Dataset, column: str, agg: str = "sum") -> dict[str, Any]:
    col = _require_column(ds, column)
    series = pd.to_numeric(ds.df[col], errors="coerce")
    numeric = series.dropna()
    func = _resolve_agg(agg)

    value = None
    if func == "sum":
        value = numeric.sum()
    elif func == "mean":
        value = numeric.mean()
    elif func == "median":
        value = numeric.median()
    elif func == "count":
        value = numeric.count()
    elif func == "min":
        value = numeric.min()
    elif func == "max":
        value = numeric.max()
    elif func == "std":
        value = numeric.std()
    elif func == "nunique":
        value = series.nunique()

    total = numeric.sum()
    return {
        "column": col,
        "aggregation": func,
        "value": _clean_number(value),
        "count": int(numeric.count()),
        "total_of_column": _clean_number(total),
        "share_of_total_pct": round(float(value) / float(total) * 100, 2)
        if func != "nunique" and total not in (0, None) and pd.notna(total)
        else None,
        "calculation": f"{func.upper()}({col}) over {int(numeric.count()):,} non-null rows",
        "columns_used": [col],
    }


def numeric_summary(ds: Dataset, columns: list[str] | None = None) -> dict[str, Any]:
    cols = columns or ds.numeric_columns
    out = []
    for col in cols:
        series = pd.to_numeric(ds.df.get(col), errors="coerce").dropna()
        if series.empty:
            continue
        out.append(
            {
                "column": col,
                "count": int(series.count()),
                "mean": _clean_number(series.mean()),
                "median": _clean_number(series.median()),
                "mode": _clean_number(series.mode().iloc[0]) if not series.mode().empty else None,
                "min": _clean_number(series.min()),
                "q1": _clean_number(series.quantile(0.25)),
                "q3": _clean_number(series.quantile(0.75)),
                "max": _clean_number(series.max()),
                "std": _clean_number(series.std()),
                "sum": _clean_number(series.sum()),
            }
        )
    return {
        "columns": out,
        "calculation": "Descriptive statistics (count, mean, median, mode, quartiles, std, sum) per numeric column",
        "columns_used": cols,
    }


def value_counts(ds: Dataset, column: str, top_n: int = 10) -> dict[str, Any]:
    col = _require_column(ds, column)
    counts = ds.df[col].value_counts(dropna=False).head(top_n)
    total = int(ds.df[col].notna().sum())
    rows = [
        {
            "value": _clean_number(k),
            "count": int(v),
            "share_pct": round(int(v) / total * 100, 2) if total else None,
        }
        for k, v in counts.items()
    ]
    return {
        "column": col,
        "rows": rows,
        "distinct_values": int(ds.df[col].nunique(dropna=True)),
        "calculation": f"COUNT(*) grouped by {col}, sorted descending, top {top_n}",
        "columns_used": [col],
    }


def top_n(
    ds: Dataset,
    column: str,
    n: int = 10,
    by: str | None = None,
    ascending: bool = False,
    group_by: str | None = None,
    agg: str = "sum",
) -> dict[str, Any]:
    n = max(1, min(int(n or 10), 100))
    if group_by:
        col = _require_column(ds, group_by)
        metric = _require_column(ds, by or column)
        func = _resolve_agg(agg)
        grouped = pd.to_numeric(ds.df[metric], errors="coerce").groupby(ds.df[col]).agg(func)
        grouped = grouped.sort_values(ascending=ascending).head(n)
        rows = [
            {"value": _clean_number(k), "result": _clean_number(v)}
            for k, v in grouped.items()
        ]
        calc = f"{func.upper()}({metric}) grouped by {col}, sorted {'ascending' if ascending else 'descending'}, top {n}"
    else:
        col = _require_column(ds, column)
        frame = ds.df
        if by and by in ds.df.columns:
            frame = frame.assign(__metric=pd.to_numeric(ds.df[by], errors="coerce"))
            frame = frame.sort_values("__metric", ascending=ascending)
        else:
            frame = frame.sort_values(col, ascending=ascending)
        rows = _records(frame.drop(columns=[c for c in ["__metric"] if c in frame.columns]), limit=n)
        calc = f"Sorted records by {col}, {'ascending' if ascending else 'descending'}, top {n}"

    return {
        "rows": rows,
        "n": n,
        "calculation": calc,
        "columns_used": [c for c in {column, by, group_by} if c],
    }


# --------------------------------------------------------------------------- #
# grouping / filtering
# --------------------------------------------------------------------------- #
def group_and_aggregate(
    ds: Dataset,
    group_by: str,
    metric: str | None = None,
    agg: str = "sum",
    top_n: int | None = None,
    ascending: bool = False,
    extra_aggs: Iterable[str] | None = None,
) -> dict[str, Any]:
    group_col = _require_column(ds, group_by)
    func = _resolve_agg(agg)
    df = ds.df

    if metric:
        metric_col = _require_column(ds, metric)
        numeric = pd.to_numeric(df[metric_col], errors="coerce")
        grouped = numeric.groupby(df[group_col], dropna=False).agg(func)
        aggs = {func: func}
        for extra in extra_aggs or []:
            extra_func = _resolve_agg(extra)
            if extra_func != func:
                aggs[f"{metric_col}_{extra_func}"] = extra_func
        if len(aggs) > 1:
            grouped = df.assign(__metric=numeric).groupby(group_col, dropna=False)["__metric"].agg(list(aggs.values()))
            grouped.columns = list(aggs.keys())
        else:
            grouped = grouped.rename(func)
        frame = grouped.reset_index()
        value_col = func if func in frame.columns else frame.columns[-1]
        frame = frame.sort_values(value_col, ascending=ascending)
        total = pd.to_numeric(frame[value_col], errors="coerce").sum()
        frame["share_pct"] = (
            pd.to_numeric(frame[value_col], errors="coerce") / total * 100 if total else None
        )
        calc = f"{func.upper()}({metric_col}) grouped by {group_col}, sorted by result"
        columns_used = [group_col, metric_col]
    else:
        frame = (
            df.groupby(group_col, dropna=False)
            .size()
            .reset_index(name="record_count")
            .sort_values("record_count", ascending=ascending)
        )
        calc = f"COUNT(*) grouped by {group_col}"
        columns_used = [group_col]

    if top_n:
        frame = frame.head(int(top_n))

    numeric_cols = [c for c in frame.columns if c != group_col]
    for c in numeric_cols:
        frame[c] = pd.to_numeric(frame[c], errors="coerce").round(4)

    return {
        "group_by": group_col,
        "metric": metric,
        "aggregation": func,
        "rows": _records(frame, limit=SETTINGS.agent_max_rows_returned),
        "groups": int(len(frame)),
        "calculation": calc,
        "columns_used": columns_used,
    }


def compare_categories(
    ds: Dataset,
    category_column: str,
    metric: str | None = None,
    categories: list[str] | None = None,
    agg: str = "sum",
) -> dict[str, Any]:
    col = _require_column(ds, category_column)
    func = _resolve_agg(agg)
    frame = ds.df
    if categories:
        wanted = {str(c).strip().lower() for c in categories}
        mask = frame[col].astype("string").str.strip().str.lower().isin(wanted)
        frame = frame[mask]
        if frame.empty:
            raise ValueError(f"None of {categories} matched values in '{col}'.")
    if metric:
        metric_col = _require_column(ds, metric)
        grouped = pd.to_numeric(frame[metric_col], errors="coerce").groupby(frame[col]).agg(func)
        rows = [
            {"category": _clean_number(k), "result": _clean_number(v)}
            for k, v in grouped.sort_values(ascending=False).items()
        ]
        calc = f"{func.upper()}({metric_col}) for each value of {col}"
        columns_used = [col, metric_col]
    else:
        counts = frame[col].value_counts()
        rows = [{"category": _clean_number(k), "result": int(v)} for k, v in counts.items()]
        calc = f"COUNT(*) for each value of {col}"
        columns_used = [col]

    if len(rows) >= 2:
        values = [r["result"] for r in rows if isinstance(r["result"], (int, float))]
        if len(values) >= 2:
            best, worst = max(values), min(values)
            ratio = round(best / worst, 2) if worst else None
        else:
            ratio = None
    else:
        ratio = None

    return {
        "rows": rows,
        "best": rows[0] if rows else None,
        "worst": rows[-1] if rows else None,
        "best_to_worst_ratio": ratio,
        "calculation": calc,
        "columns_used": columns_used,
    }


def filter_records(
    ds: Dataset,
    column: str,
    operator: str,
    value: Any = None,
    value2: Any = None,
    limit: int = 20,
) -> dict[str, Any]:
    col = _require_column(ds, column)
    series = ds.df[col]
    series_num = pd.to_numeric(series, errors="coerce")
    op = (operator or "==").strip().lower()

    mask: pd.Series
    if op in {">", ">=", "<", "<=", "==", "!="}:
        is_numeric_col = pd.api.types.is_numeric_dtype(series) or series_num.notna().sum() > 0.8 * series.notna().sum()
        if is_numeric_col:
            try:
                threshold = float(value)
            except (TypeError, ValueError):
                raise ValueError(f"'{value}' is not a valid number for column '{col}'.") from None
            ops = {
                ">": series_num > threshold,
                ">=": series_num >= threshold,
                "<": series_num < threshold,
                "<=": series_num <= threshold,
                "==": series_num == threshold,
                "!=": series_num != threshold,
            }
            mask = ops[op]
            calc = f"{col} {op} {threshold}"
        else:
            text = str(value).strip().lower()
            if op == "==":
                mask = series.astype("string").str.strip().str.lower() == text
            elif op == "!=":
                mask = series.astype("string").str.strip().str.lower() != text
            else:
                raise ValueError(f"Operator '{op}' only works on numeric columns; '{col}' is text.")
            calc = f"{col} {op} '{value}'"
    elif op in {"contains", "like"}:
        mask = series.astype("string").str.contains(str(value), case=False, na=False, regex=False)
        calc = f"{col} contains '{value}'"
    elif op == "between":
        low, high = float(value), float(value2)
        mask = series_num.between(low, high)
        calc = f"{low} <= {col} <= {high}"
    elif op in {"isnull", "is_null", "empty"}:
        mask = series.isna()
        calc = f"{col} IS NULL"
    elif op in {"notnull", "not_null", "filled"}:
        mask = series.notna()
        calc = f"{col} IS NOT NULL"
    else:
        raise ValueError(f"Unsupported operator '{operator}'.")

    matched = ds.df[mask]
    result = {
        "matches": int(len(matched)),
        "total_rows": int(len(ds.df)),
        "match_pct": round(len(matched) / len(ds.df) * 100, 2) if len(ds.df) else 0.0,
        "rows": _records(matched, limit=limit),
        "calculation": calc,
        "columns_used": [col],
    }
    if col in ds.numeric_columns and len(matched):
        metric = pd.to_numeric(matched[col], errors="coerce")
        result["matched_sum"] = _clean_number(metric.sum())
        result["matched_mean"] = _clean_number(metric.mean())
    return result


# --------------------------------------------------------------------------- #
# time series
# --------------------------------------------------------------------------- #
def analyse_time_series(
    ds: Dataset,
    date_column: str,
    metric: str | None = None,
    agg: str = "sum",
    freq: str | None = None,
) -> dict[str, Any]:
    date_col = _require_column(ds, date_column)
    if date_col not in ds.datetime_columns:
        converted = pd.to_datetime(ds.df[date_col], errors="coerce")
        if converted.notna().sum() < 0.5 * ds.df[date_col].notna().sum():
            raise ValueError(
                f"'{date_col}' does not look like a date column. "
                f"Date columns available: {', '.join(ds.datetime_columns) or 'none'}"
            )
        dates = converted
    else:
        dates = pd.to_datetime(ds.df[date_col], errors="coerce")

    valid_mask = dates.notna()
    dates = dates[valid_mask]
    if dates.empty:
        raise ValueError(f"No valid dates found in '{date_col}'.")

    freq = (freq or infer_freq(dates)).upper()[:1]
    if freq not in FREQ_LABELS:
        freq = "M"
    func = _resolve_agg(agg)

    if metric:
        metric_col = _require_column(ds, metric)
        values = pd.to_numeric(ds.df.loc[valid_mask, metric_col], errors="coerce")
        series = values.groupby(dates.dt.to_period(freq)).agg(func)
        calc = f"{func.upper()}({metric_col}) per {FREQ_LABELS[freq]} of {date_col}"
        columns_used = [date_col, metric_col]
    else:
        series = dates.groupby(dates.dt.to_period(freq)).size()
        calc = f"COUNT(*) per {FREQ_LABELS[freq]} of {date_col}"
        columns_used = [date_col]

    series = series.sort_index()
    rows = [
        {"period": str(period), "value": _clean_number(v)}
        for period, v in series.items()
    ]

    growth = None
    if len(rows) >= 2:
        first = rows[0]["value"]
        last = rows[-1]["value"]
        if first not in (None, 0) and isinstance(first, (int, float)) and isinstance(last, (int, float)):
            growth = round((last - first) / abs(first) * 100, 2)

    peak = max(rows, key=lambda r: r["value"] if isinstance(r["value"], (int, float)) else -math.inf) if rows else None
    trough = min(rows, key=lambda r: r["value"] if isinstance(r["value"], (int, float)) else math.inf) if rows else None

    return {
        "rows": rows,
        "freq": FREQ_LABELS[freq],
        "growth_pct": growth,
        "peak": peak,
        "trough": trough,
        "periods": len(rows),
        "calculation": calc,
        "columns_used": columns_used,
    }


# --------------------------------------------------------------------------- #
# correlations & distributions
# --------------------------------------------------------------------------- #
def calculate_correlations(
    ds: Dataset,
    columns: list[str] | None = None,
    method: str = "pearson",
    top_n: int = 8,
) -> dict[str, Any]:
    cols = columns or ds.numeric_columns
    cols = [c for c in cols if c in ds.df.columns][: SETTINGS.max_numeric_columns_for_correlation]
    if len(cols) < 2:
        raise ValueError("At least two numeric columns are needed for correlation analysis.")

    frame = ds.df[cols].apply(pd.to_numeric, errors="coerce")
    corr = frame.corr(method=method if method in {"pearson", "spearman", "kendall"} else "pearson")

    pairs = []
    for i, a in enumerate(cols):
        for b in cols[i + 1 :]:
            value = corr.loc[a, b]
            if pd.isna(value):
                continue
            pairs.append({"column_a": a, "column_b": b, "correlation": round(float(value), 3)})
    pairs.sort(key=lambda p: abs(p["correlation"]), reverse=True)

    matrix = {
        "columns": cols,
        "values": [
            [None if pd.isna(v) else round(float(v), 3) for v in corr.loc[row].tolist()]
            for row in cols
        ],
    }

    return {
        "method": method,
        "pairs": pairs[:top_n],
        "matrix": matrix,
        "calculation": f"{method} correlation matrix across {len(cols)} numeric columns",
        "columns_used": cols,
    }


def distribution(ds: Dataset, column: str, bins: int = 10) -> dict[str, Any]:
    col = _require_column(ds, column)
    series = pd.to_numeric(ds.df[col], errors="coerce").dropna()
    if series.empty:
        raise ValueError(f"Column '{col}' has no numeric values.")
    bins = max(2, min(int(bins or 10), 50))
    counts, edges = np.histogram(series.to_numpy(dtype=float), bins=bins)
    rows = [
        {
            "bin_start": round(float(edges[i]), 4),
            "bin_end": round(float(edges[i + 1]), 4),
            "count": int(counts[i]),
        }
        for i in range(len(counts))
    ]
    return {
        "column": col,
        "rows": rows,
        "calculation": f"Histogram of {col} with {bins} equal-width bins",
        "columns_used": [col],
    }


def crosstab(ds: Dataset, row_column: str, column_column: str, metric: str | None = None, agg: str = "sum") -> dict[str, Any]:
    row_col = _require_column(ds, row_column)
    col_col = _require_column(ds, column_column)
    if metric:
        metric_col = _require_column(ds, metric)
        table = pd.pivot_table(
            ds.df.assign(__m=pd.to_numeric(ds.df[metric_col], errors="coerce")),
            index=row_col,
            columns=col_col,
            values="__m",
            aggfunc=_resolve_agg(agg),
        )
        calc = f"{_resolve_agg(agg).upper()}({metric_col}) pivot {row_col} x {col_col}"
    else:
        table = pd.crosstab(ds.df[row_col], ds.df[col_col])
        calc = f"COUNT pivot {row_col} x {col_col}"

    table = table.head(20)
    return {
        "index": row_col,
        "columns": [str(c) for c in table.columns][:20],
        "rows": [
            {"__group": str(idx), **{str(k): _clean_number(v) for k, v in row.items()}}
            for idx, row in table.iterrows()
        ],
        "calculation": calc,
        "columns_used": [c for c in {row_col, col_col, metric} if c],
    }
