"""
Type inference, cleaning and profiling of tabular datasets.

The original uploaded bytes are never mutated - a working copy of the
DataFrame is produced here and every automatic conversion is recorded so the
UI (and the reports) can show exactly what changed.
"""
from __future__ import annotations

import math
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd

from config import SETTINGS

NUMERIC_HINTS = {"int", "float", "int64", "float64", "Int64", "Float64", "decimal", "number"}
CURRENCY_CHARS = "₹$€£¥"


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def _as_str_series(series: pd.Series) -> pd.Series:
    return series.astype("string").str.strip()


def _mostly(series: pd.Series, predicate, threshold: float = 0.95) -> bool:
    values = series.dropna()
    if values.empty:
        return False
    hits = sum(1 for v in values.head(500) if predicate(v))
    return hits / min(len(values), 500) >= threshold


def _numeric_like(values: pd.Series) -> bool:
    sample = _as_str_series(values).dropna()
    if sample.empty:
        return False
    # Don't destroy identifiers such as 00123 or 000456.
    leading_zero = sample.str.match(r"^[-+]?0\d+$").mean()
    if leading_zero and leading_zero > 0.2:
        return False
    cleaned = (
        sample.str.replace("\u00a0", "", regex=False)
        .str.replace(",", "", regex=False)
        .str.replace(" ", "", regex=False)
        .str.replace(rf"[{CURRENCY_CHARS}]", "", regex=True)
        .str.replace("%", "", regex=False)
    )
    cleaned = cleaned.str.replace(r"^\((.*)\)$", r"-\1", regex=True)
    converted = pd.to_numeric(cleaned, errors="coerce")
    return float(converted.notna().mean()) >= 0.95


def _datetime_like(values: pd.Series) -> bool:
    sample = _as_str_series(values).dropna()
    if sample.empty:
        return False
    if sample.str.fullmatch(r"\d{1,4}").mean() > 0.5:
        return False
    if sample.str.len().median() < 6:
        return False
    try:
        converted = pd.to_datetime(sample, errors="coerce", format="mixed")
    except (TypeError, ValueError):
        try:
            converted = pd.to_datetime(sample, errors="coerce")
        except Exception:  # noqa: BLE001
            return False
    return float(converted.notna().mean()) >= 0.9


def to_numeric_series(series: pd.Series) -> pd.Series:
    cleaned = (
        _as_str_series(series)
        .str.replace("\u00a0", "", regex=False)
        .str.replace(",", "", regex=False)
        .str.replace(" ", "", regex=False)
        .str.replace(rf"[{CURRENCY_CHARS}]", "", regex=True)
        .str.replace("%", "", regex=False)
    )
    cleaned = cleaned.str.replace(r"^\((.*)\)$", r"-\1", regex=True)
    return pd.to_numeric(cleaned, errors="coerce")


# --------------------------------------------------------------------------- #
# column profiling
# --------------------------------------------------------------------------- #
@dataclass
class ColumnProfile:
    name: str
    kind: str  # numeric | datetime | categorical | boolean | text
    pandas_dtype: str
    non_null: int
    missing: int
    missing_pct: float
    unique: int
    sample_values: list[Any] = field(default_factory=list)
    stats: dict[str, Any] = field(default_factory=dict)

    @property
    def is_numeric(self) -> bool:
        return self.kind == "numeric"

    @property
    def is_datetime(self) -> bool:
        return self.kind == "datetime"

    @property
    def is_categorical(self) -> bool:
        return self.kind in {"categorical", "boolean"}


