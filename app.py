from __future__ import annotations

import streamlit as st

from components.access import require_access
from components.sidebar import render_navigation
from components.styles import inject_global_styles
from config import APP_NAME
from views import clinical_agent, dashboard, patient_workspace


st.set_page_config(
    page_title=f"{APP_NAME} · 临床协作平台",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

inject_global_styles()

if not require_access():
    st.stop()

if "active_page" not in st.session_state:
    st.session_state.active_page = "急诊概览"
if "selected_patient_id" not in st.session_state:
    st.session_state.selected_patient_id = None

page = render_navigation()

if st.session_state.get("_last_rendered_page") != page:
    st.html(
        """
        <script>
          const main = document.querySelector('[data-testid="stMain"]');
          if (main) main.scrollTo({top: 0, left: 0, behavior: 'instant'});
        </script>
        """,
        unsafe_allow_javascript=True,
    )
    st.session_state._last_rendered_page = page

ROUTES = {
    "急诊概览": dashboard.render,
    "辅助诊断": clinical_agent.render,
    "病情详情": patient_workspace.render,
}

ROUTES.get(page, dashboard.render)()
