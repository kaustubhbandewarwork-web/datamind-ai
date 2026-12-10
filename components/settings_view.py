"""Settings and diagnostics page."""
from __future__ import annotations

import streamlit as st

from config import PROVIDER_HELP, SETTINGS
from core.llm_provider import build_provider, provider_status
from core.file_handler import capacity_summary
from components.auth import get_admin_pin, lock_app
from components.state import SAMPLE_FILES, active, load_sample, registry, reset_session
from components.styles import hero, pill

ENV_TEMPLATE = """# ---- DataMind AI configuration ----
# Leave everything empty to run in local analysis mode (no API key needed).

# Pick a provider: auto | groq | openai | gemini | local
LLM_PROVIDER=auto

# Groq (free tier) - recommended
GROQ_API_KEY=
GROQ_MODEL=llama-3.3-70b-versatile

# OpenAI
OPENAI_API_KEY=
OPENAI_MODEL=gpt-4o-mini
OPENAI_BASE_URL=https://api.openai.com/v1

# Google Gemini
GEMINI_API_KEY=
GEMINI_MODEL=gemini-2.0-flash

# Tuning (optional)
LLM_TEMPERATURE=0.2
LLM_MAX_TOKENS=1200
MAX_FILE_SIZE_MB=250
MAX_ROWS=500000
MAX_INSIGHTS=12
AGENT_MAX_ITERATIONS=6

# Admin PIN gate (empty = app opens without a PIN)
DATAMIND_PIN=
"""


def render() -> None:
    hero(
        "Settings & diagnostics",
        "Check which analysis engine is active, review configuration and manage the session.",
        tag="Configuration",
    )

    llm = SETTINGS.llm
    st.markdown("### Analysis engine")
    left, right = st.columns([2, 1])
    with left:
        if llm.enabled:
            st.markdown(
                f"{pill('LLM connected', 'green')} **{llm.provider} · {llm.model}**",
                unsafe_allow_html=True,
            )
            st.caption(
                f"Temperature {llm.temperature} · max tokens {llm.max_tokens} · "
                f"timeout {llm.timeout_seconds}s"
            )
            st.markdown(
                "The model plans which analysis tool to run and explains the result. "
                "It never computes numbers itself — every figure comes from pandas."
            )
        else:
            st.markdown(
                f"{pill('Local analysis mode', 'amber')} **Deterministic engine**",
                unsafe_allow_html=True,
            )
            st.caption(
                "No API key configured. Questions are answered by the built-in planner "
                "(English, Hindi and Hinglish). All features except free-form wording work."
            )
    with right:
        if st.button("🔌 Test connection", width="stretch"):
            provider = build_provider(force_refresh=True)
            ok, message = provider.health()
            if ok:
                st.success(message)
            else:
                st.error(message)

    st.markdown("### Providers")
    statuses = provider_status()
    for row in statuses:
        icon = "🟢" if row["active"] else ("🔵" if row["configured"] else "⚪")
        label = "active" if row["active"] else ("key found" if row["configured"] else "not configured")
        st.markdown(f"{icon} **{row['provider'].title()}** — {label}")
        st.caption(row["help"])

    st.markdown("### Configure a provider")
    st.markdown(
        "Create a file named `.env` in the project folder with the keys below, then restart "
        "the app (`Ctrl+C` and `streamlit run app.py`). The app auto-detects whichever key "
        "is present, preferring Groq → OpenAI → Gemini."
    )
    st.code(ENV_TEMPLATE, language="bash")
    st.download_button(
        "⬇️ Download .env template",
        data=ENV_TEMPLATE.encode("utf-8"),
        file_name="env_template.txt",
        mime="text/plain",
    )

    st.markdown("### Limits")
    cap = capacity_summary()
    limits = [
        ("Max upload size", f"{SETTINGS.max_file_size_mb} MB"),
        ("Max rows per table", f"{SETTINGS.max_rows:,}"),
        (
            "Free RAM detected",
            f"{cap['ram_mb']:,} MB" if cap["ram_mb"] else "unknown",
        ),
        (
            "Safe CSV size here",
            f"~{cap['safe_mb']['.csv']:.0f} MB",
        ),
        (
            "Safe Excel size here",
            f"~{cap['safe_mb']['.xlsx']:.0f} MB",
        ),
        ("Allowed formats", ", ".join(SETTINGS.allowed_extensions)),
        ("Max Excel sheets", str(SETTINGS.max_sheets)),
        ("Preview rows", str(SETTINGS.preview_rows)),
        ("Max insights", str(SETTINGS.max_insights)),
        ("Chart categories", str(SETTINGS.max_chart_categories)),
        ("Agent steps", str(SETTINGS.agent_max_iterations)),
        ("Outlier method", f"IQR × {SETTINGS.outlier_iqr_multiplier}"),
        ("OCR for scanned PDFs", "enabled" if SETTINGS.ocr_enabled else "disabled"),
    ]
    st.table({"Setting": [x[0] for x in limits], "Value": [x[1] for x in limits]})
    st.caption(
        "Uploads that need more RAM than the host has are refused with a clear message, so "
        "numbers are never produced from a half-loaded file. Large exports can be split by "
        "rows or columns to fit."
    )

    st.markdown("### Access control")
    if get_admin_pin():
        st.markdown(
            f"{pill('PIN lock enabled', 'green')} Visitors must enter the admin PIN to open this app.",
            unsafe_allow_html=True,
        )
        st.caption(
            "The PIN is read from the host environment (DATAMIND_PIN) and is never stored in the repo."
        )
        if st.button("🔒 Lock this session", width="stretch", on_click=lock_app):
            pass
    else:
        st.markdown(
            f"{pill('Open access', 'amber')} No admin PIN configured.",
            unsafe_allow_html=True,
        )
        st.caption("Set DATAMIND_PIN on the host (or in .env locally) to require a PIN before the app opens.")

    st.markdown("### Sample datasets")
    cols = st.columns(len(SAMPLE_FILES))
    for idx, label in enumerate(SAMPLE_FILES):
        with cols[idx]:
            if st.button(label.split(" (")[0], key=f"settings_sample_{idx}", width="stretch"):
                with st.spinner("Loading…"):
                    loaded = load_sample(label)
                if loaded:
                    st.success(f"Loaded {loaded.name}")

    st.markdown("### Session")
    datasets = registry().all()
    st.markdown(f"- Datasets loaded: **{len(datasets)}**")
    for ds in datasets:
        marker = " (active)" if ds.id == registry().active_id else ""
        st.caption(f"• {ds.name} — {ds.rows:,}×{ds.columns}{marker}")

    col_a, col_b = st.columns(2)
    with col_a:
        if st.button("🧹 Clear caches", width="stretch"):
            st.session_state.insights_cache = {}
            st.session_state.dashboard_cache = {}
            st.session_state.report_cache = {}
            st.success("Caches cleared.")
    with col_b:
        if st.button("🗑️ Reset session", type="primary", width="stretch", on_click=reset_session):
            pass

    st.markdown("---")
    st.caption(
        f"DataMind AI v{SETTINGS.version} · calculations with pandas & DuckDB · "
        "files are processed locally and never uploaded unless an LLM provider is enabled."
    )
