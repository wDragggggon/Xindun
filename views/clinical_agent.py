from __future__ import annotations

import html

import streamlit as st

from agent.config import get_agent_settings
from agent.tools import COHORT_SCOPE_ID
from components.cards import risk_badge
from components.evidence import render_evidence_list
from components.header import render_header, section_header
from services.data_api import (
    ask_agent,
    get_cohort_metrics,
    get_patient_detail,
    get_patient_summary,
    get_patients,
)


PATIENT_SUGGESTIONS = [
    "该患者有哪些需要复核的结构化信号？",
    "当前15天窗口有哪些临床事件？",
    "有哪些反向证据或结论边界？",
    "目前缺少哪些关键特征？",
    "生成值班交班摘要。",
]
COHORT_SUGGESTIONS = [
    "当前全部就诊样本中哪些需要重点关注？",
    "哪些就诊样本存在血流动力学异常信号？",
    "哪些就诊样本需要优先补充超声或关键检验？",
    "概括破裂组与非破裂组的差异。",
    "按优先级生成科室数据复核摘要。",
]


def _submit_question(scope_id: str, question: str) -> None:
    history = st.session_state.setdefault("chat_history", {})
    history.setdefault(scope_id, [])
    prior_history = list(history[scope_id])
    history[scope_id].append({"role": "user", "content": question})
    with st.spinner("智能体正在查询 SQLite 并整理脱敏结构化证据…"):
        response = ask_agent(scope_id, question, history=prior_history)
    history[scope_id].append({"role": "assistant", **response})


def _clear_history(scope_id: str) -> None:
    st.session_state.setdefault("chat_history", {})[scope_id] = []


def _scope_label(scope_id: str, patients: list[dict]) -> str:
    if scope_id == COHORT_SCOPE_ID:
        return "全部就诊样本 · 数据库队列视角"
    patient = next((row for row in patients if row["patient_id"] == scope_id), None)
    return f"{scope_id} · {patient['cohort_group']} · {patient['diagnosis']}" if patient else scope_id


def _render_cohort_context() -> None:
    metrics = get_cohort_metrics()
    section_header("队列上下文", "统计范围覆盖数据库全部就诊记录")
    st.markdown(
        "<div class='xd-card'>"
        "<div class='xd-card-title'>回顾性队列快照</div>"
        f"<div class='xd-card-sub'>样本总数 {metrics['total']:,} · 心脏破裂组 {metrics['break_count']:,} · "
        f"非破裂组 {metrics['nonbreak_count']:,} · 破裂组占比 {metrics['break_rate']:.1%}</div>"
        "</div>",
        unsafe_allow_html=True,
    )
    st.markdown(
        "<div class='safe-note' style='margin-top:10px'>科室模式可对全部数据库就诊样本做队列统计与专项筛查。"
        "label 是回顾性结局，数据库没有连续预测分数，因此智能体不会声称某患者“风险正在上升”，"
        "也不会根据现有数据直接推荐治疗。</div>",
        unsafe_allow_html=True,
    )


def _render_patient_context(patient_id: str) -> None:
    detail = get_patient_detail(patient_id)
    review = detail["review"]
    section_header("患者上下文", "仅发送脱敏展示编号与结构化摘要")
    st.markdown(
        f"<div class='xd-card'><div class='xd-card-title'>{patient_id}</div>"
        f"<div class='xd-card-sub'>{html.escape(detail['profile']['diagnosis'])}</div>"
        f"<div style='margin:12px 0'>{risk_badge(review['level'])} "
        f"<span class='score-strong'>{review['signal_count']} 个信号</span></div>"
        f"<div class='xd-card-sub'>{html.escape(review['cohort_group'])} · {html.escape(detail['profile']['ward'])}</div></div>",
        unsafe_allow_html=True,
    )
    section_header("主要复核信息")
    render_evidence_list(detail["evidence"]["supporting"][:4], "supporting")
    section_header("数据缺口")
    render_evidence_list(detail["evidence"]["missing"][:3], "missing")
    st.markdown(
        "<div class='safe-note'>原始 regno、admno 和自由文本病程不会进入浏览器或外部模型。"
        "智能体使用展示编号和经筛选的结构化字段。</div>",
        unsafe_allow_html=True,
    )


def _render_suggestions(scope_id: str, suggestions: list[str]) -> None:
    first = st.columns(3)
    for index, question in enumerate(suggestions[:3]):
        if first[index].button(question, key=f"suggest_{scope_id}_{index}", width="stretch"):
            _submit_question(scope_id, question)
            st.rerun()
    second = st.columns(2)
    for index, question in enumerate(suggestions[3:]):
        if second[index].button(question, key=f"suggest_more_{scope_id}_{index}", width="stretch"):
            _submit_question(scope_id, question)
            st.rerun()


