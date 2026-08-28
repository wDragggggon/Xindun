from __future__ import annotations

import streamlit as st

from config import DEFAULT_WARD
from services.data_api import get_data_status


def render_header(title: str, subtitle: str, ward: str = DEFAULT_WARD) -> None:
    status = get_data_status()
    st.markdown(
        f"""
        <div class="page-header">
          <div>
            <div class="page-title">{title}</div>
            <div class="page-subtitle">{subtitle}</div>
          </div>
          <div class="header-meta">
            <span class="meta-pill">{ward}</span>
            <span class="meta-pill">{status['total']:,} 条就诊样本</span>
            <span class="meta-pill demo-pill">SQLITE · READ ONLY</span>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def section_header(title: str, note: str = "") -> None:
    st.markdown(
        f'<div class="section-head"><div class="section-title">{title}</div><div class="section-note">{note}</div></div>',
        unsafe_allow_html=True,
    )
