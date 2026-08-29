from __future__ import annotations

import html
import math

import pandas as pd
import streamlit as st

from components.encounter_filters import render_encounter_filters
from components.header import render_header, section_header
from components.patient_navigation import navigate_to_patient_page
from services.prediction_api import get_prediction_overview
from services.workbook_data import get_encounter_dataframe, get_metrics


ROWS_PER_PAGE = 12


def _render_metrics(metrics: dict, prediction_overview: dict) -> None:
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
        if prediction_overview.get("available"):
            st.metric(
                "有效模型结果",
                prediction_overview["total"],
                f"{prediction_overview['scope']} · 总体研判",
                delta_color="blue",
                delta_arrow="off",
                icon=":material/model_training:",
                border=True,
            )
        else:
            st.metric(
                "模型风险分层",
                "暂无",
                "未发现可验证模型结果",
                delta_color="gray",
                delta_arrow="off",
                icon=":material/help:",
                border=True,
            )


def _distribution_counts(rows: list[dict]) -> dict[str, int]:
    return {str(row.get("key")): int(row.get("count", 0)) for row in rows}


def _render_prediction_focus(prediction_overview: dict) -> None:
    section_header("模型研判重点")
    if not prediction_overview.get("available"):
        reason = html.escape(str(prediction_overview.get("reason", "暂无可验证模型结果。")))
        st.html(
            f"""
            <section class="model-focus-unavailable" role="status" aria-label="模型结果状态">
              <span class="material-symbols-rounded" aria-hidden="true">model_training</span>
              <div>
                <strong>暂未接入可验证的模型结果</strong>
                <p>{reason} 当前页面不会使用工作簿中的回顾性 label 或 cutoff_time 推导预测风险。</p>
              </div>
            </section>
            """
        )
        return

    risk_counts = _distribution_counts(prediction_overview.get("risk_distribution", []))
    review_count = int(prediction_overview.get("review_count", 0))
    positive_count = int(prediction_overview.get("predicted_positive_count", 0))
    total = int(prediction_overview.get("total", 0))
    review_rate = float(prediction_overview.get("review_rate", 0.0))
    positive_rate = float(prediction_overview.get("predicted_positive_rate", 0.0))
    source_file = html.escape(str(prediction_overview.get("source_file", "暂无记录")))
    scope = html.escape(str(prediction_overview.get("scope", "模型结果")))
    risk_rule = html.escape(str(prediction_overview.get("risk_rule", "")))
    review_rule = html.escape(str(prediction_overview.get("review_rule", "")))

    window_rows = prediction_overview.get("time_window_distribution", [])
    if window_rows:
        window_html = "".join(
            (
                '<span class="model-window-chip">'
                f'<span>{html.escape(str(row.get("label", "暂无记录")))}</span>'
                f'<strong>{int(row.get("count", 0))} 条</strong>'
                "</span>"
            )
            for row in window_rows
        )
    else:
        window_html = '<span class="model-window-empty">暂无预测发生时间窗记录</span>'

    st.html(
        f"""
        <section class="model-focus-panel" aria-labelledby="model-focus-title">
          <div class="model-focus-heading">
            <div>
              <span class="model-focus-kicker">MODEL PRIORITY OVERVIEW</span>
              <h3 id="model-focus-title">按研判优先级突出需要关注的数据</h3>
              <p>以下为模型结果文件的总体分布，不与当前患者列表强行关联。</p>
            </div>
            <span class="model-focus-scope">
              <span class="material-symbols-rounded" aria-hidden="true">verified</span>{scope}
            </span>
          </div>

          <div class="model-focus-grid">
            <article class="model-focus-card model-focus-card--review">
              <div class="model-focus-card-head">
                <span class="material-symbols-rounded" aria-hidden="true">priority_high</span>
                <span>最高优先级</span>
              </div>
              <strong class="model-focus-value">{review_count}</strong>
              <h4>建议重点复核</h4>
              <p>占有效结果 {review_rate:.1%}，需优先结合病历证据进行人工核对。</p>
            </article>

            <article class="model-focus-card model-focus-card--positive">
              <div class="model-focus-card-head">
                <span class="material-symbols-rounded" aria-hidden="true">notification_important</span>
                <span>预测阳性</span>
              </div>
              <strong class="model-focus-value">{positive_count}</strong>
              <h4>预测未来 14 天内发生</h4>
              <p>占有效结果 {positive_rate:.1%}，来源为模型 predicted_label=1。</p>
            </article>

            <article class="model-focus-card model-focus-card--total">
              <div class="model-focus-card-head">
                <span class="material-symbols-rounded" aria-hidden="true">dataset</span>
                <span>模型覆盖</span>
              </div>
              <strong class="model-focus-value">{total}</strong>
              <h4>有效模型结果</h4>
              <p>仅统计解析成功且预测时间窗有效的记录。</p>
            </article>

            <article class="model-focus-card model-focus-card--high">
              <div class="model-focus-card-head">
                <span class="material-symbols-rounded" aria-hidden="true">emergency_home</span>
                <span>高风险</span>
              </div>
              <strong class="model-focus-value">{risk_counts.get('HIGH', 0)}</strong>
              <h4>高风险模型结果</h4>
              <p>预测发生，且证据支持度为中或高；在风险分层中重点显示。</p>
            </article>

            <article class="model-focus-card model-focus-card--medium">
              <div class="model-focus-card-head">
                <span class="material-symbols-rounded" aria-hidden="true">warning</span>
                <span>中风险</span>
              </div>
              <strong class="model-focus-value">{risk_counts.get('MEDIUM', 0)}</strong>
              <h4>中风险模型结果</h4>
              <p>证据支持度较低，需要结合原始病历进一步复核。</p>
            </article>

            <article class="model-focus-card model-focus-card--low">
              <div class="model-focus-card-head">
                <span class="material-symbols-rounded" aria-hidden="true">check_circle</span>
                <span>低风险</span>
              </div>
              <strong class="model-focus-value">{risk_counts.get('LOW', 0)}</strong>
              <h4>低风险</h4>
              <p>预测不发生，且证据支持度为中或高。</p>
            </article>
          </div>

          <div class="model-window-row" aria-label="预测发生时间窗分布">
            <strong>预测发生时间窗</strong>
            <div>{window_html}</div>
          </div>
          <div class="model-focus-note">
            <span class="material-symbols-rounded" aria-hidden="true">clinical_notes</span>
            <div><strong>研判边界：</strong>{review_rule} {risk_rule} 结果仅用于辅助复核，不能替代医生诊断。</div>
          </div>
          <p class="model-focus-source">模型结果来源：{source_file}｜统计范围：{scope}</p>
        </section>
        """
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
            prediction_overview = get_prediction_overview()
    except (FileNotFoundError, ImportError, ValueError) as error:
        st.error(f"患者工作簿加载失败：{error}", icon=":material/error:")
        return

    _render_metrics(metrics, prediction_overview)
    st.caption(
        f"数据来源：{metrics['source_file']}｜运行时 Excel 只读｜当前统计单位同时区分患者（regno）与就诊（admno）"
    )
    _render_prediction_focus(prediction_overview)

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