def _render_message(message: dict) -> None:
    avatar = ":material/clinical_notes:" if message["role"] == "assistant" else None
    with st.chat_message(message["role"], avatar=avatar):
        st.markdown(message["content"])
        if message["role"] != "assistant":
            return
        chips = "".join(
            f"<span class='tool-chip'>✓ {html.escape(source)}</span>"
            for source in message.get("sources", [])
        )
        mode = {
            "bailian-react": "BaiLian ReAct",
            "forced-single-tool": "严格单工具",
            "local-react-fallback": "Local fallback",
        }.get(message.get("mode"), "Local fallback")
        st.markdown(f"<div class='tool-strip'>{chips}<span class='tool-chip'>{mode}</span></div>", unsafe_allow_html=True)
        trace = message.get("trace", [])
        if trace:
            with st.expander("查看 ReAct 工具轨迹", icon=":material/account_tree:"):
                for index, step in enumerate(trace, 1):
                    status = "完成" if step.get("status") == "success" else "异常"
                    st.markdown(
                        f"**{index}. {step.get('tool', 'tool')} · {status}**  \n"
                        f"{step.get('observation', '')}"
                    )
        for draft in message.get("task_drafts", []):
            st.warning(
                f"任务草稿：{draft['title']}｜优先级 {draft['priority']}｜{draft['owner']}｜{draft['due']}。"
                "尚未写入数据库，需人工确认。",
                icon=":material/edit_note:",
            )


def render() -> None:
    render_header("临床智能体", "ReAct Agent 通过只读工具查询全队列或单患者结构化数据")
    lookup_col, lookup_action = st.columns([4, 1], vertical_alignment="bottom")
    lookup_id = lookup_col.text_input(
        "按展示编号切换单患者问答",
        placeholder="例如 XD-AB12CD34EF",
        key="agent_lookup_id",
    )
    if lookup_action.button("载入患者", width="stretch", key="agent_lookup_button"):
        try:
            loaded_id = get_patient_summary(lookup_id.strip().upper())["patient_id"]
            st.session_state.selected_patient_id = loaded_id
            st.session_state.agent_scope_selector = loaded_id
        except (KeyError, ValueError):
            st.error("未找到该脱敏展示编号，请检查后重试。")

    patients = get_patients(limit=240)
    known_ids = {row["patient_id"] for row in patients}
    requested_ids = [
        st.session_state.get("selected_patient_id"),
        st.session_state.get("agent_scope_selector"),
    ]
    for requested_id in requested_ids:
        if requested_id and requested_id != COHORT_SCOPE_ID and requested_id not in known_ids:
            try:
                patients.insert(0, get_patient_summary(requested_id))
                known_ids.add(requested_id)
            except KeyError:
                pass
    patient_ids = [row["patient_id"] for row in patients]
    scope_options = [COHORT_SCOPE_ID, *patient_ids]
    initial_scope = st.session_state.get("selected_patient_id") or COHORT_SCOPE_ID
    st.session_state.setdefault("agent_scope_selector", initial_scope)
    if st.session_state.agent_scope_selector not in scope_options:
        selected = st.session_state.get("selected_patient_id")
        st.session_state.agent_scope_selector = selected if selected in scope_options else COHORT_SCOPE_ID

    scope_id = st.selectbox(
        "问答范围",
        scope_options,
        key="agent_scope_selector",
        format_func=lambda value: _scope_label(value, patients),
        persist_state="session",
    )
    is_cohort = scope_id == COHORT_SCOPE_ID
    if not is_cohort:
        st.session_state.selected_patient_id = scope_id

    settings = get_agent_settings()
    agent_note = f"BaiLian ReAct · {settings.model}" if settings.is_configured else "Local fallback · 等待 API Key"
    suggestions = COHORT_SUGGESTIONS if is_cohort else PATIENT_SUGGESTIONS
    context_col, chat_col = st.columns([1, 2.15])
    with context_col:
        _render_cohort_context() if is_cohort else _render_patient_context(scope_id)
    with chat_col:
        section_header("临床智能体对话", agent_note)
        if settings.is_configured:
            st.success(f"百炼模型已配置：{settings.model}。ReAct 工具调用已启用。", icon=":material/check_circle:")
        else:
            st.info("尚未配置百炼 API Key，当前使用本地确定性工具。配置后自动切换到百炼 ReAct。", icon=":material/key:")
        _render_suggestions(scope_id, suggestions)
        history = st.session_state.setdefault("chat_history", {}).setdefault(scope_id, [])
        if history:
            st.button("清空当前范围会话", key=f"clear_agent_{scope_id}", on_click=_clear_history, args=(scope_id,), icon=":material/delete_sweep:")
        else:
            with st.chat_message("assistant", avatar=":material/clinical_notes:"):
                st.markdown(
                    "我可以查询数据库中的回顾性队列统计、重点复核对象、结构化特征、时间轴和数据缺口。"
                    "我会区分数据集结局标签与预测结果，并保留治疗决策边界。"
                )
        for message in history:
            _render_message(message)
        question = st.chat_input(
            "询问全队列统计、专项筛查、患者特征或交班重点…",
            key=f"agent_chat_{scope_id}",
            submit_mode="disable",
        )
        if question:
            _submit_question(scope_id, question)
            st.rerun()

