"""Visual design system for DataMind AI.

The app ships its own theme rather than relying on the default Streamlit look:
an indigo → violet → cyan palette, an animated gradient hero, hover lifts on
every interactive surface and restrained entrance animations.  Everything is
plain CSS injected once per run, so it survives Streamlit reruns and degrades
gracefully when the visitor prefers reduced motion.
"""
from __future__ import annotations

import streamlit as st

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Plus+Jakarta+Sans:wght@600;700;800&display=swap');

:root {
  --dm-primary: #6366f1;
  --dm-primary-dark: #4f46e5;
  --dm-deep: #4338ca;
  --dm-violet: #8b5cf6;
  --dm-cyan: #06b6d4;
  --dm-pink: #ec4899;
  --dm-bg: #f5f6fb;
  --dm-card: #ffffff;
  --dm-border: #e6e8f2;
  --dm-text: #0b1220;
  --dm-muted: #64748b;
  --dm-success: #059669;
  --dm-warning: #d97706;
  --dm-danger: #dc2626;
  --dm-radius: 18px;
  --dm-ring: rgba(99, 102, 241, 0.32);
  --dm-shadow-sm: 0 1px 2px rgba(15, 23, 42, 0.05);
  --dm-shadow-md: 0 14px 34px -18px rgba(30, 41, 59, 0.32);
  --dm-shadow-lg: 0 28px 64px -30px rgba(67, 56, 202, 0.55);
}

html, body, [class*="css"] {
  font-family: 'Inter', 'Segoe UI', system-ui, -apple-system, sans-serif;
}

h1, h2, h3, h4, h5 {
  font-family: 'Plus Jakarta Sans', 'Inter', system-ui, sans-serif;
  color: var(--dm-text);
  letter-spacing: -0.025em;
}
h1 { font-weight: 800; }
h2 { font-weight: 700; font-size: 1.32rem; }
h3 { font-weight: 700; font-size: 1.08rem; }

.stApp {
  background-color: var(--dm-bg);
  background-image:
    radial-gradient(58% 46% at 6% -6%, rgba(99, 102, 241, 0.16), transparent 62%),
    radial-gradient(46% 42% at 98% 2%, rgba(6, 182, 212, 0.15), transparent 62%),
    radial-gradient(52% 44% at 50% 108%, rgba(236, 72, 153, 0.1), transparent 66%);
  background-attachment: fixed;
}

[data-testid="stHeader"] { background: transparent; }

.block-container {
  padding-top: 2.1rem;
  padding-bottom: 4rem;
  max-width: 1220px;
}

