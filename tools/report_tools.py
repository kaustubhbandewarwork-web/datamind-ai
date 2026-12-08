"""Report export tools."""
from __future__ import annotations

from typing import Any

from core.data_processor import Dataset
from core.insight_engine import generate_insights
from reports.report_generator import build_report
from tools.base import ToolContext, ToolSpec


def _export(ctx: ToolContext, ds: Dataset, format: str = "pdf") -> dict[str, Any]:
    fmt = (format or "pdf").lower()
    data, filename, mime = build_report(ds, fmt, generate_insights(ds))
    ctx.files[filename] = {"bytes": data, "mime": mime, "dataset": ds.name, "format": fmt}
    return {
        "dataset": ds.name,
        "format": fmt,
        "filename": filename,
        "size_kb": round(len(data) / 1024, 1),
        "download_ready": True,
        "calculation": "report built from verified analysis results",
    }


TOOLS = [
    ToolSpec(
        name="export_report",
        description="Build a downloadable report for the dataset. Formats: pdf (full report), excel (multi-sheet), csv (raw data).",
        parameters={
            "type": "object",
            "properties": {
                "dataset": {"type": "string", "description": "Optional dataset name or id."},
                "format": {"type": "string", "enum": ["pdf", "excel", "csv"]},
            },
            "required": ["format"],
        },
        func=_export,
    )
]