def _safe_scalar(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        if math.isnan(value) or math.isinf(value):
            return None
        return float(value)
    if isinstance(value, (pd.Timestamp, datetime)):
        return value.isoformat()
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    return value


def profile_column(series: pd.Series, name: str) -> ColumnProfile:
    total = int(len(series))
    non_null = int(series.notna().sum())
    missing = total - non_null
    missing_pct = round((missing / total * 100) if total else 0.0, 2)
    unique = int(series.nunique(dropna=True))

    dtype = str(series.dtype)

    if pd.api.types.is_bool_dtype(series):
        kind = "boolean"
    elif pd.api.types.is_numeric_dtype(series):
        kind = "numeric"
    elif pd.api.types.is_datetime64_any_dtype(series):
        kind = "datetime"
    else:
        try:
            ratio = unique / non_null if non_null else 0
        except ZeroDivisionError:
            ratio = 0
        kind = "categorical" if (unique <= 50 or ratio <= 0.5) else "text"

    samples: list[Any] = []
    if non_null:
        raw = series.dropna().astype(object).head(5).tolist()
        samples = [_safe_scalar(v) for v in raw]

    stats: dict[str, Any] = {}
    if kind == "numeric" and non_null:
        clean = series.dropna().astype(float)
        desc = clean.describe()
        stats = {
            "count": int(desc.get("count", 0)),
            "mean": round(float(desc.get("mean", 0)), 4),
            "std": round(float(desc.get("std", 0) or 0), 4),
            "min": _safe_scalar(desc.get("min")),
            "q1": _safe_scalar(desc.get("25%")),
            "median": _safe_scalar(desc.get("50%")),
            "q3": _safe_scalar(desc.get("75%")),
            "max": _safe_scalar(desc.get("max")),
            "sum": round(float(clean.sum()), 4),
            "zeros": int((clean == 0).sum()),
            "negatives": int((clean < 0).sum()),
        }
    elif kind == "datetime" and non_null:
        dates = pd.to_datetime(series.dropna(), errors="coerce").dropna()
        if len(dates):
            stats = {
                "min": dates.min().isoformat(),
                "max": dates.max().isoformat(),
                "range_days": int((dates.max() - dates.min()).days),
            }
    elif kind in {"categorical", "boolean"} and non_null:
        counts = series.dropna().value_counts().head(5)
        stats = {
            "top_values": [{"value": _safe_scalar(k), "count": int(v)} for k, v in counts.items()],
            "cardinality": unique,
        }

    return ColumnProfile(
        name=name,
        kind=kind,
        pandas_dtype=dtype,
        non_null=non_null,
        missing=missing,
        missing_pct=missing_pct,
        unique=unique,
        sample_values=samples,
        stats=stats,
    )


# --------------------------------------------------------------------------- #
# dataset
# --------------------------------------------------------------------------- #
@dataclass
class Dataset:
    id: str
    name: str
    filename: str
    df: pd.DataFrame
    sheet: str | None = None
    source_kind: str = "table"
    conversions: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    _profiles: list[ColumnProfile] | None = field(default=None, repr=False)
    document_text: str | None = None
    truncated: bool = False

    # ---- basic accessors -------------------------------------------------
    @property
    def rows(self) -> int:
        return int(self.df.shape[0])

    @property
    def columns(self) -> int:
        return int(self.df.shape[1])

    @property
    def memory_kb(self) -> float:
        try:
            return round(float(self.df.memory_usage(deep=True).sum()) / 1024, 1)
        except Exception:  # noqa: BLE001
            return 0.0

    @property
    def profiles(self) -> list[ColumnProfile]:
        if self._profiles is None:
            self._profiles = [profile_column(self.df[c], c) for c in self.df.columns]
        return self._profiles

    @property
    def numeric_columns(self) -> list[str]:
        return [p.name for p in self.profiles if p.kind == "numeric"]

    @property
    def datetime_columns(self) -> list[str]:
        return [p.name for p in self.profiles if p.kind == "datetime"]

    @property
    def categorical_columns(self) -> list[str]:
        return [p.name for p in self.profiles if p.kind in {"categorical", "boolean"}]

    @property
    def text_columns(self) -> list[str]:
        return [p.name for p in self.profiles if p.kind == "text"]

    def column(self, name: str) -> ColumnProfile | None:
        for p in self.profiles:
            if p.name == name:
                return p
        return None

    def find_column(self, needle: str) -> str | None:
        """Case/spacing insensitive column lookup."""
        if not needle:
            return None
        target = needle.strip().lower()
        for c in self.df.columns:
            if c.lower() == target:
                return c
        for c in self.df.columns:
            if target in c.lower() or c.lower() in target:
                return c
        return None

    def head(self, n: int | None = None) -> pd.DataFrame:
        return self.df.head(n or SETTINGS.preview_rows)


def _auto_convert(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Convert obvious numeric/date columns stored as text."""
    conversions: list[str] = []
    for col in df.columns:
        series = df[col]
        if pd.api.types.is_numeric_dtype(series) or pd.api.types.is_datetime64_any_dtype(series):
            continue
        if str(series.dtype) not in {"str", "string"} and not pd.api.types.is_object_dtype(series):
            continue
        if series.notna().sum() == 0:
            continue

        if _numeric_like(series):
            converted = to_numeric_series(series)
            if converted.notna().sum() == series.notna().sum():
                df[col] = converted
                conversions.append(f"'{col}' converted from text to number.")
            continue

        if _datetime_like(series):
            try:
                converted = pd.to_datetime(series, errors="coerce", format="mixed")
            except (TypeError, ValueError):
                converted = pd.to_datetime(series, errors="coerce")
            if converted.notna().sum() >= 0.9 * series.notna().sum():
                df[col] = converted
                conversions.append(f"'{col}' converted from text to date.")
    return df, conversions


def build_dataset(
    df: pd.DataFrame,
    name: str,
    filename: str,
    sheet: str | None = None,
    warnings: list[str] | None = None,
    source_kind: str = "table",
    document_text: str | None = None,
    autoconvert: bool = True,
    truncated: bool = False,
) -> Dataset:
    working = df.copy()
    conversions: list[str] = []
    if autoconvert and not working.empty:
        working, conversions = _auto_convert(working)

    return Dataset(
        id=f"ds_{uuid.uuid4().hex[:10]}",
        name=name,
        filename=filename,
        df=working,
        sheet=sheet,
        source_kind=source_kind,
        conversions=conversions,
        warnings=list(warnings or []),
        document_text=document_text,
        truncated=truncated,
    )


# --------------------------------------------------------------------------- #
# quality checks
# --------------------------------------------------------------------------- #
def missing_report(ds: Dataset) -> dict[str, Any]:
    df = ds.df
    rows = int(len(df))
    per_col = []
    for col in df.columns:
        missing = int(df[col].isna().sum())
        per_col.append(
            {
                "column": col,
                "missing": missing,
                "missing_pct": round(missing / rows * 100, 2) if rows else 0.0,
            }
        )
    per_col.sort(key=lambda x: x["missing"], reverse=True)
    total_cells = rows * max(1, df.shape[1])
    total_missing = int(df.isna().sum().sum())
    return {
        "rows": rows,
        "total_cells": total_cells,
        "total_missing": total_missing,
        "missing_pct": round(total_missing / total_cells * 100, 2) if total_cells else 0.0,
        "columns": per_col,
        "columns_with_missing": sum(1 for c in per_col if c["missing"] > 0),
    }


def duplicate_report(ds: Dataset) -> dict[str, Any]:
    df = ds.df
    dup_mask = df.duplicated(keep="first")
    dup_count = int(dup_mask.sum())
    return {
        "duplicate_rows": dup_count,
        "duplicate_pct": round(dup_count / len(df) * 100, 2) if len(df) else 0.0,
        "sample": df[dup_mask].head(10).astype(object).to_dict(orient="records"),
    }


def outlier_report(ds: Dataset, column: str | None = None) -> dict[str, Any]:
    columns = [column] if column else ds.numeric_columns
    results = []
    for col in columns:
        if col not in ds.df.columns:
            continue
        series = pd.to_numeric(ds.df[col], errors="coerce").dropna()
        if len(series) < 8:
            continue
        q1, q3 = series.quantile(0.25), series.quantile(0.75)
        iqr = q3 - q1
        if iqr == 0:
            continue
        low, high = q1 - SETTINGS.outlier_iqr_multiplier * iqr, q3 + SETTINGS.outlier_iqr_multiplier * iqr
        mask = (series < low) | (series > high)
        count = int(mask.sum())
        if count == 0:
            continue
        std = float(series.std())
        z_max = 0.0
        if std and not math.isnan(std):
            z = ((series - series.mean()).abs() / std).max()
            z_max = round(float(z), 2)
        results.append(
            {
                "column": col,
                "outliers": count,
                "outlier_pct": round(count / len(series) * 100, 2),
                "lower_bound": round(float(low), 4),
                "upper_bound": round(float(high), 4),
                "max_z_score": z_max,
                "method": f"IQR x{SETTINGS.outlier_iqr_multiplier}",
            }
        )
    return {"columns_checked": len(columns), "results": results}


def quality_report(ds: Dataset) -> dict[str, Any]:
    missing = missing_report(ds)
    duplicates = duplicate_report(ds)
    outliers = outlier_report(ds)

    constant_cols = [c for c in ds.df.columns if ds.df[c].nunique(dropna=True) <= 1]
    empty_cols = [c for c in ds.df.columns if ds.df[c].isna().all()]

    issues: list[dict[str, Any]] = []
    if missing["total_missing"]:
        issues.append(
            {
                "severity": "medium" if missing["missing_pct"] < 20 else "high",
                "issue": "Missing values",
                "detail": f"{missing['total_missing']:,} empty cells ({missing['missing_pct']}%) in "
                f"{missing['columns_with_missing']} column(s).",
            }
        )
    if duplicates["duplicate_rows"]:
        issues.append(
            {
                "severity": "medium",
                "issue": "Duplicate rows",
                "detail": f"{duplicates['duplicate_rows']:,} duplicate rows ({duplicates['duplicate_pct']}%).",
            }
        )
    if outliers["results"]:
        total_out = sum(r["outliers"] for r in outliers["results"])
        issues.append(
            {
                "severity": "low",
                "issue": "Outliers",
                "detail": f"{total_out:,} potential outliers in {len(outliers['results'])} numeric column(s).",
            }
        )
    if constant_cols:
        issues.append(
            {
                "severity": "low",
                "issue": "Constant columns",
                "detail": f"Columns with a single value: {', '.join(constant_cols[:8])}.",
            }
        )
    if empty_cols:
        issues.append(
            {
                "severity": "high",
                "issue": "Empty columns",
                "detail": f"Completely empty columns: {', '.join(empty_cols[:8])}.",
            }
        )

    score = 100.0
    score -= min(40.0, missing["missing_pct"] * 1.5)
    score -= min(25.0, duplicates["duplicate_pct"] * 1.5)
    if outliers["results"]:
        out_pct = sum(r["outlier_pct"] for r in outliers["results"]) / max(1, len(outliers["results"]))
        score -= min(10.0, out_pct)
    if constant_cols:
        score -= min(10.0, len(constant_cols) * 2)
    if empty_cols:
        score -= 15.0
    score = max(0.0, round(score, 1))

    return {
        "score": score,
        "missing": missing,
        "duplicates": duplicates,
        "outliers": outliers,
        "constant_columns": constant_cols,
        "empty_columns": empty_cols,
        "issues": issues,
    }


def dataset_overview(ds: Dataset) -> dict[str, Any]:
    return {
        "name": ds.name,
        "filename": ds.filename,
        "sheet": ds.sheet,
        "rows": ds.rows,
        "columns": ds.columns,
        "memory_kb": ds.memory_kb,
        "numeric_columns": ds.numeric_columns,
        "datetime_columns": ds.datetime_columns,
        "categorical_columns": ds.categorical_columns,
        "text_columns": ds.text_columns,
        "column_profiles": [p.__dict__ for p in ds.profiles],
        "conversions": ds.conversions,
        "warnings": ds.warnings,
    }


def smart_sample(df: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    if df.empty:
        return df
    if len(df) <= n:
        return df
    step = max(1, len(df) // n)
    return df.iloc[::step].head(n)
