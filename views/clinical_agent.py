from __future__ import annotations

import html
import re

import streamlit as st

from components.header import render_header
from components.patient_navigation import (
    consume_pending_patient_id,
    navigate_to_patient_page,
    normalize_patient_id,
)
from services.data_api import (
    ask_agent,
    get_patient_detail,
    get_patient_summary,
    get_patients,
)
from services.chat_store import (
    append_chat_message,
    clear_patient_chat,
    load_patient_chat,
)


PATIENT_SUGGESTIONS = [
    ("破裂风险预测", "请预测该患者未来14天是否发生心脏破裂，并说明时间窗和依据。"),
    ("当前症状", "请按近0～1天、2天前、3～14天前整理该患者已出现的症状和检查变化。"),
    ("病程变化", "截至当前预测截点，该患者的症状、循环状态和检查结果如何变化？"),
    ("资料质量", "当前症状观察窗中有哪些时间或字段无法可靠对齐？"),
]


def _patient_history(scope_id: str) -> list[dict]:
    histories = st.session_state.setdefault("chat_history", {})
    if scope_id not in histories:
        histories[scope_id] = load_patient_chat(scope_id)
    return histories[scope_id]


def _submit_question(scope_id: str, question: str) -> None:
    history = _patient_history(scope_id)
    pending = st.session_state.setdefault("pending_agent_questions", {})
    if scope_id in pending:
        return
    prior_history = list(history)
    message = {"role": "user", "content": question}
    history.append(message)
    append_chat_message(scope_id, message)
    pending[scope_id] = {"question": question, "history": prior_history}


def _clear_history(scope_id: str) -> None:
    st.session_state.setdefault("chat_history", {})[scope_id] = []
    st.session_state.setdefault("pending_agent_questions", {}).pop(scope_id, None)
    clear_patient_chat(scope_id)


def _open_patient_detail(patient_id: str) -> None:
    navigate_to_patient_page("病情详情", patient_id)


def _scope_label(scope_id: str, patients: list[dict]) -> str:
    patient = next((row for row in patients if row["patient_id"] == scope_id), None)
    if not patient:
        return scope_id
    diagnosis = str(patient.get("diagnosis") or "—")
    if len(diagnosis) > 36:
        diagnosis = diagnosis[:36] + "…"
    return (
        f"{scope_id} · {patient.get('age', '—')}岁 / "
        f"{patient.get('gender', '—')} · {diagnosis}"
    )


def _fact(label: str, value: object) -> str:
    return (
        "<div class='agent-fact'>"
        f"<div class='agent-fact-label'>{html.escape(label)}</div>"
        f"<div class='agent-fact-value'>{html.escape(str(value or '—'))}</div>"
        "</div>"
    )


def _render_patient_context(patient_id: str, detail: dict) -> None:
    profile = detail["profile"]
    diagnosis = str(profile.get("diagnosis") or "—")
    facts = "".join(
        [
            _fact("年龄 / 性别", f"{profile['age']}岁 / {profile['gender']}"),
            _fact("来源科室", profile["ward"]),
            _fact("病例分组", profile["cohort_group"]),
            _fact("相对入院时间", profile["admission_time"]),
        ]
    )
    st.markdown(
        "<div class='agent-context-card'>"
        "<div class='agent-context-kicker'>当前患者</div>"
        f"<div class='agent-context-title'>{html.escape(patient_id)}</div>"
        f"<div class='agent-diagnosis'>{html.escape(diagnosis)}</div>"
        f"<div class='agent-fact-grid'>{facts}</div>"
        "</div>",
        unsafe_allow_html=True,
    )


def _render_history_summary(scope_id: str, history: list[dict]) -> None:
    questions = [
        str(message.get("content") or "").strip()
        for message in history
        if message.get("role") == "user" and str(message.get("content") or "").strip()
    ]
    st.markdown(
        "<div class='agent-history-head'>"
        "<span>聊天记录</span>"
        f"<span>{len(questions)} 轮</span>"
        "</div>",
        unsafe_allow_html=True,
    )
    if not questions:
        st.markdown(
            "<div class='agent-history-empty'>当前患者还没有问答记录</div>",
            unsafe_allow_html=True,
        )
        return

    rows = []
    for question in questions[-6:][::-1]:
        compact = " ".join(question.split())
        if len(compact) > 54:
            compact = compact[:54] + "…"
        rows.append(
            "<div class='agent-history-item'>"
            "<span class='agent-history-icon'>问</span>"
            f"<span>{html.escape(compact)}</span>"
            "</div>"
        )
    st.markdown("".join(rows), unsafe_allow_html=True)
    st.button(
        "清空当前记录",
        key=f"clear_agent_{scope_id}",
        on_click=_clear_history,
        args=(scope_id,),
        icon=":material/delete_sweep:",
        width="stretch",
    )


