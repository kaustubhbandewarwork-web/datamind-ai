"""Sidebar: navigation, uploads and dataset switching."""
from __future__ import annotations

import streamlit as st

from config import SETTINGS
from core.file_handler import (
    FileParseError,
    FileValidationError,
    capacity_summary,
)
from components.auth import get_admin_pin, lock_app
from components.state import (
    active,
    dataset_label,
    process_upload,
    registry,
    reset_session,
)
from components.styles import pill

PAGES = [
    "🏠 Home",
    "📊 Overview",
    "💡 Insights",
    "💬 Ask AI",
    "📈 Dashboard",
    "📄 Reports",
    "⚙️ Settings",
]


def render_sidebar() -> str:
    with st.sidebar:
        if st.session_state.get("page") not in PAGES:
            st.session_state.page = PAGES[0]

        st.markdown(
            '<div class="dm-brand"><span class="dm-brand-mark">D</span>DataMind AI</div>'
            '<div class="dm-brand-sub">Your Intelligent Data Analyst</div>',
            unsafe_allow_html=True,
        )

        page = st.radio("Navigation", PAGES, label_visibility="collapsed", key="page")

        st.markdown('<div class="dm-divider"></div>', unsafe_allow_html=True)

        st.markdown("**Upload data**")
        uploaded = st.file_uploader(
            "Drop files here",
            type=["csv", "xlsx", "xls", "xlsm", "json", "txt", "tsv", "pdf", "docx"],
            accept_multiple_files=True,
            label_visibility="collapsed",
            help=f"Max {SETTINGS.max_file_size_mb} MB per file. Excel, CSV, JSON, PDF, Word and TXT.",
        )

        if uploaded:
            for item in uploaded:
                try:
                    with st.spinner(f"Reading {item.name}…"):
                        added = process_upload(item)
                    for ds in added:
                        st.success(f"Loaded **{ds.name}**", icon="✅")
                        if ds.truncated:
                            st.warning(
                                f"Partial data: only the first {ds.rows:,} rows are loaded.",
                                icon="⚠️",
                            )
                        for warning in ds.warnings[:2]:
                            st.caption(f"⚠️ {warning}")
                except (FileValidationError, FileParseError) as exc:
                    st.error(f"{item.name}: {exc}")
                except Exception as exc:  # noqa: BLE001
                    st.error(f"{item.name}: could not be parsed ({exc.__class__.__name__}).")

        cap = capacity_summary()
        if cap["ram_mb"]:
            st.caption(
                f"Up to {cap['file_limit_mb']} MB per file · this server has "
                f"{cap['ram_mb']} MB RAM, so a CSV up to ~{cap['safe_mb']['.csv']:.0f} MB "
                "is analysed in full. Bigger files are refused instead of analysed wrongly."
            )
        else:
            st.caption(f"Up to {cap['file_limit_mb']} MB per file · sizes above the memory limit are refused.")

        datasets = registry().all()
        if datasets:
            st.markdown('<div class="dm-divider"></div>', unsafe_allow_html=True)
            st.markdown("**Datasets**")
            ids = [d.id for d in datasets]
            current = registry().active_id or ids[0]
            index = ids.index(current) if current in ids else 0
            choice = st.selectbox(
                "Active dataset",
                ids,
                index=index,
                format_func=lambda i: dataset_label(registry().get(i)),
                label_visibility="collapsed",
            )
            if choice and choice != registry().active_id:
                registry().set_active(choice)

            current_ds = active()
            if current_ds:
                kind = "Document" if current_ds.source_kind == "document" else "Table"
                st.markdown(
                    f"{pill(kind, 'blue')} {pill(f'{len(datasets)} loaded', 'gray')}",
                    unsafe_allow_html=True,
                )
                if current_ds.conversions:
                    with st.expander("Auto type conversions", expanded=False):
                        for line in current_ds.conversions:
                            st.caption(f"• {line}")

        st.markdown('<div class="dm-divider"></div>', unsafe_allow_html=True)

        llm = SETTINGS.llm
        if llm.enabled:
            st.markdown(f"{pill('AI agent active', 'green')}", unsafe_allow_html=True)
            st.caption(f"{llm.provider} · {llm.model}")
        else:
            st.markdown(f"{pill('Local analysis mode', 'amber')}", unsafe_allow_html=True)
            st.caption("No API key configured — deterministic engine is answering.")

        if st.button("Reset session", width="stretch", on_click=reset_session):
            pass

        if get_admin_pin():
            st.button("🔒 Lock app", width="stretch", on_click=lock_app)

        st.caption(f"DataMind AI v{SETTINGS.version}")

    return page
