"""In-memory registry of datasets for the current session."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from core.data_processor import Dataset, build_dataset


@dataclass
class DataRegistry:
    """Holds every dataset the user has uploaded in this session."""

    _items: dict[str, Dataset] = field(default_factory=dict)
    active_id: str | None = None

    # ---- basic CRUD ------------------------------------------------------
    def add(self, ds: Dataset) -> Dataset:
        self._items[ds.id] = ds
        if self.active_id is None:
            self.active_id = ds.id
        return ds

    def get(self, dataset_id: str | None) -> Dataset | None:
        if not dataset_id:
            return None
        return self._items.get(dataset_id)

    def all(self) -> list[Dataset]:
        return list(self._items.values())

    def tables(self) -> list[Dataset]:
        return [d for d in self._items.values() if d.df is not None and not d.df.empty]

    def active(self) -> Dataset | None:
        if self.active_id and self.active_id in self._items:
            return self._items[self.active_id]
        items = self.tables()
        return items[0] if items else None

    def set_active(self, dataset_id: str) -> bool:
        if dataset_id in self._items:
            self.active_id = dataset_id
            return True
        return False

    def remove(self, dataset_id: str) -> bool:
        if dataset_id not in self._items:
            return False
        del self._items[dataset_id]
        if self.active_id == dataset_id:
            items = self.tables()
            self.active_id = items[0].id if items else None
        return True

    def clear(self) -> None:
        self._items.clear()
        self.active_id = None

    def find_by_name(self, needle: str) -> Dataset | None:
        needle = (needle or "").strip().lower()
        for ds in self._items.values():
            if needle and (needle in ds.name.lower() or needle in ds.filename.lower()):
                return ds
        return None

    def __len__(self) -> int:
        return len(self._items)


# --------------------------------------------------------------------------- #
# cross-dataset helpers
# --------------------------------------------------------------------------- #
def join_datasets(
    left: Dataset,
    right: Dataset,
    left_on: str,
    right_on: str,
    how: str = "inner",
    suffixes: tuple[str, str] = ("", "_right"),
) -> Dataset:
    """Join two datasets on explicit, user-chosen columns."""
    for label, ds, col in (("left", left, left_on), ("right", right, right_on)):
        if col not in ds.df.columns:
            raise ValueError(f"Column '{col}' does not exist in the {label} dataset '{ds.name}'.")
    how = how if how in {"inner", "left", "right", "outer"} else "inner"

    # Warn (not silently fix) about many-to-many joins.
    left_unique = left.df[left_on].nunique(dropna=True)
    right_unique = right.df[right_on].nunique(dropna=True)
    warnings = [f"Join type: {how} on {left.name}.{left_on} = {right.name}.{right_on}."]
    if left_unique < len(left.df) and right_unique < len(right.df):
        warnings.append(
            "Join key is not unique on both sides - rows may multiply (many-to-many join)."
        )

    merged = left.df.merge(
        right.df,
        left_on=left_on,
        right_on=right_on,
        how=how,
        suffixes=suffixes,
    )
    return build_dataset(
        merged,
        name=f"{left.name} + {right.name}",
        filename=f"{left.filename} + {right.filename}",
        warnings=warnings,
    )


def compare_datasets(
    a: Dataset,
    b: Dataset,
    column: str,
    metric: str | None = None,
    agg: str = "sum",
) -> dict[str, Any]:
    """Compare the same metric across two datasets."""
    if column not in a.df.columns or column not in b.df.columns:
        raise ValueError(
            f"Column '{column}' must exist in both datasets. "
            f"'{a.name}' has: {', '.join(map(str, a.df.columns))}"
        )

    def _agg(ds: Dataset) -> pd.Series:
        if metric and metric in ds.df.columns:
            return pd.to_numeric(ds.df[metric], errors="coerce").groupby(ds.df[column]).agg(agg)
        return ds.df[column].value_counts()

    series_a = _agg(a).rename("a")
    series_b = _agg(b).rename("b")
    frame = pd.concat([series_a, series_b], axis=1).fillna(0)
    frame["difference"] = (frame["a"] - frame["b"]).round(4)

    return {
        "rows": [
            {
                "value": str(idx),
                f"{a.name}": round(float(row["a"]), 4),
                f"{b.name}": round(float(row["b"]), 4),
                "difference": round(float(row["difference"]), 4),
            }
            for idx, row in frame.head(30).iterrows()
        ],
        "calculation": f"{agg.upper()}({metric or 'record count'}) by {column} in both datasets",
    }