def _render_suggestions(scope_id: str, suggestions: list[tuple[str, str]]) -> None:
    cols = st.columns(2)
    for index, (label, question) in enumerate(suggestions):
        if cols[index % 2].button(
            label,
            key=f"suggest_{scope_id}_{index}",
            icon=":material/arrow_outward:",
            width="stretch",
        ):
            _submit_question(scope_id, question)
            st.rerun()


TOOL_LABELS = {
    "get_patient_current_symptoms": "读取患者资料",
    "calculate_risk": "获取风险预测",
    "knowledge_search": "补充医学知识",
}


def _partial_model_thinking(raw_output: str) -> str:
    raw = str(raw_output or "")
    match = re.search(r"<think>\s*(.*?)(?:</think>|$)", raw, flags=re.I | re.S)
    if not match:
        return ""
    return re.sub(r"</?think>", "", match.group(1), flags=re.I).strip()


THINKING_SECTION_LABELS = {
    "关键依据": "关键依据",
    "关键证据": "关键依据",
    "支持依据": "关键依据",
    "反向依据": "反向依据",
    "反向证据": "反向依据",
    "不确定性": "不确定性",
    "综合判断": "综合判断",
    "临床推理": "综合判断",
}


def _thinking_sections(thinking: str) -> list[tuple[str, str]]:
    clean = re.sub(r"</?think>", "", str(thinking or ""), flags=re.I).strip()
    if not clean:
        return []
    aliases = "|".join(
        sorted((re.escape(key) for key in THINKING_SECTION_LABELS), key=len, reverse=True)
    )
    pattern = re.compile(rf"(?:^|[\n。；])\s*({aliases})\s*(?:[:：]|是|为)?", re.I)
    matches = list(pattern.finditer(clean))
    if not matches:
        return [("模型分析", clean)]

    sections: list[tuple[str, str]] = []
    prefix = clean[: matches[0].start()].strip(" \n。；：:")
    if prefix:
        sections.append(("模型分析", prefix))
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(clean)
        content = clean[match.end() : end].strip(" \n。；：:")
        if not content:
            continue
        raw_label = match.group(1)
        canonical = THINKING_SECTION_LABELS.get(raw_label, raw_label)
        sections.append((canonical, content))
    return sections or [("模型分析", clean)]


def _thinking_html(thinking: str) -> str:
    blocks = []
    for label, content in _thinking_sections(thinking):
        blocks.append(
            "<div class='reasoning-analysis-item'>"
            f"<div class='reasoning-analysis-label'>{html.escape(label)}</div>"
            f"<div class='reasoning-analysis-text'>{html.escape(content).replace(chr(10), '<br>')}</div>"
            "</div>"
        )
    return (
        f"<div class='reasoning-analysis'>{''.join(blocks)}</div>"
        if blocks
        else ""
    )


def _timeline_html(steps: list[dict]) -> str:
    rows: list[str] = []
    for step in steps:
        title = html.escape(str(step.get("title") or "核对资料"))
        thinking = str(step.get("thinking") or "").strip()
        detail = str(step.get("detail") or "").strip()
        if thinking:
            detail_block = _thinking_html(thinking)
        else:
            detail_html = html.escape(detail).replace("\n", "<br>")
            detail_block = (
                f"<div class='reasoning-detail'>{detail_html}</div>"
                if detail_html
                else ""
            )
        state_class = " is-error" if step.get("status") == "error" else ""
        rows.append(
            f"<div class='reasoning-step{state_class}'>"
            f"<div class='reasoning-title'>{title}</div>"
            f"{detail_block}</div>"
        )
    return f"<div class='reasoning-timeline'>{''.join(rows)}</div>"


def _source_label(source: object) -> str:
    value = str(source or "").strip()
    lowered = value.lower()
    if value.startswith("阿里百炼模型") or "qwen" in lowered:
        return "医学知识核对"
    if "心脏破裂" in value and (
        "gpu" in lowered
        or "cardiac-rupture" in lowered
        or "垂直模型" in value
        or "预测模型" in value
    ):
        return "心脏破裂预测模型"
    return value


