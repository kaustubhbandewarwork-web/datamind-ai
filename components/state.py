"""Session state helpers shared by all views."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from config import SAMPLE_DIR
from core.agent import DataAgent
from core.data_processor import Dataset, build_dataset
from core.file_handler import LoadedFile, load_upload
from core.insight_engine import generate_insights
from core.llm_provider import build_provider
from core.registry import DataRegistry
from dashboard.dashboard_generator import build_dashboard

SAMPLE_FILES = {
    "Sales workbook (Excel, 2 sheets)": "sales_data.xlsx",
    "HR dataset (CSV)": "hr_data.csv",
    "Customers (JSON)": "customers.json",
    "Quarterly report (TXT)": "quarterly_report.txt",
}


def init_state() -> None:
    defaults = {
        "registry": DataRegistry(),
        "messages": [],
        "processed_uploads": set(),
        "insights_cache": {},
        "dashboard_cache": {},
        "page": "🏠 Home",
        "pending_question": None,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value
    if "agent" not in st.session_state:
        st.session_state.agent = DataAgent(st.session_state.registry, build_provider())


def registry() -> DataRegistry:
    return st.session_state.registry


def active() -> Dataset | None:
    return st.session_state.registry.active()


def ingest_loaded(loaded: LoadedFile) -> list[Dataset]:
    """Turn a parsed upload into Dataset objects and register them."""
    added: list[Dataset] = []
    for source in loaded.sources:
        if getattr(source, "kind", "") == "table":
            ds = build_dataset(
                source.df,
                name=source.name,
                filename=source.filename,
                sheet=source.sheet,
                warnings=list(source.warnings),
                truncated=bool(getattr(source, "truncated", False)),
            )
        else:
            ds = build_dataset(
                pd.DataFrame(),
                name=source.name,
                filename=source.filename,
                warnings=list(source.warnings),
                source_kind="document",
                document_text=getattr(source, "text", "") or "",
            )
        st.session_state.registry.add(ds)
        added.append(ds)
    return added


def process_upload(uploaded) -> list[Dataset]:
    """Parse a Streamlit UploadedFile, skipping files already ingested."""
    signature = (uploaded.name, uploaded.size)
    if signature in st.session_state.processed_uploads:
        return []
    data = uploaded.getvalue()
    loaded = load_upload(data, uploaded.name)
    added = ingest_loaded(loaded)
    st.session_state.processed_uploads.add(signature)
    return added


def load_sample(label: str) -> Dataset | None:
    filename = SAMPLE_FILES.get(label)
    if not filename:
        return None
    existing = next(
        (ds for ds in st.session_state.registry.all() if ds.filename == filename),
        None,
    )
    if existing is not None:
        st.session_state.registry.set_active(existing.id)
        return existing
    path = Path(SAMPLE_DIR) / filename
    if not path.exists():
        st.error(f"Sample file missing: {path}")
        return None
    data = path.read_bytes()
    loaded = load_upload(data, filename)
    added = ingest_loaded(loaded)
    return added[0] if added else None


def get_insights(ds: Dataset) -> list[dict]:
    cache = st.session_state.insights_cache
    if ds.id not in cache:
        with st.spinner("Generating insights…"):
            cache[ds.id] = generate_insights(ds)
    return cache[ds.id]


def get_dashboard(ds: Dataset) -> dict:
    cache = st.session_state.dashboard_cache
    if ds.id not in cache:
        with st.spinner("Building dashboard…"):
            cache[ds.id] = build_dashboard(ds)
    return cache[ds.id]


def invalidate(ds: Dataset) -> None:
    st.session_state.insights_cache.pop(ds.id, None)
    st.session_state.dashboard_cache.pop(ds.id, None)


def reset_session() -> None:
    st.session_state.registry = DataRegistry()
    st.session_state.messages = []
    st.session_state.processed_uploads = set()
    st.session_state.insights_cache = {}
    st.session_state.dashboard_cache = {}
    st.session_state.agent = DataAgent(st.session_state.registry, build_provider(force_refresh=True))
    st.session_state.page = "🏠 Home"


def ask_agent(question: str) -> None:
    """Send a question to the agent and store both sides of the exchange."""
    ds = active()
    if ds is None:
        st.warning("Upload a dataset first.")
        return
    history = [
        {"role": m["role"], "content": m["content"]}
        for m in st.session_state.messages[-8:]
        if m.get("role") in {"user", "assistant"}
    ]
    st.session_state.messages.append({"role": "user", "content": question})
    with st.spinner("Analysing…"):
        result = st.session_state.agent.ask(question, history)
    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": result.answer or "_No answer produced._",
            "mode": result.mode,
            "trace": result.trace,
            "charts": result.charts,
            "error": result.error,
            "dataset": result.dataset,
        }
    )


def dataset_label(ds: Dataset) -> str:
    return f"{ds.name}  ·  {ds.rows:,}×{ds.columns}"


def go_to(page: str) -> None:
    """Navigate without touching an instantiated widget key.

    Used as a button ``on_click`` callback, which Streamlit runs *before* the
    script (and therefore before the sidebar radio exists).
    """
    st.session_state.page = page
