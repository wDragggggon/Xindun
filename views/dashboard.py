from __future__ import annotations

import math

import pandas as pd
import streamlit as st

from components.encounter_filters import render_encounter_filters
from components.header import render_header, section_header
from components.patient_navigation import navigate_to_patient_page
from services.workbook_data import get_encounter_dataframe, get_metrics


ROWS_PER_PAGE = 12


def _render_metrics(metrics: dict) -> None:
    with st.container(horizontal=True):
        st.metric(
            "患者总数",
            metrics["patient_count"],
            "按 regno 去重",
            delta_color="off",
            delta_arrow="off",
            icon=":material/groups:",
            border=True,
        )
        st.metric(
            "就诊记录数",
            metrics["encounter_count"],
            "按 regno + admno 区分",
            delta_color="blue",
            delta_arrow="off",
            icon=":material/assignment:",
            border=True,
        )
        st.metric(
            "多次就诊患者",
            metrics["multi_visit_patient_count"],
            "存在多个 admno",
            delta_color="orange",
            delta_arrow="off",
            icon=":material/repeat:",
            border=True,
        )
        st.metric(
            "目标事件记录",
            metrics["target_event_count"],
            "工作簿 label=1",
            delta_color="red",
            delta_arrow="off",
            icon=":material/notification_important:",
            border=True,
        )
        st.metric(
            "手术 / 介入有记录",
            metrics["surgery_record_count"],
            "仅统计工作簿非空字段",
            delta_color="green",
            delta_arrow="off",
            icon=":material/medical_services:",
            border=True,
        )
        st.metric(
            "模型风险分层",
            "暂无",
            "未发现可验证模型字段",
            delta_color="gray",
            delta_arrow="off",
            icon=":material/help:",
            border=True,
        )