def _run_pending_question(scope_id: str) -> None:
    pending_map = st.session_state.setdefault("pending_agent_questions", {})
    pending = pending_map.pop(scope_id, None)
    if not pending:
        return

    history = _patient_history(scope_id)
    question = str(pending.get("question") or "").strip()
    prior_history = list(pending.get("history") or [])
    steps: list[dict] = []
    step_indexes: dict[tuple[object, ...], int] = {}
    risk_output = ""
    streamed_thinking = ""
    final_output = ""

    with st.chat_message("assistant", avatar=":material/clinical_notes:"):
        status_box = st.status("正在思考…", expanded=True)
        with status_box:
            process_slot = st.empty()
        final_slot = st.empty()

        def update_step(
            key: tuple[object, ...],
            title: str,
            *,
            detail: str | None = None,
            thinking: str | None = None,
            status: str | None = None,
        ) -> None:
            if key not in step_indexes:
                step_indexes[key] = len(steps)
                steps.append({"title": title})
            step = steps[step_indexes[key]]
            step["title"] = title
            if detail is not None:
                step["detail"] = detail
            if thinking is not None:
                step["thinking"] = thinking
            if status is not None:
                step["status"] = status
            process_slot.markdown(_timeline_html(steps), unsafe_allow_html=True)

        def on_event(event: dict) -> None:
            nonlocal risk_output, streamed_thinking, final_output
            event_type = str(event.get("type") or "")
            if event_type == "phase":
                phase = str(event.get("phase") or "")
                iteration = event.get("iteration", 0)
                tool = str(event.get("tool") or "")
                if phase == "Reason":
                    update_step(
                        ("Reason", iteration),
                        str(event.get("title") or "明确查询内容"),
                        detail=str(event.get("detail") or "正在确定本次需要读取的患者资料"),
                    )
                elif phase == "Act":
                    update_step(
                        ("tool", iteration, tool),
                        TOOL_LABELS.get(tool, tool),
                        detail=str(event.get("detail") or "正在读取并核对相关资料"),
                    )
                elif phase == "Observation":
                    update_step(
                        ("tool", iteration, tool),
                        TOOL_LABELS.get(tool, tool),
                        detail=str(event.get("label") or "").strip(),
                        status=str(event.get("status") or "success"),
                    )
                elif phase == "Final":
                    update_step(
                        ("Final",),
                        str(event.get("title") or "整理回答"),
                        detail=str(event.get("detail") or "正在根据已获取内容整理回答"),
                    )
            elif event_type == "risk_start":
                return
            elif event_type == "context_progress":
                context_key = next(
                    (
                        key
                        for key in reversed(step_indexes)
                        if key[-1:] == ("get_patient_current_symptoms",)
                    ),
                    ("tool", 0, "get_patient_current_symptoms"),
                )
                update_step(
                    context_key,
                    TOOL_LABELS["get_patient_current_symptoms"],
                    detail=str(event.get("label") or "正在整理临床资料"),
                )
            elif event_type == "risk_retry":
                risk_key = next(
                    (key for key in reversed(step_indexes) if key[-1:] == ("calculate_risk",)),
                    ("tool", 0, "calculate_risk"),
                )
                update_step(
                    risk_key,
                    TOOL_LABELS["calculate_risk"],
                    detail="预测服务暂时不可用，正在切换备用服务",
                )
            elif event_type == "risk_think_delta":
                streamed_thinking += str(event.get("delta") or "")
                risk_key = next(
                    (key for key in reversed(step_indexes) if key[-1:] == ("calculate_risk",)),
                    ("tool", 0, "calculate_risk"),
                )
                update_step(
                    risk_key,
                    TOOL_LABELS["calculate_risk"],
                    thinking=streamed_thinking.strip(),
                )
            elif event_type == "risk_delta":
                risk_output += str(event.get("delta") or "")
                thinking = _partial_model_thinking(risk_output)
                if thinking and not streamed_thinking:
                    risk_key = next(
                        (key for key in reversed(step_indexes) if key[-1:] == ("calculate_risk",)),
                        ("tool", 0, "calculate_risk"),
                    )
                    update_step(
                        risk_key,
                        TOOL_LABELS["calculate_risk"],
                        thinking=thinking,
                    )
            elif event_type == "risk_complete":
                thinking = str(event.get("thinking") or "").strip()
                if thinking:
                    risk_key = next(
                        (key for key in reversed(step_indexes) if key[-1:] == ("calculate_risk",)),
                        ("tool", 0, "calculate_risk"),
                    )
                    update_step(
                        risk_key,
                        TOOL_LABELS["calculate_risk"],
                        thinking=thinking,
                    )
            elif event_type == "final_delta":
                final_output += str(event.get("delta") or "")
                if final_output.strip():
                    final_slot.markdown(final_output + " ▌")

        try:
            response = ask_agent(
                scope_id,
                question,
                history=prior_history,
                event_callback=on_event,
            )
        except Exception as exc:
            response = {
                "content": f"当前无法完成辅助诊断：{type(exc).__name__}",
                "sources": [],
                "trace": [],
                "reasoning": {"duration_seconds": 0, "trace": [], "risk_runs": []},
            }

        duration = float(response.get("reasoning", {}).get("duration_seconds") or 0)
        failed = response.get("mode") == "react-unavailable"
        status_box.update(
            label=(f"推理中断（用时 {duration:.1f} 秒）" if failed else f"已思考（用时 {duration:.1f} 秒）"),
            state="error" if failed else "complete",
            expanded=False,
        )
        final_slot.markdown(str(response.get("content") or "当前没有可展示的最终回答。"))

    message = {"role": "assistant", **response}
    history.append(message)
    append_chat_message(scope_id, message)


