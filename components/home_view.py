"""Landing page."""
from __future__ import annotations

import streamlit as st

from config import SETTINGS
from components.state import SAMPLE_FILES, active, go_to, load_sample
from components.styles import empty_state, hero, pill


def render() -> None:
    hero(
        "Turn any data file into decisions",
        "Upload a spreadsheet, PDF or JSON file and DataMind AI analyses it automatically — "
        "statistics, data quality, insights, an interactive dashboard and a chat analyst that "
        "answers in English, Hindi or Hinglish.",
        tag="AI Data Analyst",
    )

    ds = active()
    if ds is not None:
        st.markdown(f"### Active dataset: {ds.name}")
        cols = st.columns(4)
        cols[0].metric("Rows", f"{ds.rows:,}")
        cols[1].metric("Columns", ds.columns)
        cols[2].metric("Numeric", len(ds.numeric_columns))
        cols[3].metric("Date columns", len(ds.datetime_columns))
        st.markdown("")
        quick = st.columns(4)
        if quick[0].button("💡 View insights", width="stretch", type="primary", on_click=go_to, args=("💡 Insights",)):
            pass
        if quick[1].button("💬 Ask a question", width="stretch", on_click=go_to, args=("💬 Ask AI",)):
            pass
        if quick[2].button("📈 Dashboard", width="stretch", on_click=go_to, args=("📈 Dashboard",)):
            pass
        if quick[3].button("📄 Reports", width="stretch", on_click=go_to, args=("📄 Reports",)):
            pass
        st.markdown("")
    else:
        empty_state(
            "📤",
            "No dataset yet",
            "Upload a file from the sidebar, or start with one of the sample datasets below.",
        )

    st.markdown("### Try a sample dataset")
    st.caption("Pre-built datasets for sales, HR and customer analysis — no file needed.")
    cols = st.columns(4)
    for idx, (label, filename) in enumerate(SAMPLE_FILES.items()):
        with cols[idx % 4]:
            with st.container(border=True):
                icon = {"sales": "📊", "HR": "👥", "Customers": "🛒", "Quarterly": "📄"}.get(
                    label.split()[0], "📁"
                )
                st.markdown(f"#### {icon} {label.split('(')[0].strip()}")
                st.caption(label.split("(")[1].rstrip(")") if "(" in label else "")
                if st.button("Load sample", key=f"sample_{idx}", width="stretch"):
                    with st.spinner("Loading sample…"):
                        loaded = load_sample(label)
                    if loaded:
                        st.success(f"Loaded {loaded.name}")
                        st.rerun()

    st.markdown("---")
    st.markdown("### What DataMind AI does")
    features = [
        ("🔍", "Automatic analysis", "Row/column profiling, statistics, quartiles, correlations and data quality scoring the moment you upload."),
        ("💡", "Smart insights", "Rankings, trends, concentration, outliers and anomalies — every number traceable to a calculation."),
        ("💬", "Ask in plain language", "English, Hindi or Hinglish. The agent picks the right tool and never guesses numbers."),
        ("📈", "Interactive dashboards", "KPIs, bar/line/pie/scatter/heatmap charts chosen automatically from your column types."),
        ("📄", "Professional reports", "Executive summary, quality report, insights and charts exported to PDF, Excel or CSV."),
        ("🔒", "Local calculations", "All maths runs locally with pandas. Uploaded files are never executed and never leave your machine unless you enable an LLM."),
    ]
    for row_start in (0, 3):
        cols = st.columns(3)
        for col, (icon, title, text) in zip(cols, features[row_start: row_start + 3]):
            with col:
                with st.container(border=True):
                    st.markdown(f"#### {icon} {title}")
                    st.caption(text)

    st.markdown("---")
    st.markdown("### How it works")
    steps = st.columns(4)
    for col, (n, title, text) in zip(
        steps,
        [
            ("1", "Upload", "CSV, Excel, JSON, PDF, Word or TXT"),
            ("2", "Auto-analyse", "Types, quality, statistics, insights"),
            ("3", "Ask & explore", "Natural-language chat + dashboard"),
            ("4", "Export", "PDF / Excel / CSV reports"),
        ],
    ):
        with col:
            st.markdown(f"**{n}. {title}**")
            st.caption(text)

    llm = SETTINGS.llm
    st.markdown("")
    if llm.enabled:
        st.markdown(
            f"{pill('LLM connected', 'green')} Free-form answers are powered by "
            f"**{llm.provider} · {llm.model}**. All numbers still come from local calculations.",
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            f"{pill('Local analysis mode', 'amber')} The deterministic engine answers questions "
            "without any API key. Add `GROQ_API_KEY` (free), `OPENAI_API_KEY` or `GEMINI_API_KEY` "
            "to `.env` for conversational explanations.",
            unsafe_allow_html=True,
        )
