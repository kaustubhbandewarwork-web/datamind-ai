"""
Professional report generation.

Supported formats
-----------------
* PDF   - executive summary, overview, quality, statistics, insights, charts,
          limitations (ReportLab + matplotlib images)
* Excel - formatted multi-sheet workbook (summary / data / statistics /
          insights / quality)
* CSV   - cleaned dataset as UTF-8 with BOM so Excel opens it correctly
"""
from __future__ import annotations

import io
import math
import re
from datetime import datetime
from typing import Any, Iterable

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from config import SETTINGS
from core.data_processor import Dataset, missing_report, outlier_report, quality_report
from core.insight_engine import (
    generate_insights,
    pick_date_column,
    pick_primary_category,
    pick_primary_metric,
    summarize_dataset,
)

try:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import (
        Image as RLImage,
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    REPORTLAB_AVAILABLE = True
except Exception:  # pragma: no cover
    REPORTLAB_AVAILABLE = False

BRAND = "#4f46e5"
BRAND_DARK = "#312e81"
LIGHT_BG = "#f1f5f9"


def _safe_name(text: str) -> str:
    cleaned = re.sub(r"[^\w\-. ]+", "_", str(text))
    cleaned = re.sub(r"[\s_]+", "_", cleaned).strip("._-")
    return cleaned[:60] or "dataset"


def report_filename(ds: Dataset, ext: str) -> str:
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    return f"datamind_{_safe_name(ds.name)}_{stamp}.{ext}"


# --------------------------------------------------------------------------- #
# chart images for the PDF
# --------------------------------------------------------------------------- #
def _bar_image(ds: Dataset, metric: str, category: str) -> bytes | None:
    try:
        series = (
            pd.to_numeric(ds.df[metric], errors="coerce")
            .groupby(ds.df[category], dropna=True)
            .sum()
            .sort_values(ascending=False)
            .head(8)
        )
        if series.empty:
            return None
        fig, ax = plt.subplots(figsize=(7, 3.2), dpi=150)
        bars = ax.bar([str(i) for i in series.index], series.values, color=BRAND, alpha=0.85)
        ax.set_title(f"{metric.title()} by {category}", fontsize=10, color="#111827", loc="left")
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(labelsize=7, colors="#4b5563")
        ax.set_ylabel(metric, fontsize=7, color="#4b5563")
        for rect, value in zip(bars, series.values):
            ax.annotate(
                f"{value:,.0f}",
                xy=(rect.get_x() + rect.get_width() / 2, rect.get_height()),
                xytext=(0, 2), textcoords="offset points",
                ha="center", fontsize=6, color="#374151",
            )
        fig.tight_layout()
        buffer = io.BytesIO()
        fig.savefig(buffer, format="png", bbox_inches="tight")
        plt.close(fig)
        return buffer.getvalue()
    except Exception:  # noqa: BLE001
        return None


def _line_image(ds: Dataset, date_col: str, metric: str | None) -> bytes | None:
    try:
        dates = pd.to_datetime(ds.df[date_col], errors="coerce")
        mask = dates.notna()
        if mask.sum() < 3:
            return None
        span = (dates.max() - dates.min()).days
        freq = "D" if span <= 62 else "W" if span <= 400 else "M" if span <= 1200 else "Q"
        if metric:
            values = pd.to_numeric(ds.df.loc[mask, metric], errors="coerce")
            series = values.groupby(dates[mask].dt.to_period(freq)).sum()
            label = metric
        else:
            series = dates[mask].groupby(dates[mask].dt.to_period(freq)).size()
            label = "records"
        series = series.sort_index()
        if len(series) < 2:
            return None
        fig, ax = plt.subplots(figsize=(7, 3.0), dpi=150)
        ax.plot([str(i) for i in series.index], series.values, marker="o", color=BRAND, linewidth=2, markersize=3)
        ax.fill_between(range(len(series)), series.values, alpha=0.12, color=BRAND)
        ax.set_title(f"{label.title()} over time", fontsize=10, color="#111827", loc="left")
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(labelsize=7, colors="#4b5563")
        if len(series) > 12:
            step = max(1, len(series) // 10)
            ax.set_xticks(range(0, len(series), step))
            ax.set_xticklabels([str(p) for p in series.index[::step]], rotation=0)
        fig.tight_layout()
        buffer = io.BytesIO()
        fig.savefig(buffer, format="png", bbox_inches="tight")
        plt.close(fig)
        return buffer.getvalue()
    except Exception:  # noqa: BLE001
        return None


# --------------------------------------------------------------------------- #
# PDF
# --------------------------------------------------------------------------- #
def build_pdf_report(ds: Dataset, insights: list[dict[str, Any]] | None = None) -> bytes:
    if not REPORTLAB_AVAILABLE:
        raise RuntimeError("PDF export requires 'reportlab'. Install: pip install reportlab")

    insights = insights if insights is not None else generate_insights(ds)
    quality = quality_report(ds)
    missing = missing_report(ds)
    stats_rows = []
    for col in ds.numeric_columns[:12]:
        series = pd.to_numeric(ds.df[col], errors="coerce").dropna()
        if series.empty:
            continue
        stats_rows.append(
            [
                col,
                f"{int(series.count()):,}",
                f"{series.mean():,.2f}",
                f"{series.median():,.2f}",
                f"{series.min():,.2f}",
                f"{series.max():,.2f}",
            ]
        )

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=1.8 * cm,
        bottomMargin=1.8 * cm,
        title=f"DataMind AI report - {ds.name}",
        author="DataMind AI",
    )

    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("H1", parent=styles["Heading1"], fontSize=18, textColor=colors.HexColor(BRAND_DARK), spaceAfter=6)
    h2 = ParagraphStyle("H2", parent=styles["Heading2"], fontSize=13, textColor=colors.HexColor(BRAND), spaceBefore=12, spaceAfter=6)
    body = ParagraphStyle("Body", parent=styles["BodyText"], fontSize=9.5, leading=14, alignment=TA_JUSTIFY, textColor=colors.HexColor("#1f2937"))
    small = ParagraphStyle("Small", parent=styles["BodyText"], fontSize=8, leading=11, textColor=colors.HexColor("#4b5563"))
    meta = ParagraphStyle("Meta", parent=styles["BodyText"], fontSize=8.5, leading=12, textColor=colors.HexColor("#6b7280"), alignment=TA_LEFT)

    def _table(data_rows: list[list[str]], header: list[str], widths: list[float] | None = None) -> Table:
        table = Table([header] + data_rows, colWidths=widths, repeatRows=1)
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(BRAND)),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor(LIGHT_BG)]),
                    ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#d1d5db")),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        return table

    story: list[Any] = []
    story.append(Paragraph("DataMind AI · Data Analysis Report", h1))
    story.append(
        Paragraph(
            f"<b>Dataset:</b> {ds.name} &nbsp;&nbsp; <b>File:</b> {ds.filename} "
            f"&nbsp;&nbsp; <b>Generated:</b> {datetime.now().strftime('%d %b %Y, %H:%M')}",
            meta,
        )
    )
    story.append(Spacer(1, 10))

    # 1. executive summary
    story.append(Paragraph("1. Executive Summary", h2))
    story.append(Paragraph(summarize_dataset(ds), body))
    top_insight = insights[0] if insights else None
    if top_insight:
        story.append(Spacer(1, 4))
        story.append(Paragraph(f"<b>Headline finding:</b> {top_insight['fact']}", body))

    # 2. dataset overview
    story.append(Paragraph("2. Dataset Overview", h2))
    overview_rows = [
        ["Rows", f"{ds.rows:,}"],
        ["Columns", f"{ds.columns}"],
        ["Numeric columns", f"{len(ds.numeric_columns)}"],
        ["Date columns", f"{len(ds.datetime_columns)}"],
        ["Categorical columns", f"{len(ds.categorical_columns)}"],
        ["Missing cells", f"{missing['total_missing']:,} ({missing['missing_pct']}%)"],
        ["Duplicate rows", f"{quality['duplicates']['duplicate_rows']:,}"],
        ["Data quality score", f"{quality['score']} / 100"],
    ]
    story.append(_table(overview_rows, ["Metric", "Value"], widths=[6 * cm, 9 * cm]))
    story.append(Spacer(1, 6))

    col_rows = [
        [p.name[:32], p.kind, str(p.unique), f"{p.missing_pct}%"]
        for p in ds.profiles[:20]
    ]
    story.append(_table(col_rows, ["Column", "Type", "Unique", "Missing"], widths=[9 * cm, 3 * cm, 2.5 * cm, 3 * cm]))

    # 3. data quality
    story.append(Paragraph("3. Data Quality", h2))
    if quality["issues"]:
        for issue in quality["issues"]:
            story.append(
                Paragraph(f"<b>[{issue['severity'].upper()}] {issue['issue']}:</b> {issue['detail']}", body)
            )
    else:
        story.append(Paragraph("No significant data quality issues were detected.", body))

    # 4. statistics
    if stats_rows:
        story.append(Paragraph("4. Key Statistics", h2))
        story.append(
            _table(
                stats_rows,
                ["Column", "Count", "Mean", "Median", "Min", "Max"],
                widths=[6 * cm, 2.2 * cm, 2.8 * cm, 2.8 * cm, 2.6 * cm, 2.6 * cm],
            )
        )

    # 5. insights
    story.append(Paragraph("5. Top Insights", h2))
    for idx, insight in enumerate(insights[:10], start=1):
        story.append(Paragraph(f"<b>{idx}. {insight['title']}</b>", body))
        story.append(Paragraph(f"<b>Fact:</b> {insight['fact']}", body))
        if insight.get("explanation"):
            story.append(Paragraph(f"<i>Interpretation:</i> {insight['explanation']}", body))
        if insight.get("recommendation"):
            story.append(Paragraph(f"<i>Recommended action:</i> {insight['recommendation']}", body))
        calculation = insight.get("evidence", {}).get("calculation")
        if calculation:
            story.append(Paragraph(f"<font size=7 color='#6b7280'>Calculation: {calculation}</font>", small))
        story.append(Spacer(1, 6))

    # 6. charts
    metric = pick_primary_metric(ds)
    category = pick_primary_category(ds)
    date_col = pick_date_column(ds)
    chart_images = []
    if metric and category:
        image = _bar_image(ds, metric, category)
        if image:
            chart_images.append((f"{metric.title()} by {category}", image))
    if date_col:
        image = _line_image(ds, date_col, metric)
        if image:
            chart_images.append((f"Trend over {date_col}", image))

    if chart_images:
        story.append(PageBreak())
        story.append(Paragraph("6. Visualisations", h2))
        for caption, image_bytes in chart_images:
            story.append(Paragraph(caption, small))
            story.append(RLImage(io.BytesIO(image_bytes), width=16.5 * cm, height=7.4 * cm))
            story.append(Spacer(1, 8))

    # 7. trends & patterns
    story.append(Paragraph("7. Trends and Patterns", h2))
    trend_insights = [i for i in insights if i["type"] in {"trend", "correlation"}]
    if trend_insights:
        for insight in trend_insights[:5]:
            story.append(Paragraph(f"• {insight['fact']} {insight['explanation']}", body))
    else:
        story.append(Paragraph("No date or correlation based patterns were available in this dataset.", body))

    # 8. recommendations
    story.append(Paragraph("8. Recommendations", h2))
    recs = [i for i in insights if i.get("recommendation")]
    if recs:
        for insight in recs[:8]:
            story.append(Paragraph(f"• {insight['recommendation']}", body))
    else:
        story.append(Paragraph("Add more complete data to unlock actionable recommendations.", body))

    # 9. limitations
    story.append(Paragraph("9. Limitations and Assumptions", h2))
    limitations = [
        "All figures are computed directly from the uploaded file; no external data was used.",
        "Automatic type detection may misclassify columns with mixed formats - review the column types above.",
        f"Correlation does not imply causation; relationships are descriptive only.",
        f"Outliers were flagged with the IQR method (x{SETTINGS.outlier_iqr_multiplier}) and are not automatically removed.",
    ]
    if ds.warnings:
        limitations.append("File warnings: " + "; ".join(ds.warnings[:5]))
    for line in limitations:
        story.append(Paragraph(f"• {line}", body))

    story.append(Spacer(1, 12))
    story.append(
        Paragraph(
            f"Generated by DataMind AI v1.0 · {datetime.now().strftime('%d %b %Y %H:%M')} · "
            "Calculations performed locally with pandas; language model used only for explanation.",
            small,
        )
    )

    doc.build(story)
    return buffer.getvalue()