def _render_reasoning(message: dict) -> None:
    reasoning = message.get("reasoning") or {}
    trace = reasoning.get("trace") or message.get("trace") or []
    risk_runs = reasoning.get("risk_runs") or []
    react_steps = message.get("react_steps") or []
    if not trace and not risk_runs and not react_steps:
        return

    duration = float(reasoning.get("duration_seconds") or 0)
    with st.expander(f"已思考（用时 {duration:.1f} 秒）", expanded=False):
        timeline_steps: list[dict] = []
        risk_run = risk_runs[0] if risk_runs else {}
        risk_thinking = str((risk_run.get("prediction") or {}).get("thinking") or "").strip()
        if react_steps:
            for item in react_steps:
                phase = str(item.get("phase") or "")
                if phase == "Reason":
                    title = str(item.get("title") or "明确查询内容")
                    if title == "分析患者问题":
                        title = "明确查询内容"
                    elif title == "复核证据是否充分":
                        title = "补充所需资料"
                    timeline_steps.append(
                        {
                            "title": title,
                            "detail": str(item.get("summary") or "").strip(),
                        }
                    )
                elif phase == "Observation":
                    tool = str(item.get("tool") or "核对资料")
                    step = {
                        "title": TOOL_LABELS.get(tool, tool),
                        "detail": str(item.get("summary") or "").strip(),
                        "status": str(item.get("status") or "success"),
                    }
                    if tool == "calculate_risk" and risk_thinking:
                        step["thinking"] = risk_thinking
                    timeline_steps.append(step)
                elif phase == "Final":
                    title = str(item.get("title") or "整理回答")
                    if title == "形成辅助判断":
                        title = "整理预测结果" if risk_run else "整理回答"
                    timeline_steps.append(
                        {
                            "title": title,
                            "detail": str(item.get("summary") or "").strip(),
                        }
                    )
        else:
            timeline_steps.append(
                {"title": "明确查询内容", "detail": "确定本次需要读取的患者资料"}
            )
            for item in trace:
                tool = str(item.get("tool") or "核对资料")
                step = {
                    "title": TOOL_LABELS.get(tool, tool),
                    "detail": str(item.get("observation") or "").strip(),
                    "status": str(item.get("status") or "success"),
                }
                if tool == "calculate_risk" and risk_thinking:
                    step["thinking"] = risk_thinking
                timeline_steps.append(step)
            timeline_steps.append(
                {
                    "title": "整理预测结果" if risk_run else "整理回答",
                    "detail": "根据已获取内容整理回答",
                }
            )
        st.markdown(_timeline_html(timeline_steps), unsafe_allow_html=True)


def _render_message(message: dict) -> None:
    role = str(message.get("role") or "assistant")
    content = str(message.get("content") or "")
    if role == "user":
        safe_content = html.escape(content).replace("\n", "<br>")
        st.markdown(
            "<div class='agent-user-message'>"
            f"<div class='agent-user-bubble'>{safe_content}</div>"
            "<div class='agent-user-avatar'>我</div>"
            "</div>",
            unsafe_allow_html=True,
        )
        return

    with st.chat_message("assistant", avatar=":material/clinical_notes:"):
        _render_reasoning(message)
        st.markdown(content)
        normalized_sources = dict.fromkeys(
            label
            for source in message.get("sources", [])
            if (label := _source_label(source))
        )
        source_chips = "".join(
            f"<span class='tool-chip'>来源：{html.escape(label)}</span>"
            for label in normalized_sources
        )
        if source_chips:
            st.markdown(
                f"<div class='tool-strip'>{source_chips}</div>",
                unsafe_allow_html=True,
            )


