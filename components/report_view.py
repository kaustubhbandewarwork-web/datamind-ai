"""Report export page."""
from __future__ import annotations

from datetime import datetime

import streamlit as st

from core.insight_engine import generate_insights
from reports.report_generator import REPORTLAB_AVAILABLE, build_report
from components.state import active
from components.styles import empty_state, hero, pill


FORMATS = {
    "pdf": {
        "label": "PDF report",
        "icon": "📕",
        "mime": "application/pdf",
        "description": "Executive summary, dataset overview, data quality, statistics, "
        "top insights, charts, trends, recommendations and limitations.",
    },
    "excel": {
        "label": "Excel workbook",
        "icon": "📗",
        "mime": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "description": "Multi-sheet workbook: Summary, Columns, Statistics, Insights, "
        "Data Quality, Outliers and the full data.",
    },
    "csv": {
        "label": "CSV data",
        "icon": "📄",
        "mime": "text/csv",
        "description": "The cleaned dataset as UTF-8 CSV (opens correctly in Excel).",
    },
}


def _cache_key(ds, fmt: str) -> str:
    return f"{ds.id}:{fmt}"


def render() -> None:
    ds = active()
    if ds is None:
        hero("Reports", "Generate a professional report from any dataset.")
        empty_state("📄", "No dataset yet", "Upload a file or load a sample first.")
        return

    hero(
        f"Reports · {ds.name}",
        "One click produces a shareable report. All numbers come from the same verified "
        "calculations used across the app.",
        tag="Export",
    )

    if ds.source_kind == "document":
        st.warning(
            "This is a text document. PDF/Excel reports are meant for tabular data — "
            "download the extracted text instead."
        )
        st.download_button(
            "⬇️ Download extracted text",
            data=(ds.document_text or "").encode("utf-8"),
            file_name=f"{ds.name.replace(' ', '_')}.txt",
            mime="text/plain",
        )
        return

    st.markdown("#### Choose a format")
    cols = st.columns(3)
    fmt = st.session_state.get("report_format", "pdf")
    for idx, (key, meta) in enumerate(FORMATS.items()):
        with cols[idx]:
            with st.container(border=True):
                st.markdown(f"### {meta['icon']} {meta['label']}")
                st.caption(meta["description"])
                if key == "pdf" and not REPORTLAB_AVAILABLE:
                    st.error("PDF engine missing — run `pip install reportlab`.")
                if st.button(
                    f"Generate {key.upper()}",
                    key=f"gen_{key}",
                    width="stretch",
                    type="primary" if key == "pdf" else "secondary",
                ):
                    st.session_state.report_format = key
                    fmt = key
                    cache = st.session_state.setdefault("report_cache", {})
                    try:
                        with st.spinner(f"Building {key.upper()} report…"):
                            data, filename, mime = build_report(ds, key, generate_insights(ds))
                        cache[_cache_key(ds, key)] = {
                            "bytes": data,
                            "filename": filename,
                            "mime": mime,
                            "created": datetime.now().strftime("%H:%M:%S"),
                        }
                    except Exception as exc:  # noqa: BLE001
                        st.error(f"Could not build the report: {exc}")

    cache = st.session_state.get("report_cache", {})
    ready = cache.get(_cache_key(ds, fmt))
    st.markdown("---")
    if ready:
        st.success(
            f"**{ready['filename']}** is ready — {len(ready['bytes']) / 1024:,.1f} KB "
            f"(built at {ready['created']})."
        )
        st.download_button(
            f"⬇️ Download {ready['filename']}",
            data=ready["bytes"],
            file_name=ready["filename"],
            mime=ready["mime"],
            type="primary",
            width="stretch",
        )
    else:
        st.info(
            "Pick a format above to build the report. Files are generated in memory and "
            "are never written to disk."
        )

    st.markdown("---")
    st.markdown("#### What goes into the PDF report")
    st.markdown(
        f"{pill('1', 'blue')} Executive summary &nbsp; "
        f"{pill('2', 'blue')} Dataset overview &nbsp; "
        f"{pill('3', 'blue')} Data quality &nbsp; "
        f"{pill('4', 'blue')} Key statistics &nbsp; "
        f"{pill('5', 'blue')} Top insights &nbsp; "
        f"{pill('6', 'blue')} Charts &nbsp; "
        f"{pill('7', 'blue')} Trends &nbsp; "
        f"{pill('8', 'blue')} Recommendations &nbsp; "
        f"{pill('9', 'blue')} Limitations",
        unsafe_allow_html=True,
    )
    st.caption(
        "The report records the calculation behind each insight so reviewers can verify "
        "every number."
    )

    with st.expander("Quick exports"):
        left, right = st.columns(2)
        with left:
            st.download_button(
                "⬇️ Cleaned data (CSV)",
                data=ds.df.to_csv(index=False).encode("utf-8-sig"),
                file_name=f"data_{ds.name.replace(' ', '_')}.csv",
                mime="text/csv",
                width="stretch",
            )
        with right:
            insights = generate_insights(ds)
            import pandas as pd

            frame = pd.DataFrame(
                [
                    {
                        "Priority": i.get("priority"),
                        "Type": i.get("type"),
                        "Title": i.get("title"),
                        "Fact": i.get("fact"),
                        "Recommendation": i.get("recommendation"),
                    }
                    for i in insights
                ]
            )
            st.download_button(
                "⬇️ Insights only (CSV)",
                data=frame.to_csv(index=False).encode("utf-8-sig"),
                file_name=f"insights_{ds.name.replace(' ', '_')}.csv",
                mime="text/csv",
                width="stretch",
            )
