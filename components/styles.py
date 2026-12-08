"""Visual design system for DataMind AI."""
from __future__ import annotations

import streamlit as st

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

:root {
  --dm-primary: #4f46e5;
  --dm-primary-dark: #4338ca;
  --dm-accent: #06b6d4;
  --dm-bg: #f8fafc;
  --dm-card: #ffffff;
  --dm-border: #e5e7eb;
  --dm-text: #0f172a;
  --dm-muted: #64748b;
  --dm-success: #059669;
  --dm-warning: #d97706;
  --dm-danger: #dc2626;
}

html, body, [class*="css"] {
  font-family: 'Inter', 'Segoe UI', system-ui, -apple-system, sans-serif;
}

.stApp {
  background: linear-gradient(180deg, #f8fafc 0%, #f1f5f9 100%);
}

/* ---------- sidebar ---------- */
section[data-testid="stSidebar"] {
  background: #ffffff;
  border-right: 1px solid var(--dm-border);
}
section[data-testid="stSidebar"] > div {
  padding-top: 1rem;
}
section[data-testid="stSidebar"] .block-container {
  padding-top: 0.5rem;
}

/* ---------- headings ---------- */
h1, h2, h3, h4 { color: var(--dm-text); letter-spacing: -0.02em; }
h1 { font-weight: 800; }
h2 { font-weight: 700; font-size: 1.35rem; }
h3 { font-weight: 600; font-size: 1.1rem; }

/* ---------- hero ---------- */
.dm-hero {
  background: linear-gradient(120deg, #4f46e5 0%, #6366f1 45%, #06b6d4 100%);
  border-radius: 20px;
  padding: 2.2rem 2.4rem;
  color: #ffffff;
  margin-bottom: 1.4rem;
  box-shadow: 0 18px 40px -18px rgba(79, 70, 229, 0.75);
  position: relative;
  overflow: hidden;
}
.dm-hero::after {
  content: "";
  position: absolute;
  right: -60px; top: -60px;
  width: 260px; height: 260px;
  background: radial-gradient(circle, rgba(255,255,255,0.28), transparent 70%);
}
.dm-hero h1 {
  color: #ffffff;
  font-size: 2.05rem;
  margin: 0 0 0.35rem 0;
  font-weight: 800;
}
.dm-hero p {
  color: rgba(255,255,255,0.92);
  font-size: 1rem;
  margin: 0;
  max-width: 720px;
  line-height: 1.55;
}
.dm-hero .dm-hero-tag {
  display: inline-block;
  background: rgba(255,255,255,0.18);
  border: 1px solid rgba(255,255,255,0.35);
  padding: 0.18rem 0.65rem;
  border-radius: 999px;
  font-size: 0.72rem;
  font-weight: 600;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  margin-bottom: 0.8rem;
}

/* ---------- cards ---------- */
.dm-card {
  background: var(--dm-card);
  border: 1px solid var(--dm-border);
  border-radius: 16px;
  padding: 1.15rem 1.3rem;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
  height: 100%;
}
.dm-card:hover { box-shadow: 0 8px 24px -12px rgba(15, 23, 42, 0.25); }

.dm-insight {
  background: #ffffff;
  border: 1px solid var(--dm-border);
  border-left: 4px solid var(--dm-primary);
  border-radius: 12px;
  padding: 1rem 1.15rem;
  margin-bottom: 0.8rem;
}
.dm-insight.trend { border-left-color: #06b6d4; }
.dm-insight.ranking { border-left-color: #4f46e5; }
.dm-insight.quality { border-left-color: #d97706; }
.dm-insight.outlier { border-left-color: #dc2626; }
.dm-insight.correlation { border-left-color: #7c3aed; }
.dm-insight.distribution { border-left-color: #0891b2; }
.dm-insight.record { border-left-color: #059669; }

.dm-insight-title {
  font-weight: 700;
  font-size: 0.98rem;
  color: var(--dm-text);
  margin-bottom: 0.3rem;
}
.dm-insight-fact { font-size: 0.92rem; color: #1e293b; line-height: 1.5; }
.dm-insight-sub { font-size: 0.84rem; color: var(--dm-muted); margin-top: 0.35rem; line-height: 1.45; }
.dm-calc {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 0.72rem;
  color: #64748b;
  background: #f1f5f9;
  padding: 0.2rem 0.5rem;
  border-radius: 6px;
  display: inline-block;
  margin-top: 0.4rem;
}

/* ---------- pills / badges ---------- */
.dm-pill {
  display: inline-block;
  padding: 0.15rem 0.6rem;
  border-radius: 999px;
  font-size: 0.72rem;
  font-weight: 600;
}
.dm-pill.green { background: #dcfce7; color: #166534; }
.dm-pill.amber { background: #fef3c7; color: #92400e; }
.dm-pill.red   { background: #fee2e2; color: #991b1b; }
.dm-pill.blue  { background: #e0e7ff; color: #3730a3; }
.dm-pill.gray  { background: #f1f5f9; color: #475569; }

/* ---------- metrics ---------- */
div[data-testid="stMetric"] {
  background: #ffffff;
  border: 1px solid var(--dm-border);
  border-radius: 14px;
  padding: 0.9rem 1rem;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
}
div[data-testid="stMetricLabel"] p {
  font-size: 0.78rem !important;
  color: var(--dm-muted) !important;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.04em;
}
div[data-testid="stMetricValue"] {
  font-size: 1.5rem !important;
  font-weight: 700 !important;
  color: var(--dm-text) !important;
}

/* ---------- buttons ---------- */
.stButton > button, .stDownloadButton > button {
  border-radius: 10px;
  font-weight: 600;
  border: 1px solid var(--dm-border);
  transition: all 0.15s ease;
}
.stButton > button:hover, .stDownloadButton > button:hover {
  border-color: var(--dm-primary);
  color: var(--dm-primary);
}
.stButton > button[kind="primary"], .stDownloadButton > button[kind="primary"] {
  background: linear-gradient(120deg, #4f46e5, #6366f1);
  border: none;
  color: white;
}
.stButton > button[kind="primary"]:hover, .stDownloadButton > button[kind="primary"]:hover {
  background: linear-gradient(120deg, #4338ca, #4f46e5);
  color: white;
}

/* ---------- chat ---------- */
div[data-testid="stChatMessage"] {
  background: #ffffff;
  border: 1px solid var(--dm-border);
  border-radius: 14px;
  padding: 0.85rem 1rem;
  margin-bottom: 0.6rem;
}
.dm-trace {
  font-size: 0.78rem;
  color: var(--dm-muted);
  background: #f8fafc;
  border: 1px dashed var(--dm-border);
  border-radius: 10px;
  padding: 0.5rem 0.7rem;
  margin-top: 0.5rem;
}

/* ---------- upload ---------- */
div[data-testid="stFileUploaderDropzone"] {
  background: #f8fafc;
  border: 1.5px dashed #c7d2fe;
  border-radius: 14px;
}
div[data-testid="stFileUploaderDropzone"]:hover {
  border-color: var(--dm-primary);
  background: #eef2ff;
}

/* ---------- misc ---------- */
.dm-divider { height: 1px; background: var(--dm-border); margin: 1rem 0; }
.dm-muted { color: var(--dm-muted); font-size: 0.86rem; }
.dm-brand {
  display: flex; align-items: center; gap: 0.6rem;
  font-weight: 800; font-size: 1.12rem; color: var(--dm-text);
  letter-spacing: -0.02em; margin-bottom: 0.15rem;
}
.dm-brand-mark {
  width: 32px; height: 32px; border-radius: 9px;
  background: linear-gradient(135deg, #4f46e5, #06b6d4);
  display: inline-flex; align-items: center; justify-content: center;
  color: white; font-size: 0.95rem; font-weight: 800;
}
.dm-brand-sub { font-size: 0.74rem; color: var(--dm-muted); margin-bottom: 0.9rem; }

.dm-empty {
  text-align: center;
  padding: 3rem 1rem;
  color: var(--dm-muted);
}
.dm-empty-icon { font-size: 2.4rem; margin-bottom: 0.5rem; }

div[data-testid="stDataFrame"] { border-radius: 12px; overflow: hidden; }
</style>
"""


def apply_styles() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def hero(title: str, subtitle: str, tag: str = "") -> None:
    tag_html = f'<div class="dm-hero-tag">{tag}</div>' if tag else ""
    st.markdown(
        f'<div class="dm-hero">{tag_html}<h1>{title}</h1><p>{subtitle}</p></div>',
        unsafe_allow_html=True,
    )


def pill(text: str, variant: str = "gray") -> str:
    return f'<span class="dm-pill {variant}">{text}</span>'


def empty_state(icon: str, title: str, message: str) -> None:
    st.markdown(
        f'<div class="dm-empty"><div class="dm-empty-icon">{icon}</div>'
        f"<h3>{title}</h3><p>{message}</p></div>",
        unsafe_allow_html=True,
    )