# --------------------------------------------------------------------------- #
# Excel
# --------------------------------------------------------------------------- #
def build_excel_report(ds: Dataset, insights: list[dict[str, Any]] | None = None) -> bytes:
    insights = insights if insights is not None else generate_insights(ds)
    quality = quality_report(ds)
    missing = missing_report(ds)

    summary_rows = [
        ["Dataset", ds.name],
        ["File", ds.filename],
        ["Sheet", ds.sheet or "-"],
        ["Rows", ds.rows],
        ["Columns", ds.columns],
        ["Numeric columns", len(ds.numeric_columns)],
        ["Date columns", len(ds.datetime_columns)],
        ["Categorical columns", len(ds.categorical_columns)],
        ["Missing cells", missing["total_missing"]],
        ["Missing %", missing["missing_pct"]],
        ["Duplicate rows", quality["duplicates"]["duplicate_rows"]],
        ["Quality score", quality["score"]],
        ["Generated", datetime.now().strftime("%Y-%m-%d %H:%M")],
    ]
    summary_df = pd.DataFrame(summary_rows, columns=["Metric", "Value"])

    columns_df = pd.DataFrame(
        [
            {
                "Column": p.name,
                "Type": p.kind,
                "Non-null": p.non_null,
                "Missing": p.missing,
                "Missing %": p.missing_pct,
                "Unique": p.unique,
                "Sample values": ", ".join(map(str, p.sample_values[:3])),
            }
            for p in ds.profiles
        ]
    )

    stats_rows = []
    for col in ds.numeric_columns:
        series = pd.to_numeric(ds.df[col], errors="coerce").dropna()
        if series.empty:
            continue
        stats_rows.append(
            {
                "Column": col,
                "Count": int(series.count()),
                "Sum": round(float(series.sum()), 4),
                "Mean": round(float(series.mean()), 4),
                "Median": round(float(series.median()), 4),
                "Std": round(float(series.std()), 4) if len(series) > 1 else None,
                "Min": round(float(series.min()), 4),
                "Q1": round(float(series.quantile(0.25)), 4),
                "Q3": round(float(series.quantile(0.75)), 4),
                "Max": round(float(series.max()), 4),
            }
        )
    stats_df = pd.DataFrame(stats_rows)

    insights_df = pd.DataFrame(
        [
            {
                "Priority": i["priority"],
                "Title": i["title"],
                "Type": i["type"],
                "Fact": i["fact"],
                "Interpretation": i["explanation"],
                "Recommendation": i.get("recommendation") or "",
                "Calculation": i.get("evidence", {}).get("calculation", ""),
            }
            for i in insights
        ]
    )

    quality_df = pd.DataFrame(
        [
            {"Severity": q["severity"], "Issue": q["issue"], "Detail": q["detail"]}
            for q in quality["issues"]
        ]
    )
    if quality_df.empty:
        quality_df = pd.DataFrame([{"Severity": "-", "Issue": "No issues detected", "Detail": ""}])

    outliers_df = pd.DataFrame(outlier_report(ds)["results"])
    if outliers_df.empty:
        outliers_df = pd.DataFrame([{"column": "-", "outliers": 0}])

    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        summary_df.to_excel(writer, sheet_name="Summary", index=False)
        columns_df.to_excel(writer, sheet_name="Columns", index=False)
        stats_df.to_excel(writer, sheet_name="Statistics", index=False)
        insights_df.to_excel(writer, sheet_name="Insights", index=False)
        quality_df.to_excel(writer, sheet_name="Data Quality", index=False)
        outliers_df.to_excel(writer, sheet_name="Outliers", index=False)
        ds.df.head(50000).to_excel(writer, sheet_name="Data", index=False)

        workbook = writer.book
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.utils import get_column_letter

        header_fill = PatternFill("solid", fgColor="4F46E5")
        header_font = Font(color="FFFFFF", bold=True)
        for sheet in workbook.worksheets:
            for cell in sheet[1]:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(vertical="center")
            sheet.freeze_panes = "A2"
            for column_cells in sheet.columns:
                length = max(len(str(c.value)) if c.value is not None else 0 for c in column_cells)
                letter = get_column_letter(column_cells[0].column)
                sheet.column_dimensions[letter].width = min(max(12, length + 2), 55)

    return buffer.getvalue()


# --------------------------------------------------------------------------- #
# CSV
# --------------------------------------------------------------------------- #
def build_csv_report(ds: Dataset) -> bytes:
    return ds.df.to_csv(index=False).encode("utf-8-sig")


def build_report(ds: Dataset, fmt: str = "pdf", insights: Iterable[dict[str, Any]] | None = None) -> tuple[bytes, str, str]:
    """Return (bytes, filename, mime_type)."""
    fmt = (fmt or "pdf").lower()
    insights_list = list(insights) if insights is not None else generate_insights(ds)
    if fmt == "pdf":
        return build_pdf_report(ds, insights_list), report_filename(ds, "pdf"), "application/pdf"
    if fmt in {"excel", "xlsx"}:
        return (
            build_excel_report(ds, insights_list),
            report_filename(ds, "xlsx"),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    if fmt == "csv":
        return build_csv_report(ds), report_filename(ds, "csv"), "text/csv"
    raise ValueError(f"Unsupported report format '{fmt}'. Use pdf, excel or csv.")
