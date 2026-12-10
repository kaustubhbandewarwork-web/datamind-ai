"""Admin PIN gate.

The app is deployed publicly, so every visitor must unlock it with a PIN that
lives only in the host's environment (``DATAMIND_PIN``) — never in the repo.
When no PIN is configured (e.g. local development) the gate is disabled.
"""
from __future__ import annotations

import hmac
import os
import time

import streamlit as st

PIN_ENV = "DATAMIND_PIN"
MAX_ATTEMPTS = 5
LOCK_SECONDS = 60

_AUTH_KEY = "_auth_ok"
_FAILS_KEY = "_auth_fails"
_LOCK_KEY = "_auth_lock_until"

LOGIN_CSS = """
<style>
section[data-testid="stSidebar"],
[data-testid="stSidebarCollapsedControl"],
[data-testid="stToolbar"],
[data-testid="stDecoration"] {
  display: none !important;
}
[data-testid="stAppViewContainer"] .block-container {
  max-width: 1080px;
  padding-top: 4.5rem;
}
.dm-lock-card {
  background: #ffffff;
  border: 1px solid #e5e7eb;
  border-radius: 22px;
  padding: 2.2rem 2rem 1.4rem 2rem;
  box-shadow: 0 24px 60px -32px rgba(15, 23, 42, 0.45);
  text-align: center;
}
.dm-lock-icon {
  width: 68px; height: 68px;
  margin: 0 auto 1rem auto;
  border-radius: 20px;
  display: flex; align-items: center; justify-content: center;
  font-size: 2rem;
  background: linear-gradient(135deg, #4f46e5 0%, #8b5cf6 50%, #06b6d4 100%);
  box-shadow: 0 16px 32px -14px rgba(79, 70, 229, 0.85);
}
.dm-lock-card h2 {
  margin: 0 0 0.4rem 0;
  font-size: 1.5rem;
}
.dm-lock-card p {
  margin: 0 0 0.3rem 0;
  color: #64748b;
  font-size: 0.95rem;
  line-height: 1.55;
}
.dm-lock-foot {
  color: #94a3b8;
  font-size: 0.78rem;
  margin-top: 0.6rem;
}
</style>
"""


def get_admin_pin() -> str:
    """PIN from Streamlit secrets or the environment. Empty string = no lock."""
    secret = ""
    try:  # st.secrets raises when no secrets file exists
        secret = st.secrets.get(PIN_ENV, "")  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001 - missing secrets file is normal
        secret = ""
    return str(secret or os.getenv(PIN_ENV) or "").strip()


def verify_pin(entered: str, expected: str) -> bool:
    """Constant-time PIN comparison; an empty expected PIN never matches."""
    if not expected:
        return False
    return hmac.compare_digest((entered or "").strip(), expected)


def is_authenticated() -> bool:
    return bool(st.session_state.get(_AUTH_KEY))


def lock_app() -> None:
    """Forget the unlocked session (the button's rerun shows the PIN screen)."""
    for key in (_AUTH_KEY, _FAILS_KEY, _LOCK_KEY):
        st.session_state.pop(key, None)


def require_login() -> None:
    """Render the unlock screen and stop the script until the PIN is accepted."""
    expected = get_admin_pin()
    if not expected or is_authenticated():
        return

    st.markdown(LOGIN_CSS, unsafe_allow_html=True)

    _, middle, _ = st.columns([1, 1.25, 1])
    with middle:
        st.markdown(
            '<div class="dm-lock-card">'
            '<div class="dm-lock-icon">🔒</div>'
            "<h2>Private workspace</h2>"
            "<p>This DataMind AI workspace is protected. "
            "Enter the admin PIN to continue.</p>"
            "</div>",
            unsafe_allow_html=True,
        )

        now = time.time()
        lock_until = float(st.session_state.get(_LOCK_KEY, 0) or 0)

        if now < lock_until:
            remaining = int(lock_until - now) + 1
            st.error(f"Too many wrong attempts. Try again in {remaining}s.")
        else:
            with st.form("dm_admin_login", border=False):
                entered = st.text_input(
                    "Admin PIN",
                    type="password",
                    placeholder="Enter PIN",
                    label_visibility="collapsed",
                    autocomplete="current-password",
                )
                submitted = st.form_submit_button("Unlock", type="primary", width="stretch")

            if submitted:
                if verify_pin(entered, expected):
                    st.session_state[_AUTH_KEY] = True
                    st.session_state[_FAILS_KEY] = 0
                    st.session_state.pop(_LOCK_KEY, None)
                    st.rerun()
                else:
                    time.sleep(0.6)  # slow down guessing
                    fails = int(st.session_state.get(_FAILS_KEY, 0) or 0) + 1
                    st.session_state[_FAILS_KEY] = fails
                    if fails >= MAX_ATTEMPTS:
                        st.session_state[_FAILS_KEY] = 0
                        st.session_state[_LOCK_KEY] = now + LOCK_SECONDS
                        st.error(f"Too many wrong attempts. Locked for {LOCK_SECONDS} seconds.")
                    else:
                        left = MAX_ATTEMPTS - fails
                        st.error(f"Wrong PIN. {left} attempt{'s' if left != 1 else ''} left.")

        st.markdown(
            '<div class="dm-lock-foot">DataMind AI · private workspace</div>',
            unsafe_allow_html=True,
        )

    st.stop()
