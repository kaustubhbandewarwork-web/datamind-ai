"""Insights page."""
from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from components.state import active, get_insights
from components.styles import empty_state, hero

TYPE_META = {
    "ranking": ("🏆", "Ranking"),
    "trend": ("📈", "Trend"),
    "concentration": ("🎯", "Concentration"),
    "correlation": ("🔗", "Correlation"),
    "outlier": ("⚠️", "Outlier"),
    "quality": ("🧹", "Data quality"),
    "distribution": ("📊", "Distribution"),
    "record": ("📌", "Record"),
}

PRIORITY_LABEL = {1: "Key finding", 2: "High", 3: "Medium", 4: "Low", 5: "Info", 6: "Info"}


def _card(insight: dict) -> None:
    icon, label = TYPE_META.get(insight["type"], ("💡", insight["type"].title()))
    variant = insight["type"] if insight["type"] in {
        "trend", "ranking", "quality", "outlier", "correlation", "distribution", "record"
    } else ""
    priority = PRIORITY_LABEL.get(insight.get("priority", 5), "")
    with st.container():
        st.markdown(
            f'<div class="dm-insight {variant}">'
            f'<div class="dm-insight-title">{icon} {insight["title"]}</div>'
            f'<div class="dm-insight-fact">{insight["fact"]}</div>'
            + (f'<div class="dm-insight-sub">{insight["explanation"]}</div>' if insight.get("explanation") else "")
            + (f'<div class="dm-insight-sub"><b>Recommended action:</b> {insight["recommendation"]}</div>'
               if insight.get("recommendation") else "")
            + (f'<div class="dm-calc">{insight["evidence"].get("calculation", "")}</div>'
               if insight.get("evidence", {}).get("calculation") else "")
            + "</div>",
            unsafe_allow_html=True,
        )
        st.caption(f"{label} · {priority} priority")


def render() -> None:
    ds = active()
    if ds is None:
        hero("Insights", "Automatic findings appear here once a dataset is loaded.")
        empty_state("💡", "No dataset yet", "Upload a file or load a sample from the Home page.")
        return

    if ds.source_kind == "document":
        hero(f"Insights · {ds.name}", "Documents don't have numeric insights — ask questions on the Ask AI page.")
        return

    hero(
        f"Insights · {ds.name}",
        "Every finding below was calculated from your data with pandas. "
        "Facts, interpretation and recommended actions are kept separate.",
        tag="Automatic analysis",
    )

    insights = get_insights(ds)
    if not insights:
        st.info("No notable insights were found in this dataset yet.")
        return

    # ---- filters ----
    col_a, col_b, col_c = st.columns([2, 2, 1])
    types = sorted({i["type"] for i in insights})
    with col_a:
        chosen_types = st.multiselect(
            "Filter by type",
            types,
            default=types,
            format_func=lambda t: TYPE_META.get(t, ("", t.title()))[1],
        )
    with col_b:
        search = st.text_input("Search insights", placeholder="e.g. region, revenue, missing")
    with col_c:
        st.metric("Total findings", len(insights))

    shown = [
        i for i in insights
        if i["type"] in chosen_types
        and (not search or search.lower() in json.dumps(i, default=str).lower())
    ]

    if not shown:
        st.warning("No insights match those filters.")
        return

    st.caption(f"Showing {len(shown)} of {len(insights)} findings.")

    left, right = st.columns(2)
    for idx, insight in enumerate(shown):
        with (left if idx % 2 == 0 else right):
            _card(insight)

    st.markdown("---")
    download = pd.DataFrame(
        [
            {
                "Priority": i.get("priority"),
                "Type": i.get("type"),
                "Title": i.get("title"),
                "Fact": i.get("fact"),
                "Interpretation": i.get("explanation"),
                "Recommendation": i.get("recommendation"),
                "Calculation": i.get("evidence", {}).get("calculation"),
            }
            for i in insights
        ]
    )
    st.download_button(
        "⬇️ Download insights (CSV)",
        data=download.to_csv(index=False).encode("utf-8-sig"),
        file_name=f"insights_{ds.name.replace(' ', '_')}.csv",
        mime="text/csv",
    )
    if st.button("🔄 Recalculate insights"):
        st.session_state.insights_cache.pop(ds.id, None)
        st.rerun()
