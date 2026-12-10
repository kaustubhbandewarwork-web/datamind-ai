"""Dataset overview page."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from core.analysis_engine import numeric_summary
from core.data_processor import quality_report
from core.insight_engine import summarize_dataset
from config import SETTINGS
from components.state import active
from components.styles import empty_state, hero, pill


SEVERITY = {"high": ("red", "High"), "medium": ("amber", "Medium"), "low": ("gray", "Low")}


def render() -> None:
    ds = active()
    if ds is None:
        hero("Dataset overview", "Upload a file to see structure, statistics and data quality.")
        empty_state("📊", "Nothing loaded", "Use the sidebar uploader or load a sample from Home.")
        return

    hero(f"Overview · {ds.name}", summarize_dataset(ds) or "Text document loaded.", tag="Dataset")

    if ds.truncated:
        st.warning(
            f"**Partial analysis.** Only the first {ds.rows:,} rows of this file are loaded "
            f"because it exceeds the {SETTINGS.max_rows:,}-row limit. Every metric below "
            "describes the loaded rows — not the whole file.",
            icon="⚠️",
        )

    quality = quality_report(ds)
    missing = quality["missing"]

    cols = st.columns(6)
    cols[0].metric("Rows", f"{ds.rows:,}")
    cols[1].metric("Columns", ds.columns)
    cols[2].metric("Numeric", len(ds.numeric_columns))
    cols[3].metric("Missing", f"{missing['missing_pct']}%")
    cols[4].metric("Duplicates", f"{quality['duplicates']['duplicate_rows']:,}")
    cols[5].metric("Quality", f"{quality['score']}/100")

    if ds.source_kind == "document":
        st.markdown("### Document content")
        st.info(
            "This is a text document. Ask questions about it on the **Ask AI** page, "
            "or search it directly below."
        )
        with st.container(border=True):
            st.text_area("Extracted text", ds.document_text or "", height=380, disabled=True)
        return

    tabs = st.tabs(["📋 Preview", "🧬 Columns", "🧹 Data quality", "📐 Statistics", "⚙️ Details"])

    # ---------------- preview ----------------
    with tabs[0]:
        st.markdown("#### Data preview")
        st.caption(f"Showing the first {min(100, ds.rows):,} of {ds.rows:,} rows.")
        st.dataframe(ds.df.head(100), width="stretch", height=440)
        st.download_button(
            "⬇️ Download full data (CSV)",
            data=ds.df.to_csv(index=False).encode("utf-8-sig"),
            file_name=f"{ds.name.replace(' ', '_')}.csv",
            mime="text/csv",
        )

    # ---------------- columns ----------------
    with tabs[1]:
        st.markdown("#### Column profile")
        profile_rows = [
            {
                "Column": p.name,
                "Type": p.kind,
                "Pandas dtype": p.pandas_dtype,
                "Non-null": f"{p.non_null:,}",
                "Missing": f"{p.missing:,}",
                "Missing %": p.missing_pct,
                "Unique": f"{p.unique:,}",
                "Sample": ", ".join(str(v) for v in p.sample_values[:3]),
            }
            for p in ds.profiles
        ]
        st.dataframe(pd.DataFrame(profile_rows), width="stretch", height=440, hide_index=True)

    # ---------------- quality ----------------
    with tabs[2]:
        left, right = st.columns([3, 2])
        with left:
            st.markdown("#### Issues detected")
            if not quality["issues"]:
                st.success("No significant data quality issues found.")
            for issue in quality["issues"]:
                variant, label = SEVERITY.get(issue["severity"], ("gray", "Info"))
                st.markdown(
                    f"{pill(label, variant)} &nbsp;**{issue['issue']}** — {issue['detail']}",
                    unsafe_allow_html=True,
                )
        with right:
            st.markdown("#### Missing values")
            table = pd.DataFrame(missing["columns"]).head(12)
            table["missing_pct"] = table["missing_pct"].map(lambda v: f"{v}%")
            st.dataframe(table, width="stretch", height=340, hide_index=True)

        st.markdown("#### Outliers (IQR method)")
        outliers = quality["outliers"]["results"]
        if outliers:
            st.dataframe(pd.DataFrame(outliers), width="stretch", hide_index=True)
        else:
            st.info("No statistical outliers detected.")

        if quality["duplicates"]["sample"]:
            with st.expander("Duplicate row examples"):
                st.dataframe(pd.DataFrame(quality["duplicates"]["sample"]), width="stretch")

    # ---------------- statistics ----------------
    with tabs[3]:
        st.markdown("#### Descriptive statistics")
        summary = numeric_summary(ds)
        if summary["columns"]:
            st.dataframe(pd.DataFrame(summary["columns"]), width="stretch", hide_index=True)
            st.caption(f"Calculation: {summary['calculation']}")
        else:
            st.info("No numeric columns available.")

        if ds.categorical_columns:
            st.markdown("#### Categorical columns")
            pick = st.selectbox("Column", ds.categorical_columns)
            counts = ds.df[pick].value_counts().head(20).reset_index()
            counts.columns = [pick, "count"]
            counts["share %"] = (counts["count"] / counts["count"].sum() * 100).round(2)
            st.dataframe(counts, width="stretch", hide_index=True)

    # ---------------- details ----------------
    with tabs[4]:
        st.markdown("#### File details")
        st.markdown(
            f"- **File:** `{ds.filename}`\n"
            f"- **Sheet / source:** `{ds.sheet or '—'}`\n"
            f"- **Memory:** {ds.memory_kb:,} KB\n"
            f"- **Loaded at:** {ds.created_at[:19].replace('T', ' ')} UTC"
        )
        if ds.conversions:
            st.markdown("#### Automatic type conversions")
            for line in ds.conversions:
                st.markdown(f"- {line}")
        if ds.warnings:
            st.markdown("#### Parser warnings")
            for line in ds.warnings:
                st.markdown(f"- {line}")
        st.markdown("#### Column types")
        col_a, col_b = st.columns(2)
        with col_a:
            st.markdown("**Numeric:** " + (", ".join(ds.numeric_columns) or "—"))
            st.markdown("**Dates:** " + (", ".join(ds.datetime_columns) or "—"))
        with col_b:
            st.markdown("**Categorical:** " + (", ".join(ds.categorical_columns) or "—"))
            st.markdown("**Text:** " + (", ".join(ds.text_columns) or "—"))
