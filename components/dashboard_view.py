"""Interactive dashboard page."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from dashboard.chart_generator import build_chart
from components.state import active, get_dashboard
from components.styles import empty_state, hero

CHART_TYPES = ["bar", "line", "area", "pie", "donut", "histogram", "scatter", "heatmap", "box"]
AGGS = ["sum", "mean", "median", "count", "min", "max"]


def _kpis(kpis: list[dict]) -> None:
    # 4 cards read best in one row; 5-6 cards get 3 per row so values are not
    # truncated on laptop widths.
    count = len(kpis) if len(kpis) <= 4 else 3
    count = max(1, count)
    cols = st.columns(count)
    for idx, kpi in enumerate(kpis):
        with cols[idx % count]:
            st.metric(kpi["label"], kpi["value"], help=kpi.get("help", ""))


def _auto_charts(ds) -> None:
    dashboard = get_dashboard(ds)
    if not dashboard["charts"]:
        st.info("This dataset does not have enough typed columns to build automatic charts.")
        return
    left, right = st.columns(2)
    for idx, spec in enumerate(dashboard["charts"]):
        try:
            fig, meta = build_chart(ds, spec)
        except Exception as exc:  # noqa: BLE001
            st.caption(f"Chart failed: {exc}")
            continue
        with (left if idx % 2 == 0 else right):
            st.plotly_chart(fig, width="stretch", key=f"auto_chart_{ds.id}_{idx}")
            if spec.get("reason"):
                st.caption(f"Chosen because: {spec['reason']}")


def _custom_chart(ds) -> None:
    st.markdown("#### Build your own chart")
    columns = list(map(str, ds.df.columns))
    numeric = ds.numeric_columns
    if not columns:
        st.info("No columns available.")
        return

    c1, c2, c3 = st.columns(3)
    chart_type = c1.selectbox("Chart type", CHART_TYPES, key="custom_type")
    x = c2.selectbox("X axis / category", columns, key="custom_x")
    y_options = ["— none —"] + numeric
    default_y = 1 if len(y_options) > 1 else 0
    y_choice = c3.selectbox("Y axis / metric", y_options, index=default_y, key="custom_y")
    y = None if y_choice == "— none —" else y_choice

    c4, c5, c6 = st.columns(3)
    agg = c4.selectbox("Aggregation", AGGS, key="custom_agg")
    bins = c5.slider("Histogram bins", 5, 60, 20, key="custom_bins")
    heat_columns = c6.multiselect(
        "Heatmap columns",
        numeric,
        default=numeric[:8],
        key="custom_heat",
        help="Only used by the heatmap chart type.",
    )

    if chart_type in {"bar", "line", "area", "pie", "donut", "box"} and y is None and numeric:
        st.caption("No metric selected — the chart will show record counts.")

    spec = {
        "type": chart_type,
        "x": x,
        "y": y,
        "agg": agg,
        "bins": bins,
        "columns": heat_columns,
        "title": "",
    }
    try:
        fig, meta = build_chart(ds, spec)
        st.plotly_chart(fig, width="stretch", key=f"custom_chart_{ds.id}")
        st.caption(f"Calculation: Plotly {chart_type} chart · {meta.get('caption', '')}")
    except Exception as exc:  # noqa: BLE001
        st.error(f"Could not build this chart: {exc}")


def render() -> None:
    ds = active()
    if ds is None:
        hero("Dashboard", "KPIs and charts are generated automatically once data is loaded.")
        empty_state("📈", "No dataset yet", "Upload a file or load a sample from the Home page.")
        return
    if ds.source_kind == "document" or ds.df is None or ds.df.empty:
        hero(f"Dashboard · {ds.name}", "Documents do not have numeric dashboards.")
        st.info("Upload a spreadsheet, CSV or JSON file to see charts here.")
        return

    hero(
        f"Dashboard · {ds.name}",
        f"Auto-generated KPIs and charts for {ds.rows:,} rows across {ds.columns} columns. "
        "Every value is live from the dataset.",
        tag="Interactive",
    )

    dashboard = get_dashboard(ds)
    _kpis(dashboard["kpis"])
    st.markdown("")

    tabs = st.tabs(["📊 Automatic dashboard", "🛠️ Custom chart", "🗂️ Data table"])
    with tabs[0]:
        _auto_charts(ds)
    with tabs[1]:
        _custom_chart(ds)
    with tabs[2]:
        st.markdown("#### Full dataset")
        st.caption(f"{ds.rows:,} rows × {ds.columns} columns. Use the column menu to sort/filter.")
        st.dataframe(ds.df, width="stretch", height=520)
        st.download_button(
            "⬇️ Download data as CSV",
            data=ds.df.to_csv(index=False).encode("utf-8-sig"),
            file_name=f"{ds.name.replace(' ', '_')}.csv",
            mime="text/csv",
        )
        numeric = ds.numeric_columns
        if numeric:
            st.markdown("#### Correlation matrix")
            corr = (
                ds.df[numeric[:15]]
                .apply(pd.to_numeric, errors="coerce")
                .corr()
                .round(2)
            )
            st.dataframe(corr, width="stretch")
