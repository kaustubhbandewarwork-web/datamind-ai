"""Conversational analyst page."""
from __future__ import annotations

import streamlit as st

from components.state import active, ask_agent, registry
from components.styles import empty_state, hero, pill
from config import SETTINGS
from dashboard.chart_generator import build_chart


SUGGESTIONS = {
    "table": [
        "Explain this dataset",
        "What are the top 5 rows by revenue?",
        "Show revenue by region",
        "Monthly trend of revenue",
        "How many missing values are there?",
        "Which category has the lowest profit?",
        "Compare North and South",
        "Find records where revenue > 100000",
        "kitne rows hain?",
    ],
    "document": [
        "What is this document about?",
        "Summarise the key points",
        "What are the recommendations?",
        "Search: revenue growth",
    ],
}


def _render_charts(message: dict) -> None:
    charts = message.get("charts") or []
    if not charts:
        return
    ds = registry().find_by_name(message.get("dataset", "")) or active()
    if ds is None:
        return
    for idx, spec in enumerate(charts):
        try:
            fig, meta = build_chart(ds, spec)
            st.plotly_chart(
                fig,
                width="stretch",
                key=f"chat_chart_{message.get('dataset', 'x')}_{idx}_{abs(hash(str(spec)))}",
            )
        except Exception as exc:  # noqa: BLE001
            st.caption(f"Chart could not be rendered: {exc}")


def _render_message(message: dict) -> None:
    role = message["role"]
    with st.chat_message(role, avatar="🧑‍💻" if role == "user" else "🤖"):
        st.markdown(message["content"])
        if role == "assistant":
            if message.get("error") and message.get("error") not in {"max iterations reached"}:
                if not str(message["error"]).startswith("provider:"):
                    st.caption(f"⚠️ {message['error']}")
            mode = message.get("mode")
            if mode:
                st.markdown(
                    pill("LLM agent" if mode == "llm" else "Local engine", "blue" if mode == "llm" else "gray"),
                    unsafe_allow_html=True,
                )
            _render_charts(message)
            trace = message.get("trace") or []
            if trace:
                with st.expander(f"🔍 How this was calculated ({len(trace)} tool call(s))"):
                    for step in trace:
                        status = "✅" if step.get("ok") else "❌"
                        args = step.get("args") or {}
                        arg_text = ", ".join(f"{k}={v}" for k, v in args.items()) if args else "—"
                        st.markdown(f"**{status} `{step.get('tool')}`** · {arg_text}")
                        if step.get("error"):
                            st.caption(step["error"])
                        elif step.get("result"):
                            st.json(step["result"], expanded=False)


def render() -> None:
    ds = active()
    if ds is None:
        hero("Ask AI", "Ask questions about your data in English, Hindi or Hinglish.")
        empty_state("💬", "No dataset yet", "Upload a file or load a sample first.")
        return

    llm = SETTINGS.llm
    subtitle = (
        f"Connected to {llm.provider} · {llm.model}. Numbers always come from local calculations."
        if llm.enabled
        else "Running in local analysis mode. Every answer is computed deterministically — no API key required."
    )
    hero(f"Ask AI · {ds.name}", subtitle, tag="Conversational analyst")

    if not st.session_state.messages:
        st.markdown("#### Try one of these")
        cols = st.columns(3)
        for idx, question in enumerate(SUGGESTIONS[ds.source_kind]):
            with cols[idx % 3]:
                if st.button(
                    question,
                    key=f"suggest_{idx}",
                    width="stretch",
                ):
                    ask_agent(question)
                    st.rerun()
        st.markdown("")

    for message in st.session_state.messages:
        _render_message(message)

    question = st.chat_input(
        "Ask anything about your data…",
        key="chat_question",
    )
    if question:
        ask_agent(question)
        st.rerun()

    with st.expander("ℹ️ What can I ask?"):
        st.markdown(
            "- Aggregations: *total revenue, average salary, how many rows?*\n"
            "- Rankings: *top 10 products, worst performing region*\n"
            "- Trends: *monthly sales trend, yearly growth*\n"
            "- Comparisons: *compare IT and HR, North vs South*\n"
            "- Filters: *customers with spend above 50000*\n"
            "- Quality: *missing values, duplicates, outliers*\n"
            "- Relationships: *is revenue correlated with profit?*\n"
            "- Charts: *plot revenue by category*\n"
            "- Reports: *export a PDF report*\n"
            "- Hinglish: *sabse zyada revenue kis city ka hai?*"
        )
        if not llm.enabled:
            st.caption(
                "Add GROQ_API_KEY, OPENAI_API_KEY or GEMINI_API_KEY to `.env` to unlock "
                "free-form explanations. Local mode still answers the questions above."
            )
