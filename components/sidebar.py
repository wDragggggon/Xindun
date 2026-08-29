from __future__ import annotations

import streamlit as st

from config import APP_NAME, PAGE_OPTIONS


def render_navigation() -> str:
    pending = st.session_state.pop("pending_page", None)
    if pending in PAGE_OPTIONS:
        st.session_state.active_page = pending

    current = st.session_state.get("active_page", PAGE_OPTIONS[0])
    if current not in PAGE_OPTIONS:
        current = PAGE_OPTIONS[0]
        st.session_state.active_page = current

    if st.session_state.get("top_nav_page") not in PAGE_OPTIONS or pending in PAGE_OPTIONS:
        st.session_state.top_nav_page = current

    with st.container(key="top_navigation"):
        brand_col, navigation_col = st.columns(
            [1, 5],
            gap="small",
            vertical_alignment="center",
        )
        with brand_col:
            st.markdown(
                f"""
                <div class="top-brand-wrap">
                  <div class="brand-mark">心</div>
                  <div>
                    <div class="top-brand-name">{APP_NAME}</div>
                    <div class="top-brand-sub">心脏破裂风险辅助评估</div>
                  </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with navigation_col:
            selected = st.segmented_control(
                "主导航",
                PAGE_OPTIONS,
                required=True,
                label_visibility="collapsed",
                key="top_nav_page",
                width="stretch",
            )

    st.session_state.active_page = selected
    return selected
