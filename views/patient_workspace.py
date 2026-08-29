from __future__ import annotations

import pandas as pd
import streamlit as st

from components.cards import render_profile_strip
from components.evidence import render_evidence_list
from components.header import render_header, section_header
from components.patient_navigation import (
    consume_pending_patient_id,
    navigate_to_patient_page,
    normalize_patient_id,
)
from components.timeline import render_timeline
from services.data_api import get_patient_detail, get_patient_summary, get_patients


def _patient_label(patient_id: str, patient_map: dict[str, dict]) -> str:
    patient = patient_map[patient_id]
    diagnosis = str(patient["diagnosis"])
    if len(diagnosis) > 58:
        diagnosis = diagnosis[:58] + "…"
    return f"{patient_id} · {patient['age']}岁 / {patient['gender']} · {diagnosis}"


def _render_feature_table(features: list[dict]) -> None:
    section_header("当前重点特征")
    if not features:
        st.markdown(
            "<div class='empty-state'>当前患者没有可展示的重点特征</div>",
            unsafe_allow_html=True,
        )
        return
    rows = []
    for feature in features:
        value = str(feature.get("value") or "").strip()
        unit = str(feature.get("unit") or "").strip()
        result = str(feature.get("result") or "").strip()
        if not result:
            result = f"{value} {unit}".strip() or "—"
        rows.append(
            {
                "特征": feature.get("name") or "—",
                "结果": result,
                "状态": feature.get("status") or "已记录",
                "来源": feature.get("source") or "结构化资料",
            }
        )
    feature_df = pd.DataFrame(rows)
    st.dataframe(
        feature_df[["特征", "结果", "状态", "来源"]],
        hide_index=True,
        width="stretch",
        height=min(560, 42 + len(feature_df) * 35),
        column_config={
            "特征": st.column_config.TextColumn("特征", width="medium", pinned=True),
            "结果": st.column_config.TextColumn("结果", width="large"),
            "状态": st.column_config.TextColumn("状态", width="medium"),
            "来源": st.column_config.TextColumn("来源", width="small"),
        },
    )


def _render_timeline_tab(patient_id: str, events: list[dict]) -> None:
    section_header("临床时间轴")
    if not events:
        st.markdown(
            "<div class='empty-state'>当前15天窗口内没有带时间的临床记录</div>",
            unsafe_allow_html=True,
        )
        return

    if len(events) == 1:
        visible_count = 1
    else:
        visible_count = st.slider(
            "查看病程进度",
            min_value=1,
            max_value=len(events),
            value=len(events),
            format="第 %d 条记录",
            key=f"patient_timeline_{patient_id}",
        )
    current = events[visible_count - 1]
    st.markdown(
        f"**当前时点：{current['time']}**　已展示当前及此前 {visible_count} / {len(events)} 条记录"
    )
    render_timeline(events[:visible_count], expandable=False)


def _open_clinical_agent(patient_id: str) -> None:
    navigate_to_patient_page("辅助诊断", patient_id)


def _render_records_tab(records: list[dict], handover: str) -> None:
    section_header("重点记录")
    if records:
        if len(records) == 1:
            render_evidence_list(records, "record")
        else:
            left, right = st.columns(2)
            for index, item in enumerate(records):
                with (left if index % 2 == 0 else right):
                    render_evidence_list([item], "record")
    else:
        st.markdown(
            "<div class='empty-state'>当前患者没有可展示的重点记录</div>",
            unsafe_allow_html=True,
        )

    section_header("交班摘要")
    with st.container(border=True):
        st.write(handover)


def render() -> None:
    render_header("病情详情")

    try:
        patients = get_patients(limit=600)
    except (FileNotFoundError, ImportError, ValueError) as error:
        st.warning(f"患者数据暂不可用：{error}")
        return
    if not patients:
        st.info("当前数据表中没有患者记录。")
        return

    pending_patient_id = consume_pending_patient_id()
    known_ids = {row["patient_id"] for row in patients}
    requested_ids = [
        pending_patient_id,
        st.session_state.get("selected_patient_id"),
        st.session_state.get("workspace_patient_selector"),
    ]
    for requested_id in requested_ids:
        requested_id = normalize_patient_id(requested_id)
        if requested_id and requested_id not in known_ids:
            try:
                patients.insert(0, get_patient_summary(requested_id))
                known_ids.add(requested_id)
            except KeyError:
                pass

    lookup_col, lookup_action = st.columns([4, 1], vertical_alignment="bottom")
    lookup_id = lookup_col.text_input(
        "按患者编号查找",
        placeholder="例如 XD-AB12CD34EF",
        key="workspace_lookup_id",
    )
    if lookup_action.button("查找", width="stretch", key="workspace_lookup_button"):
        try:
            found_id = get_patient_summary(normalize_patient_id(lookup_id))["patient_id"]
            st.session_state.selected_patient_id = found_id
            st.session_state.workspace_patient_selector = found_id
        except (KeyError, ValueError):
            st.error("未找到该患者编号，请检查后重试。")

    default_id = normalize_patient_id(st.session_state.get("selected_patient_id"))
    if default_id not in known_ids:
        default_id = patients[0]["patient_id"]
    patient_map = {row["patient_id"]: row for row in patients}
    ids = list(patient_map)
    if pending_patient_id in known_ids:
        default_id = pending_patient_id
        st.session_state.workspace_patient_selector = pending_patient_id
    elif st.session_state.get("workspace_patient_selector") not in known_ids:
        st.session_state.workspace_patient_selector = default_id
    selected = st.selectbox(
        "选择患者",
        ids,
        format_func=lambda patient_id: _patient_label(patient_id, patient_map),
        key="workspace_patient_selector",
        persist_state="session",
    )
    st.session_state.selected_patient_id = selected

    with st.container(horizontal_alignment="right", key="workspace_quick_action"):
        st.button(
            "前往辅助诊断",
            key=f"workspace_to_agent_{selected}",
            icon=":material/chat:",
            on_click=_open_clinical_agent,
            args=(selected,),
            width="content",
        )

    detail = get_patient_detail(selected)
    render_profile_strip(detail["profile"])

    feature_tab, timeline_tab, records_tab = st.tabs(
        ["重点特征", "临床时间轴", "证据与交班"]
    )
    with feature_tab:
        _render_feature_table(detail["important_features"])
    with timeline_tab:
        _render_timeline_tab(selected, detail["timeline"])
    with records_tab:
        evidence = detail.get("evidence", {})
        records = [
            *evidence.get("supporting", []),
            *evidence.get("counter", []),
        ]
        _render_records_tab(records, detail["handover"])
