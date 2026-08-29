from __future__ import annotations

import streamlit as st

from components.cards import render_kpi_card
from components.charts import (
    prediction_review_chart,
    prediction_risk_distribution_chart,
    prediction_time_window_chart,
)
from components.header import render_header, section_header
from services.cohort_overview import get_patient_overview
from services.prediction_api import get_prediction_overview


def _percent(value: float) -> str:
    return f"{value * 100:.1f}%"


def _render_risk_overview() -> None:
    overview = get_prediction_overview()
    if not overview["available"]:
        st.warning(overview["reason"])
        return

    if overview["invalid_record_count"]:
        st.warning(f"有 {overview['invalid_record_count']} 条记录未纳入本次统计。")

    high_count = next(
        row["count"] for row in overview["risk_distribution"] if row["key"] == "HIGH"
    )
    cols = st.columns(4)
    with cols[0]:
        render_kpi_card("已纳入评估", overview["total"], "当前人数", "评")
    with cols[1]:
        render_kpi_card(
            "14天内需重点关注",
            overview["predicted_positive_count"],
            f"占比 {_percent(overview['predicted_positive_rate'])}",
            "破",
            "#D64545",
            "#FCEAEA",
        )
    with cols[2]:
        render_kpi_card(
            "高风险患者",
            high_count,
            "需优先关注",
            "高",
            "#D64545",
            "#FCEAEA",
        )
    with cols[3]:
        render_kpi_card(
            "待复核比例",
            _percent(overview["review_rate"]),
            f"{overview['review_count']} / {overview['total']} 人",
            "核",
            "#D9912B",
            "#FFF4DE",
        )

    section_header("风险分布")
    time_col, risk_col, review_col = st.columns(3)
    with time_col:
        with st.container(border=True):
            st.markdown("#### 可能发生时间")
            if overview["time_window_distribution"]:
                st.plotly_chart(
                    prediction_time_window_chart(overview["time_window_distribution"]),
                    width="stretch",
                    config={"displayModeBar": False},
                )
            else:
                st.info("暂无需重点关注的记录。")

    with risk_col:
        with st.container(border=True):
            st.markdown("#### 风险等级")
            st.plotly_chart(
                prediction_risk_distribution_chart(overview["risk_distribution"]),
                width="stretch",
                config={"displayModeBar": False},
            )

    with review_col:
        with st.container(border=True):
            st.markdown("#### 复核情况")
            st.plotly_chart(
                prediction_review_chart(overview["review_distribution"]),
                width="stretch",
                config={"displayModeBar": False},
            )


def _render_patient_table() -> None:
    try:
        overview = get_patient_overview()
    except (FileNotFoundError, ImportError, ValueError) as error:
        st.warning(f"患者基本情况暂不可用：{error}")
        return

    table = overview["table"]
    total = int(overview["total"])
    section_header(f"患者基本情况（共 {total} 人）")
    if table.empty:
        st.info("当前数据表中没有可展示的患者记录。")
        return

    rows_per_page = 15
    total_pages = max(1, (total + rows_per_page - 1) // rows_per_page)
    if st.session_state.get("cohort_table_page", 1) > total_pages:
        st.session_state.cohort_table_page = total_pages

    table_slot = st.empty()
    page = st.pagination(
        total_pages,
        max_visible_pages=7,
        key="cohort_table_page",
        persist_state="session",
    )

    start = (page - 1) * rows_per_page
    page_table = table.iloc[start : start + rows_per_page]
    table_slot.dataframe(
        page_table,
        hide_index=True,
        width="stretch",
        height=560,
        key="cohort_patient_table",
        column_config={
            "患者编号": st.column_config.TextColumn("患者编号", pinned=True),
            "年龄（岁）": st.column_config.NumberColumn("年龄（岁）", format="%d"),
            "性别": st.column_config.TextColumn("性别", width="small"),
            "科室": st.column_config.TextColumn("科室", width="medium"),
            "主要诊断": st.column_config.TextColumn("主要诊断", width="large"),
            "LVEF": st.column_config.TextColumn("LVEF", width="medium"),
        },
    )


def render() -> None:
    render_header("急诊概览")
    _render_risk_overview()
    _render_patient_table()
