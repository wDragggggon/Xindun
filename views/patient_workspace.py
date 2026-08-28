from __future__ import annotations

import html

import pandas as pd
import streamlit as st

from components.cards import render_profile_strip, render_review_hero
from components.charts import vital_snapshot_chart
from components.evidence import render_evidence_list
from components.header import render_header, section_header
from components.timeline import render_timeline
from services.data_api import get_patient_detail, get_patient_summary, get_patients


def _has_reliable_result(item: dict) -> bool:
    value = str(item.get("value", "")).strip()
    return item.get("pairing_status") != "unavailable" and value not in {"", "—"}


def _review_status(item: dict) -> str:
    if item.get("pairing_status") == "unavailable":
        return "结果待核对"
    return str(item.get("status") or "数据缺失")


def render() -> None:
    render_header("患者工作台", "展示编号、15天结构化数据窗口、关键特征与可追溯来源")
    lookup_col, lookup_action = st.columns([4, 1], vertical_alignment="bottom")
    lookup_id = lookup_col.text_input(
        "按展示编号载入就诊样本",
        placeholder="例如 XD-AB12CD34EF",
        key="workspace_lookup_id",
    )
    if lookup_action.button("载入", width="stretch", key="workspace_lookup_button"):
        try:
            st.session_state.selected_patient_id = get_patient_summary(
                lookup_id.strip().upper()
            )["patient_id"]
        except (KeyError, ValueError):
            st.error("未找到该脱敏展示编号，请检查后重试。")

    patients = get_patients(limit=320)
    default_id = st.session_state.get("selected_patient_id")
    known_ids = {row["patient_id"] for row in patients}
    if default_id and default_id not in known_ids:
        try:
            patients.insert(0, get_patient_summary(default_id))
        except KeyError:
            st.session_state.selected_patient_id = None
            default_id = None
    ids = [row["patient_id"] for row in patients]
    if default_id not in ids:
        default_id = ids[0]
    patient_map = {row["patient_id"]: row for row in patients}
    selected = st.selectbox(
        "选择患者",
        ids,
        index=ids.index(default_id),
        format_func=lambda patient_id: (
            f"{patient_id} · {patient_map[patient_id]['cohort_group']} · {patient_map[patient_id]['diagnosis']}"
        ),
    )
    st.session_state.selected_patient_id = selected
    detail = get_patient_detail(selected)
    profile, review = detail["profile"], detail["review"]
    render_profile_strip(profile)

    review_col, factors_col, status_col = st.columns([1.1, 1.3, 1])
    with review_col:
        render_review_hero(review)
    with factors_col:
        section_header("结构化复核信号", "从当前数据库字段解析")
        with st.container(border=True, height=180):
            items = detail["evidence"]["supporting"]
            if not items:
                st.caption("当前未检出预设异常信号")
            for item in items[:6]:
                st.markdown(f"<span class='factor-chip'>{html.escape(item['title'])}</span>", unsafe_allow_html=True)
    with status_col:
        section_header("数据窗口摘要", "不显示原始登记号/就诊号")
        with st.container(border=True, height=180):
            st.markdown(f"**数据阶段**  \n{profile['stage']}")
            st.markdown(f"**最近结构化事件**  \n{profile['latest_event']}")
            st.markdown(f"**复核状态**  \n{profile['monitoring']}")

    tabs = st.tabs(["重点特征", "生命体征", "检验结果", "临床时间轴", "证据与交班"])
    with tabs[0]:
        features = detail["important_features"]
        confirmed_features = [item for item in features if _has_reliable_result(item)]
        review_features = [item for item in features if not _has_reliable_result(item)]

        section_header("当前重点特征", "仅展示可确认的值、单位和来源")
        if confirmed_features:
            feature_df = pd.DataFrame(
                [
                    {
                        "特征": item["name"],
                        "结果": item["value"],
                        "单位": item.get("unit", ""),
                        "状态": item.get("status", "已记录"),
                        "来源": item.get("source", "结构化数据"),
                    }
                    for item in confirmed_features
                ]
            )
            st.dataframe(feature_df, hide_index=True, width="stretch")
        else:
            st.markdown("<div class='empty-state'>当前患者没有可确认结果的重点特征</div>", unsafe_allow_html=True)

        if review_features:
            section_header("待核对数据", "仅确认项目存在或当前结果缺失")
            review_df = pd.DataFrame(
                [
                    {
                        "项目": item["name"],
                        "状态": _review_status(item),
                        "来源": item.get("source", "结构化数据"),
                    }
                    for item in review_features
                ]
            )
            st.dataframe(review_df, hide_index=True, width="stretch")
        st.info("待核对项目不会参与异常信号判定，也不会被强行合并成模型概率。")
    with tabs[1]:
        section_header("生命体征结构化快照", "当前数据为聚合窗口，并非连续床旁监护曲线")
        vitals = detail["observations"]["vitals"]
        paired_vitals = [item for item in vitals if _has_reliable_result(item)]
        review_vitals = [item for item in vitals if not _has_reliable_result(item)]
        if paired_vitals:
            st.plotly_chart(
                vital_snapshot_chart(paired_vitals),
                width="stretch",
                config={"displayModeBar": False},
            )
            vital_df = pd.DataFrame(
                [
                    {
                        "相对时间": item.get("time", "15天窗口内"),
                        "项目": item["item"],
                        "结果": item["value"],
                        "单位": item.get("unit", ""),
                        "标记": item.get("flag", ""),
                    }
                    for item in paired_vitals
                ]
            )
            st.dataframe(
                vital_df,
                hide_index=True,
                width="stretch",
            )
        elif review_vitals:
            st.info("已发现生命体征项目，但当前数据库无法恢复项目与数值的对应关系。")
        else:
            st.markdown("<div class='empty-state'>当前患者无结构化生命体征记录</div>", unsafe_allow_html=True)

        if review_vitals:
            section_header("待核对生命体征项目", "不展示无法确认归属的数值")
            st.dataframe(
                pd.DataFrame(
                    [
                        {"项目": item["item"], "状态": "结果待核对", "来源": "护理测量"}
                        for item in review_vitals
                    ]
                ),
                hide_index=True,
                width="stretch",
            )
    with tabs[2]:
        section_header("关键检验指标", "优先展示数据库中实际存在的心肌损伤、凝血、肾功能与炎症特征")
        labs = detail["observations"]["laboratory"]
        paired_labs = [item for item in labs if _has_reliable_result(item)]
        review_labs = [item for item in labs if not _has_reliable_result(item)]
        if paired_labs:
            lab_df = pd.DataFrame(
                [
                    {
                        "相对时间": item.get("time", "15天窗口内"),
                        "重点特征": item.get("display_name", item["item"]),
                        "原始检验项": item["item"],
                        "结果": item["value"],
                        "单位": item.get("unit", ""),
                        "异常": item.get("flag", ""),
                    }
                    for item in paired_labs
                ]
            )
            st.dataframe(lab_df, hide_index=True, width="stretch")
        elif review_labs:
            st.info("已发现检验项目，但当前数据库无法恢复项目与结果、单位及采集时间的对应关系。")
        else:
            st.markdown("<div class='empty-state'>当前患者无可解析的结构化检验结果</div>", unsafe_allow_html=True)

        if review_labs:
            section_header("已发现的检验项目", "结果待核对")
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "重点特征": item.get("display_name", item["item"]),
                            "原始检验项": item["item"],
                            "状态": "结果待核对",
                            "来源": item.get("source", "检验结果"),
                        }
                        for item in review_labs
                    ]
                ),
                hide_index=True,
                width="stretch",
            )
    with tabs[3]:
        section_header("临床时间轴", "仅由数据库实际时间字段构建；日期转换为相对时间")
        render_timeline(detail["timeline"])
    with tabs[4]:
        col_a, col_b, col_c = st.columns(3)
        with col_a:
            section_header("支持复核的信息")
            render_evidence_list(detail["evidence"]["supporting"], "supporting")
        with col_b:
            section_header("反向或边界信息")
            render_evidence_list(detail["evidence"]["counter"], "counter")
        with col_c:
            section_header("关键数据缺口")
            render_evidence_list(detail["evidence"]["missing"], "missing")
        section_header("临床交班摘要", "数据库结构化摘要 · 需专业人员复核")
        with st.container(border=True):
            st.write(detail["handover"])
            a, b, c = st.columns(3)
            if a.button("生成交班摘要", type="primary", width="stretch"):
                st.session_state.handover_generated = detail["handover"]
                st.success("已生成结构化交班摘要")
            if b.button("创建复核任务草稿", width="stretch"):
                st.session_state.created_task = f"复核 {selected} 结构化证据"
                st.success("已生成任务草稿，未写入临床系统")
            if c.button("转到临床智能体", width="stretch"):
                st.session_state.agent_scope_selector = selected
                st.session_state.pending_page = "临床智能体"
                st.rerun()
            st.caption("回顾性数据展示，不构成实时预测、诊断或医嘱。")