/* ---------- sidebar ---------- */
section[data-testid="stSidebar"] {
  background: linear-gradient(180deg, #ffffff 0%, #f6f7fd 100%);
  border-right: 1px solid var(--dm-border);
  box-shadow: 18px 0 48px -40px rgba(30, 41, 59, 0.55);
}
section[data-testid="stSidebar"] > div { padding-top: 1rem; }
section[data-testid="stSidebar"] .block-container { padding-top: 0.5rem; }

/* navigation radio → pills (works with old and new Streamlit DOM) */
section[data-testid="stSidebar"] div[role="radiogroup"] {
  display: flex;
  flex-direction: column;
  gap: 0.15rem;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label {
  width: 100%;
  padding: 0.5rem 0.75rem;
  border-radius: 11px;
  transition: background 0.2s ease, transform 0.2s ease, box-shadow 0.2s ease;
  cursor: pointer;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label:hover {
  background: rgba(99, 102, 241, 0.09);
  transform: translateX(3px);
}
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {
  background: linear-gradient(120deg, rgba(79, 70, 229, 0.15), rgba(6, 182, 212, 0.12));
  box-shadow: inset 3px 0 0 var(--dm-primary);
  transform: none;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) p {
  color: var(--dm-deep) !important;
  font-weight: 700;
}
/* hide the default radio dot - the pill itself shows selection */
section[data-testid="stSidebar"] div[role="radiogroup"] label > div:first-child:empty,
section[data-testid="stSidebar"] div[role="radiogroup"] label > span + div > div:first-child {
  display: none;
}

/* ---------- hero ---------- */
.dm-hero {
  position: relative;
  overflow: hidden;
  border-radius: 24px;
  padding: 2.35rem 2.5rem;
  color: #ffffff;
  margin-bottom: 1.5rem;
  background: linear-gradient(120deg, #4338ca 0%, #6366f1 30%, #8b5cf6 58%, #06b6d4 100%);
  background-size: 300% 300%;
  box-shadow: var(--dm-shadow-lg);
  animation: dm-gradient 18s ease-in-out infinite, dm-fade-up 0.6s ease both;
}
.dm-hero::before {
  content: "";
  position: absolute;
  inset: 0;
  background:
    radial-gradient(120% 90% at 88% 0%, rgba(255, 255, 255, 0.24), transparent 55%),
    radial-gradient(90% 80% at 0% 100%, rgba(6, 182, 212, 0.35), transparent 62%);
  pointer-events: none;
}
.dm-hero::after {
  content: "";
  position: absolute;
  right: -70px;
  top: -90px;
  width: 280px;
  height: 280px;
  border-radius: 50%;
  background: radial-gradient(circle at 32% 32%, rgba(255, 255, 255, 0.55), rgba(255, 255, 255, 0.08) 58%, transparent 72%);
  animation: dm-float 13s ease-in-out infinite;
  pointer-events: none;
}
.dm-hero > * { position: relative; z-index: 1; }
.dm-hero h1 {
  color: #ffffff;
  font-size: 2.1rem;
  margin: 0 0 0.4rem 0;
  font-weight: 800;
}
.dm-hero p {
  color: rgba(255, 255, 255, 0.94);
  font-size: 1rem;
  margin: 0;
  max-width: 760px;
  line-height: 1.58;
}
.dm-hero .dm-hero-tag {
  display: inline-block;
  background: rgba(255, 255, 255, 0.16);
  border: 1px solid rgba(255, 255, 255, 0.38);
  backdrop-filter: blur(6px);
  padding: 0.2rem 0.7rem;
  border-radius: 999px;
  font-size: 0.71rem;
  font-weight: 700;
  letter-spacing: 0.09em;
  text-transform: uppercase;
  margin-bottom: 0.85rem;
}

/* ---------- cards ---------- */
.dm-card {
  position: relative;
  background: var(--dm-card);
  border: 1px solid var(--dm-border);
  border-radius: var(--dm-radius);
  padding: 1.2rem 1.35rem;
  box-shadow: var(--dm-shadow-sm);
  height: 100%;
  transition: transform 0.28s cubic-bezier(0.2, 0.7, 0.2, 1), box-shadow 0.28s ease, border-color 0.28s ease;
}
.dm-card::before {
  content: "";
  position: absolute;
  left: 0;
  right: 0;
  top: 0;
  height: 3px;
  border-radius: var(--dm-radius) var(--dm-radius) 0 0;
  background: linear-gradient(90deg, var(--dm-primary), var(--dm-violet), var(--dm-cyan));
  opacity: 0;
  transition: opacity 0.28s ease;
}
.dm-card:hover {
  transform: translateY(-4px);
  box-shadow: var(--dm-shadow-md);
  border-color: rgba(99, 102, 241, 0.35);
}
.dm-card:hover::before { opacity: 1; }

.dm-insight {
  background: #ffffff;
  border: 1px solid var(--dm-border);
  border-left: 4px solid var(--dm-primary);
  border-radius: 14px;
  padding: 1rem 1.15rem;
  margin-bottom: 0.85rem;
  box-shadow: var(--dm-shadow-sm);
  transition: transform 0.25s ease, box-shadow 0.25s ease, border-color 0.25s ease;
}
.dm-insight:hover {
  transform: translateY(-3px);
  box-shadow: var(--dm-shadow-md);
}
.dm-insight.trend { border-left-color: var(--dm-cyan); }
.dm-insight.ranking { border-left-color: var(--dm-primary); }
.dm-insight.quality { border-left-color: var(--dm-warning); }
.dm-insight.outlier { border-left-color: var(--dm-danger); }
.dm-insight.correlation { border-left-color: var(--dm-violet); }
.dm-insight.distribution { border-left-color: #0891b2; }
.dm-insight.record { border-left-color: var(--dm-success); }

.dm-insight-title {
  font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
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
  color: #4b5563;
  background: #f1f3fa;
  padding: 0.22rem 0.55rem;
  border-radius: 6px;
  display: inline-block;
  margin-top: 0.45rem;
}

/* bordered Streamlit containers behave like feature cards.
   The generated classes differ between Streamlit releases, so both the
   locally-tested and the currently deployed hashes are listed; newer releases
   may expose a dedicated wrapper testid instead. */
div[data-testid="stVerticalBlockBorderWrapper"],
div[data-testid="stVerticalBlock"].st-emotion-cache-ox16rq,
div[data-testid="stVerticalBlock"].st-emotion-cache-9r4bfj {
  background: #ffffff;
  border: 1px solid var(--dm-border) !important;
  border-radius: var(--dm-radius) !important;
  box-shadow: var(--dm-shadow-sm);
  transition: transform 0.28s ease, box-shadow 0.28s ease, border-color 0.28s ease;
}
div[data-testid="stVerticalBlockBorderWrapper"]:hover,
div[data-testid="stVerticalBlock"].st-emotion-cache-ox16rq:hover,
div[data-testid="stVerticalBlock"].st-emotion-cache-9r4bfj:hover {
  transform: translateY(-4px);
  box-shadow: var(--dm-shadow-md);
  border-color: rgba(99, 102, 241, 0.4) !important;
}

/* ---------- pills / badges ---------- */
.dm-pill {
  display: inline-block;
  padding: 0.16rem 0.62rem;
  border-radius: 999px;
  font-size: 0.72rem;
  font-weight: 600;
  border: 1px solid transparent;
  transition: transform 0.2s ease, box-shadow 0.2s ease;
}
.dm-pill:hover { transform: translateY(-1px); }
.dm-pill.green { background: #dcfce7; color: #166534; border-color: #bbf7d0; }
.dm-pill.amber { background: #fef3c7; color: #92400e; border-color: #fde68a; }
.dm-pill.red   { background: #fee2e2; color: #991b1b; border-color: #fecaca; }
.dm-pill.blue  { background: #e0e7ff; color: #3730a3; border-color: #c7d2fe; }
.dm-pill.gray  { background: #f1f5f9; color: #475569; border-color: #e2e8f0; }

/* ---------- metrics ---------- */
div[data-testid="stMetric"] {
  position: relative;
  overflow: hidden;
  background: linear-gradient(180deg, #ffffff 0%, #fbfcff 100%);
  border: 1px solid var(--dm-border);
  border-radius: 16px;
  padding: 0.9rem 0.95rem 0.85rem;
  box-shadow: var(--dm-shadow-sm);
  transition: transform 0.25s ease, box-shadow 0.25s ease, border-color 0.25s ease;
}
div[data-testid="stMetric"]::before {
  content: "";
  position: absolute;
  left: 0;
  right: 0;
  top: 0;
  height: 3px;
  background: linear-gradient(90deg, var(--dm-primary), var(--dm-cyan));
  opacity: 0.55;
}
div[data-testid="stMetric"]:hover {
  transform: translateY(-3px);
  box-shadow: var(--dm-shadow-md);
  border-color: rgba(99, 102, 241, 0.4);
}
div[data-testid="stMetricLabel"] p {
  font-size: 0.74rem !important;
  color: var(--dm-muted) !important;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
}
div[data-testid="stMetricValue"] {
  font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
  font-size: 1.34rem !important;
  font-weight: 800 !important;
  color: var(--dm-text) !important;
  letter-spacing: -0.02em;
  line-height: 1.18;
}
/* long values (big totals, date ranges) wrap instead of being cut off */
div[data-testid="stMetricValue"],
div[data-testid="stMetricValue"] > div,
div[data-testid="stMetricValue"] .stMarkdownEllipsis,
div[data-testid="stMetricValue"] p {
  white-space: normal !important;
  overflow: visible !important;
  text-overflow: clip !important;
  line-height: 1.18 !important;
  max-width: 100% !important;
}
div[data-testid="stMetricValue"] p { margin: 0; overflow-wrap: anywhere; }

/* ---------- buttons ---------- */
.stButton > button,
.stDownloadButton > button,
.stFormSubmitButton > button {
  border-radius: 12px;
  font-weight: 600;
  border: 1px solid var(--dm-border);
  background: #ffffff;
  color: var(--dm-text);
  transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease,
              background 0.25s ease, color 0.2s ease;
}
.stButton > button:hover,
.stDownloadButton > button:hover,
.stFormSubmitButton > button:hover {
  transform: translateY(-2px);
  border-color: var(--dm-primary);
  color: var(--dm-primary-dark);
  box-shadow: 0 12px 26px -16px rgba(79, 70, 229, 0.65);
}
.stButton > button:active,
.stDownloadButton > button:active,
.stFormSubmitButton > button:active {
  transform: translateY(0) scale(0.99);
}
.stButton > button:focus-visible,
.stDownloadButton > button:focus-visible,
.stFormSubmitButton > button:focus-visible {
  outline: none;
  box-shadow: 0 0 0 3px var(--dm-ring);
}
.stButton > button[kind="primary"],
.stButton > button[kind="primaryFormSubmit"],
.stDownloadButton > button[kind="primary"],
.stFormSubmitButton > button[kind="primary"],
.stFormSubmitButton > button[kind="primaryFormSubmit"] {
  background-image: linear-gradient(120deg, #4f46e5 0%, #6366f1 52%, #8b5cf6 100%);
  background-size: 180% 100%;
  background-position: 0% 50%;
  border: none;
  color: #ffffff;
  box-shadow: 0 14px 28px -16px rgba(79, 70, 229, 0.85);
}
.stButton > button[kind="primary"]:hover,
.stButton > button[kind="primaryFormSubmit"]:hover,
.stDownloadButton > button[kind="primary"]:hover,
.stFormSubmitButton > button[kind="primary"]:hover,
.stFormSubmitButton > button[kind="primaryFormSubmit"]:hover {
  background-position: 100% 50%;
  color: #ffffff;
  box-shadow: 0 20px 38px -18px rgba(79, 70, 229, 0.95);
}

/* ---------- inputs ---------- */
div[data-baseweb="input"],
div[data-baseweb="textarea"],
div[data-baseweb="select"] > div {
  border-radius: 12px !important;
  border-color: var(--dm-border) !important;
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}
div[data-baseweb="input"]:focus-within,
div[data-baseweb="textarea"]:focus-within,
div[data-baseweb="select"] > div:focus-within {
  border-color: var(--dm-primary) !important;
  box-shadow: 0 0 0 3px var(--dm-ring);
}
div[data-baseweb="input"]:hover,
div[data-baseweb="textarea"]:hover,
div[data-baseweb="select"] > div:hover {
  border-color: rgba(99, 102, 241, 0.55) !important;
}

/* ---------- tabs ---------- */
div[data-baseweb="tab-list"],
div[role="tablist"] {
  gap: 0.3rem;
  background: #eceefa;
  padding: 0.3rem;
  border-radius: 14px;
  border-bottom: none;
}
button[data-baseweb="tab"],
div[data-testid="stTab"][role="tab"] {
  border-radius: 10px;
  padding: 0.45rem 0.95rem;
  color: #475569;
  transition: background 0.2s ease, color 0.2s ease, box-shadow 0.2s ease;
}
button[data-baseweb="tab"]:hover,
div[data-testid="stTab"][role="tab"]:hover { background: rgba(99, 102, 241, 0.12); }
button[data-baseweb="tab"][aria-selected="true"],
div[data-testid="stTab"][role="tab"][aria-selected="true"] {
  background: #ffffff;
  color: var(--dm-deep);
  box-shadow: var(--dm-shadow-sm);
}
button[data-baseweb="tab"][aria-selected="true"] p,
div[data-testid="stTab"][role="tab"][aria-selected="true"] p { font-weight: 700; }
div[data-baseweb="tab-highlight"],
div[data-baseweb="tab-border"] { display: none; }

/* ---------- expander ---------- */
div[data-testid="stExpander"] details {
  border: 1px solid var(--dm-border);
  border-radius: 14px;
  background: #ffffff;
  overflow: hidden;
  transition: border-color 0.25s ease, box-shadow 0.25s ease;
}
div[data-testid="stExpander"] details:hover {
  border-color: rgba(99, 102, 241, 0.4);
  box-shadow: var(--dm-shadow-sm);
}
div[data-testid="stExpander"] summary { font-weight: 600; }

/* ---------- chat ---------- */
div[data-testid="stChatMessage"] {
  background: #ffffff;
  border: 1px solid var(--dm-border);
  border-radius: 16px;
  padding: 0.9rem 1.05rem;
  margin-bottom: 0.65rem;
  box-shadow: var(--dm-shadow-sm);
  animation: dm-fade-up 0.35s ease both;
  transition: border-color 0.25s ease, box-shadow 0.25s ease;
}
div[data-testid="stChatMessage"]:hover {
  border-color: rgba(99, 102, 241, 0.35);
  box-shadow: var(--dm-shadow-md);
}
div[data-testid="stChatInput"] {
  border-radius: 16px;
  border: 1px solid var(--dm-border);
  background: #ffffff;
  box-shadow: var(--dm-shadow-sm);
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}
div[data-testid="stChatInput"]:focus-within {
  border-color: var(--dm-primary);
  box-shadow: 0 0 0 3px var(--dm-ring);
}
.dm-trace {
  font-size: 0.78rem;
  color: var(--dm-muted);
  background: #f7f8fd;
  border: 1px dashed var(--dm-border);
  border-radius: 10px;
  padding: 0.5rem 0.7rem;
  margin-top: 0.5rem;
}

/* ---------- upload ---------- */
div[data-testid="stFileUploaderDropzone"] {
  background: linear-gradient(150deg, rgba(99, 102, 241, 0.07), rgba(6, 182, 212, 0.06));
  border: 1.5px dashed rgba(99, 102, 241, 0.45);
  border-radius: 16px;
  transition: border-color 0.25s ease, background 0.25s ease, box-shadow 0.25s ease, transform 0.25s ease;
}
div[data-testid="stFileUploaderDropzone"]:hover {
  border-color: var(--dm-primary);
  background: linear-gradient(150deg, rgba(99, 102, 241, 0.13), rgba(6, 182, 212, 0.1));
  box-shadow: 0 0 0 4px rgba(99, 102, 241, 0.1);
  transform: translateY(-1px);
}

/* ---------- dataframes & tables ---------- */
div[data-testid="stDataFrame"] {
  border-radius: 14px;
  overflow: hidden;
  border: 1px solid var(--dm-border);
  box-shadow: var(--dm-shadow-sm);
}
div[data-testid="stTable"] table { border-radius: 12px; overflow: hidden; }

/* ---------- notices ---------- */
.dm-notice {
  display: flex;
  gap: 0.85rem;
  align-items: flex-start;
  background: #ffffff;
  border: 1px solid var(--dm-border);
  border-radius: 16px;
  padding: 1rem 1.15rem;
  box-shadow: var(--dm-shadow-sm);
  transition: transform 0.25s ease, box-shadow 0.25s ease;
}
.dm-notice:hover { transform: translateY(-2px); box-shadow: var(--dm-shadow-md); }
.dm-notice.info    { border-left: 4px solid var(--dm-primary); }
.dm-notice.warn    { border-left: 4px solid var(--dm-warning); }
.dm-notice.danger  { border-left: 4px solid var(--dm-danger); }
.dm-notice.success { border-left: 4px solid var(--dm-success); }
.dm-notice-icon {
  font-size: 1.25rem;
  line-height: 1.4;
}
.dm-notice-title {
  font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
  font-weight: 700;
  font-size: 0.95rem;
  color: var(--dm-text);
  margin-bottom: 0.2rem;
}
.dm-notice-body {
  font-size: 0.87rem;
  color: var(--dm-muted);
  line-height: 1.55;
}
.dm-notice-body b { color: #334155; }

/* ---------- misc ---------- */
.dm-divider { height: 1px; background: var(--dm-border); margin: 1rem 0; }
.dm-muted { color: var(--dm-muted); font-size: 0.86rem; }
.dm-brand {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
  font-weight: 800;
  font-size: 1.14rem;
  color: var(--dm-text);
  letter-spacing: -0.03em;
  margin-bottom: 0.15rem;
}
.dm-brand-mark {
  width: 34px;
  height: 34px;
  border-radius: 10px;
  background: linear-gradient(135deg, #4f46e5 0%, #8b5cf6 50%, #06b6d4 100%);
  background-size: 160% 160%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: #ffffff;
  font-size: 0.98rem;
  font-weight: 800;
  box-shadow: 0 10px 20px -12px rgba(79, 70, 229, 0.95);
  transition: transform 0.4s cubic-bezier(0.2, 0.7, 0.2, 1), box-shadow 0.4s ease;
  animation: dm-gradient 12s ease-in-out infinite;
}
.dm-brand:hover .dm-brand-mark {
  transform: rotate(-8deg) scale(1.07);
  box-shadow: 0 14px 26px -12px rgba(79, 70, 229, 1);
}
.dm-brand-sub { font-size: 0.74rem; color: var(--dm-muted); margin-bottom: 0.95rem; }

.dm-empty {
  text-align: center;
  padding: 3rem 1rem;
  color: var(--dm-muted);
}
.dm-empty-icon {
  font-size: 2.5rem;
  margin-bottom: 0.6rem;
  display: inline-block;
  animation: dm-bob 3.8s ease-in-out infinite;
}
.dm-empty h3 { margin-bottom: 0.25rem; }

/* ---------- scrollbars ---------- */
::-webkit-scrollbar { width: 10px; height: 10px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb {
  background: #c7cbe0;
  border-radius: 999px;
  border: 2px solid transparent;
  background-clip: content-box;
}
::-webkit-scrollbar-thumb:hover {
  background: #a5abc9;
  background-clip: content-box;
}

/* ---------- keyframes ---------- */
@keyframes dm-gradient {
  0%   { background-position: 0% 50%; }
  50%  { background-position: 100% 50%; }
  100% { background-position: 0% 50%; }
}
@keyframes dm-float {
  0%, 100% { transform: translate3d(0, 0, 0) scale(1); }
  50%      { transform: translate3d(-18px, 20px, 0) scale(1.07); }
}
@keyframes dm-fade-up {
  from { opacity: 0; transform: translateY(14px); }
  to   { opacity: 1; transform: translateY(0); }
}
@keyframes dm-bob {
  0%, 100% { transform: translateY(0); }
  50%      { transform: translateY(-7px); }
}

/* ---------- accessibility ---------- */
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: 0.001ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.001ms !important;
    scroll-behavior: auto !important;
  }
}

@media (max-width: 780px) {
  .dm-hero { padding: 1.7rem 1.4rem; }
  .dm-hero h1 { font-size: 1.65rem; }
  .block-container { padding-top: 1.2rem; }
}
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


def notice(title: str, body: str, variant: str = "info", icon: str = "💡") -> None:
    """A card-style callout that matches the theme (variants: info/warn/danger/success)."""
    st.markdown(
        f'<div class="dm-notice {variant}">'
        f'<div class="dm-notice-icon">{icon}</div>'
        f"<div><div class=\"dm-notice-title\">{title}</div>"
        f'<div class="dm-notice-body">{body}</div></div>'
        f"</div>",
        unsafe_allow_html=True,
    )
