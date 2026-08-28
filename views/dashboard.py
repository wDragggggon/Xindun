from __future__ import annotations

import html

import streamlit as st

from components.cards import render_kpi_card, risk_badge, status_badge
from components.charts import cohort_distribution_chart, cohort_feature_chart, feature_coverage_chart
from components.header import render_header, section_header
from services.data_api import (
    get_alerts,
    get_cohort_metrics,
    get_feature_coverage,
    get_patient_page,
    get_tasks,
)


def _set_dashboard_page(target: int) -> None:
    st.session_state["dashboard_page"] = max(1, int(target))


def render() -> None:
    render_header("科室驾驶舱", "运行时读取 SQLite，汇总回顾性队列结局与关键结构化特征")
    metrics = get_cohort_metrics()
    coverage = get_feature_coverage()
    alerts = get_alerts(limit=20)
    tasks = get_tasks(limit=12)

    cols = st.columns(4)
    with cols[0]:
        render_kpi_card("数据库就诊样本", f"{metrics['total']:,}", "SQLite 实时统计", "Σ", "#176BCE", "#EDF5FF")
    with cols[1]:
        render_kpi_card("心脏破裂组", f"{metrics['break_count']:,}", f"占全队列 {metrics['break_rate']:.1%}", "!", "#D64545", "#FCEAEA")
    with cols[2]:
        render_kpi_card("非破裂组", f"{metrics['nonbreak_count']:,}", "回顾性对照队列", "○", "#16A7B7", "#EAF8F9")
    with cols[3]:
        render_kpi_card("数据库大小", f"{metrics['database']['size_mb']:.1f} MB", "只读连接 · 运行时刷新", "DB", "#D9912B", "#FFF4DE")

    st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)
    left, middle, right = st.columns([1, 1.15, 1.25])
    with left:
        section_header("队列结局分布", "数据库 label 字段")
        with st.container(border=True):
            st.plotly_chart(cohort_distribution_chart(metrics), width="stretch", config={"displayModeBar": False})
    with middle:
        section_header("关键特征对比", "按队列分组的中位数")
        with st.container(border=True):
            st.plotly_chart(cohort_feature_chart(metrics), width="stretch", config={"displayModeBar": False})
    with right:
        section_header("重点检验覆盖", "当前数据库实际记录数")
        with st.container(border=True):
            st.plotly_chart(feature_coverage_chart(coverage), width="stretch", config={"displayModeBar": False})

    section_header("患者数据工作列表", "数据库分页读取，可逐页查看完整脱敏队列")
    filter_a, filter_b, filter_c = st.columns([1, 1, 1.5])
    with filter_a:
        group_filter = st.selectbox(
            "回顾性队列",
            ["全部", "心脏破裂组", "非破裂组"],
            key="dashboard_group_filter",
        )
    with filter_b:
        page_size = st.selectbox(
            "每页显示",
            [50, 100, 200],
            index=1,
            format_func=lambda value: f"{value} 条",
            key="dashboard_page_size",
        )
    with filter_c:
        keyword = st.text_input(
            "搜索展示编号或诊断",
            placeholder="例如 XD-AB12… 或 心肌梗死",
            key="dashboard_keyword",
        )

    group_map = {"心脏破裂组": 1, "非破裂组": 0}
    cohort_label = group_map.get(group_filter)
    filter_signature = (group_filter, int(page_size), keyword.strip())
    if st.session_state.get("_dashboard_filter_signature") != filter_signature:
        st.session_state["_dashboard_filter_signature"] = filter_signature
        st.session_state["dashboard_page"] = 1
    requested_page = int(st.session_state.get("dashboard_page", 1))
    patient_page = get_patient_page(
        page=requested_page,
        page_size=int(page_size),
        cohort_label=cohort_label,
        keyword=keyword,
    )
    patients = patient_page["items"]
    current_page = int(patient_page["page"])
    total_pages = int(patient_page["total_pages"])
    total_records = int(patient_page["total"])
    if requested_page != current_page:
        st.session_state["dashboard_page"] = current_page

    nav_previous, nav_page, nav_next, nav_summary = st.columns([0.8, 1, 0.8, 2.4], vertical_alignment="bottom")
    with nav_previous:
        st.button(
            "← 上一页",
            width="stretch",
            disabled=current_page <= 1,
            on_click=_set_dashboard_page,
            args=(current_page - 1,),
        )
    with nav_page:
        st.number_input(
            "页码",
            min_value=1,
            max_value=total_pages,
            step=1,
            key="dashboard_page",
        )
    with nav_next:
        st.button(
            "下一页 →",
            width="stretch",
            disabled=current_page >= total_pages,
            on_click=_set_dashboard_page,
            args=(current_page + 1,),
        )
    with nav_summary:
        if total_records:
            first_record = (current_page - 1) * int(page_size) + 1
            last_record = first_record + len(patients) - 1
            st.caption(
                f"共 {total_records:,} 条 · 当前第 {current_page:,}/{total_pages:,} 页 · "
                f"显示第 {first_record:,}–{last_record:,} 条"
            )
        else:
            st.caption("当前筛选未找到记录")

    st.markdown(
        '<div class="patient-row header"><div>展示编号</div><div>队列标签</div><div>复核信号</div>'
        '<div>关键特征</div><div>LVEF</div><div>状态</div></div>',
        unsafe_allow_html=True,
    )
    for patient in patients:
        lvef = "—" if patient["lvef"] is None else f"{patient['lvef']:.0f}%"
        st.markdown(
            f"""
            <div class="patient-row">
              <div class="patient-id">{patient['patient_id']}<div class="rank-sub">{patient['age']}岁 · {html.escape(str(patient['gender']))}</div></div>
              <div>{html.escape(patient['cohort_group'])}</div>
              <div>{risk_badge(patient['risk_level'])}<div class="score-strong">{patient['signal_count']} 项</div></div>
              <div class="factor-text">{' / '.join(html.escape(value) for value in patient['factors'])}</div>
              <div>{lvef}</div>
              <div>{status_badge(patient['status'])}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    st.caption(
        "列表只向浏览器发送当前页的脱敏摘要；切换页码时实时读取数据库，"
        f"完整队列共 {metrics['total']:,} 条。"
    )

    jump_a, jump_b = st.columns([3, 1])
    with jump_a:
        options = [row["patient_id"] for row in patients] or ["暂无患者"]
        selected = st.selectbox("选择患者进入工作台", options)
    with jump_b:
        st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
        if st.button("查看患者工作台", type="primary", width="stretch", disabled=not patients):
            st.session_state.selected_patient_id = selected
            st.session_state.pending_page = "患者工作台"
            st.rerun()

    st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)
    alert_col, task_col = st.columns([1.4, 1])
    with alert_col:
        section_header("回顾性重点记录", "由破裂组标签与结构化信号生成")
        with st.container(border=True):
            for alert in alerts[:5]:
                st.markdown(
                    f"<div class='rank-row'><div class='rank-num'>!</div><div><div class='rank-title'>"
                    f"{alert['patient_id']} · {risk_badge(alert['level'])}</div><div class='rank-sub'>"
                    f"{html.escape(alert['reason'])}</div></div><div>{status_badge(alert['status'])}</div></div>",
                    unsafe_allow_html=True,
                )
    with task_col:
        section_header("复核任务草稿", "未写入临床系统")
        with st.container(border=True):
            for task in tasks[:5]:
                st.markdown(
                    f"<div class='rank-row'><div class='rank-num'>✓</div><div><div class='rank-title'>"
                    f"{html.escape(task['title'])}</div><div class='rank-sub'>{task['patient_id']} · {task['owner']}</div>"
                    f"</div><div>{status_badge(task['status'])}</div></div>",
                    unsafe_allow_html=True,
                )

    st.markdown(
        "<div class='safe-note' style='margin-top:14px'>label 是上传数据库已有的回顾性结局标签，不是模型预测概率。"
        "页面复核优先级来自透明规则，仅用于数据审阅与项目演示，不能替代临床诊断或治疗决策。</div>",
        unsafe_allow_html=True,
    )

