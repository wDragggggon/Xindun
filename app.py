from __future__ import annotations

import streamlit as st

from components.access import require_access
from components.sidebar import render_sidebar
from components.styles import inject_global_styles
from config import APP_NAME
from views import alert_center, case_replay, clinical_agent, dashboard, patient_workspace


st.set_page_config(
    page_title=f"{APP_NAME} · 临床协作平台",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_global_styles()

if not require_access():
    st.stop()

if "active_page" not in st.session_state:
    st.session_state.active_page = "科室驾驶舱"
if "selected_patient_id" not in st.session_state:
    st.session_state.selected_patient_id = None

page = render_sidebar()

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
    "科室驾驶舱": dashboard.render,
    "患者工作台": patient_workspace.render,
    "临床智能体": clinical_agent.render,
    "预警中心": alert_center.render,
    "病例回放": case_replay.render,
}

ROUTES.get(page, dashboard.render)()