def _render_legend() -> None:
    st.markdown(
        """
        <div class="risk-legend" role="note" aria-label="风险等级颜色图例">
          <strong>风险图例</strong>
          <span class="risk-badge risk-HIGH">高风险</span>
          <span class="risk-badge risk-MEDIUM">中风险</span>
          <span class="risk-badge risk-LOW">低风险</span>
          <span class="risk-badge risk-UNKNOWN">无法判断</span>
          <span>当前工作簿没有模型风险与预测时间字段，因此实际记录均以灰色“无法判断”呈现。</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _sort_frame(frame: pd.DataFrame, mode: str) -> pd.DataFrame:
    sorted_frame = frame.copy()
    if mode == "入院时间（新到旧）":
        return sorted_frame.sort_values("admission_datetime", ascending=False, na_position="last")
    if mode == "年龄（高到低）":
        return sorted_frame.sort_values(["age", "admission_datetime"], ascending=[False, False], na_position="last")
    if mode == "患者编号":
        return sorted_frame.sort_values(["regno", "admno"], ascending=True)
    rank = {"HIGH": 0, "MEDIUM": 1, "LOW": 2, "UNKNOWN": 3}
    sorted_frame["_risk_rank"] = sorted_frame["risk_level"].map(rank).fillna(3)
    return sorted_frame.sort_values(
        ["_risk_rank", "admission_datetime", "cutoff_datetime"],
        ascending=[True, False, False],
        na_position="last",
    ).drop(columns="_risk_rank")


def _display_table(page_frame: pd.DataFrame) -> None:
    display = pd.DataFrame(
        {
            "患者编号": page_frame["regno"],
            "就诊编号": page_frame["admno"],
            "年龄": page_frame["age"].astype("Int64"),
            "性别": page_frame["gender"],
            "入院 / 就诊时间": page_frame["admission_time"],
            "主要诊断": page_frame["diagnosis"],
            "风险等级": page_frame["risk_label"].map(lambda value: f"⚪ {value}"),
            "预测 / 可能发生时间": page_frame["prediction_time"],
            "当前状态 / 结局": page_frame["outcome"],
            "数据窗口截止": page_frame["cutoff_time"],
        }
    ).reset_index(drop=True)
    styled = display.style.map(
        lambda _: "color:#66788A;font-weight:600;background-color:#F1F4F6",
        subset=["风险等级", "预测 / 可能发生时间"],
    )
    event = st.dataframe(
        styled,
        hide_index=True,
        height="content",
        width="stretch",
        key="dashboard_patient_table",
        on_select="rerun",
        selection_mode="single-row",
        placeholder="暂无记录",
        row_height=42,
        column_config={
            "患者编号": st.column_config.TextColumn("患者编号", pinned=True, width="medium"),
            "就诊编号": st.column_config.TextColumn("就诊编号", pinned=True, width="medium"),
            "年龄": st.column_config.NumberColumn("年龄", format="%d 岁", width="small"),
            "性别": st.column_config.TextColumn("性别", width="small"),
            "入院 / 就诊时间": st.column_config.TextColumn("入院 / 就诊时间", width="medium"),
            "主要诊断": st.column_config.TextColumn("主要诊断", width="large"),
            "风险等级": st.column_config.TextColumn("风险等级", width="medium"),
            "预测 / 可能发生时间": st.column_config.TextColumn("预测 / 可能发生时间", width="medium"),
            "当前状态 / 结局": st.column_config.TextColumn("当前状态 / 结局", width="large"),
            "数据窗口截止": st.column_config.TextColumn("数据窗口截止", width="medium"),
        },
    )
    if event.selection.rows:
        row_index = int(event.selection.rows[0])
        encounter_key = page_frame.iloc[row_index]["encounter_key"]
        navigate_to_patient_page("病情详情", encounter_key)
        st.rerun()


def render() -> None:
    render_header(
        "急诊概览",
        "汇总上传工作簿中的真实患者与就诊记录。选择表格任意行可直接打开对应患者、对应就诊的病情详情。",
    )
    try:
        with st.skeleton(height=130):
            metrics = get_metrics()
            frame = get_encounter_dataframe()
    except (FileNotFoundError, ImportError, ValueError) as error:
        st.error(f"患者工作簿加载失败：{error}", icon=":material/error:")
        return

    _render_metrics(metrics)
    st.caption(
        f"数据来源：{metrics['source_file']}｜运行时 Excel 只读｜当前统计单位同时区分患者（regno）与就诊（admno）"
    )

    section_header("患者基本情况")
    _render_legend()
    filtered = render_encounter_filters(frame, prefix="dashboard", expanded=False)
    if filtered.empty:
        st.warning("没有符合当前组合条件的就诊记录，请调整或清除筛选条件。", icon=":material/search_off:")
        return

    sort_col, count_col = st.columns([1, 2], vertical_alignment="bottom")
    sort_mode = sort_col.selectbox(
        "排序方式",
        ["风险等级优先", "入院时间（新到旧）", "年龄（高到低）", "患者编号"],
        key="dashboard_sort_mode",
    )
    count_col.caption(
        f"筛选后 {len(filtered)} 条就诊记录。风险等级均无法判断时，“风险等级优先”会按入院时间与窗口截止时间排序。"
    )
    sorted_frame = _sort_frame(filtered, sort_mode).reset_index(drop=True)
    total_pages = max(1, math.ceil(len(sorted_frame) / ROWS_PER_PAGE))
    if st.session_state.get("dashboard_page", 1) > total_pages:
        st.session_state.dashboard_page = total_pages

    table_slot = st.container()
    with st.container(horizontal=True, horizontal_alignment="right"):
        page = st.pagination(
            total_pages,
            max_visible_pages=7,
            key="dashboard_page",
            persist_state="session",
        )
    start = (page - 1) * ROWS_PER_PAGE
    page_frame = sorted_frame.iloc[start : start + ROWS_PER_PAGE].reset_index(drop=True)
    with table_slot:
        _display_table(page_frame)
        st.caption("操作提示：鼠标点击或使用键盘聚焦并选择任意行，即可打开该条就诊记录的病情详情。")