def _render_empty_chat(scope_id: str, suggestions: list[tuple[str, str]]) -> None:
    st.markdown(
        "<div class='agent-chat-empty'>"
        "<div class='agent-chat-empty-icon'>诊</div>"
        "<div class='agent-chat-empty-title'>需要核对什么？</div>"
        "<div class='agent-chat-empty-sub'>可选择下方常用问题，或在底部输入内容。</div>"
        "</div>",
        unsafe_allow_html=True,
    )
    _render_suggestions(scope_id, suggestions)


def render() -> None:
    render_header("辅助诊断")

    patients = get_patients(limit=240)
    if not patients:
        st.info("当前数据表中没有患者记录。")
        return

    pending_patient_id = consume_pending_patient_id()
    known_ids = {row["patient_id"] for row in patients}
    requested_ids = [
        pending_patient_id,
        st.session_state.get("selected_patient_id"),
        st.session_state.get("agent_scope_selector"),
    ]
    for requested_id in requested_ids:
        requested_id = normalize_patient_id(requested_id)
        if requested_id and requested_id not in known_ids:
            try:
                patients.insert(0, get_patient_summary(requested_id))
                known_ids.add(requested_id)
            except KeyError:
                pass

    patient_ids = [row["patient_id"] for row in patients]
    scope_options = patient_ids
    selected_patient = normalize_patient_id(st.session_state.get("selected_patient_id"))
    initial_scope = selected_patient if selected_patient in scope_options else patient_ids[0]
    if pending_patient_id in scope_options:
        st.session_state.agent_scope_selector = pending_patient_id
    elif st.session_state.get("agent_scope_selector") not in scope_options:
        st.session_state.agent_scope_selector = initial_scope

    left_col, chat_col = st.columns([0.86, 2.14], gap="large", vertical_alignment="top")

    with left_col.container(border=True, height=485, key="agent_left_panel"):
        st.markdown(
            "<div class='agent-panel-title'>当前患者</div>"
            "<div class='agent-panel-sub'>选择患者，或按编号查看患者资料</div>",
            unsafe_allow_html=True,
        )
        lookup_col, lookup_action = st.columns([3, 1], vertical_alignment="bottom")
        lookup_id = lookup_col.text_input(
            "按患者编号查找",
            placeholder="例如 XD-AB12CD34EF",
            key="agent_lookup_id",
            label_visibility="collapsed",
        )
        if lookup_action.button("查找", width="stretch", key="agent_lookup_button"):
            try:
                loaded_id = get_patient_summary(normalize_patient_id(lookup_id))["patient_id"]
                st.session_state.selected_patient_id = loaded_id
                st.session_state.agent_scope_selector = loaded_id
            except (KeyError, ValueError):
                st.error("未找到该患者编号，请检查后重试。")

        scope_id = st.selectbox(
            "当前患者",
            scope_options,
            key="agent_scope_selector",
            format_func=lambda value: _scope_label(value, patients),
            persist_state="session",
        )
        st.session_state.selected_patient_id = scope_id
        detail = get_patient_detail(scope_id)
        _render_patient_context(scope_id, detail)

        st.button(
            "查看病情详情",
            key=f"agent_to_workspace_{scope_id}",
            icon=":material/clinical_notes:",
            on_click=_open_patient_detail,
            args=(scope_id,),
            width="stretch",
        )

        history = _patient_history(scope_id)
        _render_history_summary(scope_id, history)

    suggestions = PATIENT_SUGGESTIONS
    with chat_col.container(key="agent_chat_panel"):
        st.markdown(
            "<div class='agent-chat-head'>"
            "<div><div class='agent-chat-title'>辅助诊断记录</div>"
            f"<div class='agent-chat-sub'>{html.escape(_scope_label(scope_id, patients))}</div></div>"
            f"<div class='agent-chat-count'>{len(history) // 2} 轮问答</div>"
            "</div>",
            unsafe_allow_html=True,
        )
        with st.container(border=True, height=350, key="agent_messages"):
            if history:
                for message in history:
                    _render_message(message)
            else:
                _render_empty_chat(scope_id, suggestions)
            if scope_id in st.session_state.setdefault("pending_agent_questions", {}):
                _run_pending_question(scope_id)

        with st.container(key="agent_input"):
            question = st.chat_input(
                "输入需要核对的问题…",
                key=f"agent_chat_{scope_id}",
                submit_mode="disable",
            )
        if question:
            _submit_question(scope_id, question)
            st.rerun()
