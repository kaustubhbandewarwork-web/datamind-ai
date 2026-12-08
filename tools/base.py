"""Shared plumbing for agent tools."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

import pandas as pd

from config import SETTINGS
from core.data_processor import Dataset
from core.registry import DataRegistry


@dataclass
class ToolContext:
    """Everything a tool may need during a single agent turn."""

    registry: DataRegistry
    charts: list[dict[str, Any]] = field(default_factory=list)
    files: dict[str, dict[str, Any]] = field(default_factory=dict)

    def dataset(self, ref: str | None = None) -> Dataset:
        if ref:
            ds = self.registry.get(ref) or self.registry.find_by_name(ref)
            if ds:
                return ds
        ds = self.registry.active()
        if ds is None:
            raise ValueError("No dataset is loaded. Please upload a file first.")
        return ds


@dataclass
class ToolSpec:
    name: str
    description: str
    parameters: dict[str, Any]
    func: Callable[..., dict[str, Any]]
    needs_dataset: bool = True

    def to_openai(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }

    def execute(self, ctx: ToolContext, arguments: dict[str, Any]) -> dict[str, Any]:
        args = dict(arguments or {})
        if self.needs_dataset:
            dataset_ref = args.pop("dataset", None)
            ds = ctx.dataset(dataset_ref)
            return self.func(ctx, ds, **args)
        return self.func(ctx, **args)


def as_records(df: pd.DataFrame, limit: int = SETTINGS.agent_max_rows_returned) -> list[dict[str, Any]]:
    out = []
    for row in df.head(limit).astype(object).to_dict(orient="records"):
        cleaned = {}
        for key, value in row.items():
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                cleaned[str(key)] = round(float(value), 4) if isinstance(value, float) else int(value)
            else:
                cleaned[str(key)] = None if pd.isna(value) else str(value)
        out.append(cleaned)
    return out


def table_preview(ds: Dataset, n: int = 5) -> list[dict[str, Any]]:
    return as_records(ds.df, limit=n)
