from __future__ import annotations

import streamlit as st

from config import PAGE_OPTIONS
from services.data_api import get_data_status


NAV_LABELS = {
    "科室驾驶舱": "▦  科室驾驶舱",
    "患者工作台": "◫  患者工作台",
    "临床智能体": "✦  临床智能体",
    "预警中心": "△  预警中心",
    "病例回放": "▶  病例回放",
}


def _set_navigation(page_name: str) -> None:
    st.session_state.active_page = page_name


def render_sidebar() -> str:
    data_status = get_data_status()
    with st.sidebar:
        st.markdown(
            """
            <div class="brand-wrap">
              <div class="brand-mark">心</div>
              <div class="brand-name">心盾智警</div>
              <div class="brand-en">CARDIAC RUPTURE<br>EARLY WARNING SYSTEM</div>
            </div>
            <div class="side-section">CLINICAL WORKSPACE</div>
            """,
            unsafe_allow_html=True,
        )
        pending = st.session_state.pop("pending_page", None)
        if pending in NAV_LABELS:
            st.session_state.active_page = pending
        current = st.session_state.get("active_page", PAGE_OPTIONS[0])
        if current not in PAGE_OPTIONS:
            current = PAGE_OPTIONS[0]
            st.session_state.active_page = current
        for page_name in PAGE_OPTIONS:
            st.button(
                NAV_LABELS[page_name],
                key=f"nav_{page_name}",
                type="primary" if page_name == current else "secondary",
                width="stretch",
                on_click=_set_navigation,
                args=(page_name,),
            )
        selected = current
        st.markdown(
            f"""
            <div class="side-status">
              <div class="side-status-row"><span><i class="status-dot"></i>System Status</span><strong>Online</strong></div>
              <div class="side-status-row"><span>Data Source</span><strong>SQLite Live</strong></div>
              <div class="side-status-row"><span>Encounters</span><strong>{data_status['total']:,}</strong></div>
              <div class="side-status-row"><span>Backend</span><strong>Read-only</strong></div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    return selected
