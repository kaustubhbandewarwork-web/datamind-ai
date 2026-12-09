"""
DataMind AI — Your Intelligent Data Analyst.

Run:
    streamlit run app.py
"""
from __future__ import annotations

import streamlit as st

from config import SETTINGS
from components import (
    chat_view,
    dashboard_view,
    home_view,
    insights_view,
    overview_view,
    report_view,
    settings_view,
)
from components.auth import require_login
from components.sidebar import render_sidebar
from components.state import init_state
from components.styles import apply_styles

st.set_page_config(
    page_title=f"{SETTINGS.app_name} · {SETTINGS.tagline}",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

apply_styles()
require_login()
init_state()

PAGE_RENDERERS = {
    "🏠 Home": home_view.render,
    "📊 Overview": overview_view.render,
    "💡 Insights": insights_view.render,
    "💬 Ask AI": chat_view.render,
    "📈 Dashboard": dashboard_view.render,
    "📄 Reports": report_view.render,
    "⚙️ Settings": settings_view.render,
}

page = render_sidebar()

# Guard against a stale page label in session state.
if page not in PAGE_RENDERERS:
    page = "🏠 Home"

PAGE_RENDERERS[page]()
