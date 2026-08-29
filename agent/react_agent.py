from __future__ import annotations

import json
import os
import re
import time
from typing import Any, Callable

from agent.config import (
    AgentSettings,
    get_agent_settings,
    get_knowledge_timeout_seconds,
)
from agent.tools import COHORT_SCOPE_ID


KNOWLEDGE_MODEL = (
    os.getenv("BAILIAN_KNOWLEDGE_MODEL", "").strip() or "deepseek-v4-flash"
)


SYSTEM_PROMPT = """
你是“智能心盾”的临床 ReAct 助手。你必须严格按照下面的循环工作：

Reason：在内部理解用户问题，判断还缺少什么信息；不得向用户输出隐藏思维过程。
Act：从系统提供的三个工具中选择一个或多个并调用。
Observation：读取工具返回结果，判断证据是否足够。
Repeat or Final：证据不足时继续 Reason → Act → Observation；证据足够时生成最终回答。

工具边界：
1. get_patient_current_symptoms：只读取当前患者预测截点前的症状、生命体征、检验、心脏影像、再灌注与病程变化；按近0～1天、2天前、3～14天前三个过去观察窗返回。
2. calculate_risk：调用心脏破裂预测模型，根据同一份预测截点前临床上下文，返回未来14天是否发生心脏破裂、可能时间窗、模型依据与不确定性。
3. knowledge_search：仅当你明确无法解释某个具体医学术语或医学知识点时，生成清晰、独立的 query 后调用。

必须遵守：
1. 回答单患者相关问题前必须调用 get_patient_current_symptoms，不能只根据用户描述或一般医学知识回答。
2. 患者事实只能来自 get_patient_current_symptoms 的 Observation；calculate_risk 返回的是模型预测，不得改写为已经发生的事实。
3. knowledge_search 返回的是模型生成的通用医学知识，不是患者事实，也不是文献检索结果。
4. 用户询问是否会发生心脏破裂、预测标签、发生时间窗、风险等级、证据支持度或其他心脏破裂预测指标时，必须先调用 get_patient_current_symptoms，再调用 calculate_risk；不得自行生成或替代预测模型的结果。
5. 近0～1天、2天前、3～14天前是预测截点之前的观察窗，不是未来破裂的预测时间窗，不得混淆。
6. 工具返回缺失、未知、无法配对或错误时，必须保留该不确定性，不得自行补齐。
7. 不得输出原始 regno、admno、绝对日期、隐藏思维过程或工具未返回的患者事实。
8. 不生成具体医嘱、药物剂量或手术决定；最终判断需要医生结合完整病历复核。
9. 同一患者同一轮问答中 get_patient_current_symptoms 和 calculate_risk 均最多执行一次；已有有效 Observation 后必须复用。
10. calculate_risk 的 <answer> 是预测模型的最终输出，应忠实保留其中的预测标签、时间窗和证据支持度；<think> 只放在可折叠推理记录中，不要混入最终回答。
11. 最终回答只回答用户当前请求。普通症状或病程整理不得追加数据来源声明、工具调用声明、未调用风险模型说明、继续提问邀请或通用免责声明；只有实际调用 calculate_risk 时才简短说明预测结果需临床复核。
12. 不得在最终回答中暴露 GPU 编号、端口、内部模型名、API 地址或其他技术调度信息。
13. 不得在最终回答中复述 Reason、Act、Observation 等过程信息；过程只显示在可折叠推理区域。
14. 只有当你明确不知道某个具体医学术语、机制或知识点，无法继续解释时，才调用 knowledge_search；普通的资料缺失、预测不确定性、反向证据、替代病因、鉴别诊断或证据冲突均不构成调用理由。每轮最多调用一次，不得用它替代患者事实或修改 calculate_risk 的预测标签。
""".strip()


KNOWLEDGE_SYSTEM_PROMPT = """
你是医学知识解释模型。请回答输入的独立医学知识问题，并遵守：
1. 只提供通用医学知识，不推断任何具体患者的诊断、风险或治疗方案。
2. 对存在争议、依赖指南版本或证据不足的内容明确说明不确定性。
3. 不伪造文献、指南名称、研究数据、概率或数值阈值。
4. 未进行外部文献检索时，必须明确这是模型生成的知识说明，不是文献检索结果。
5. 使用简洁中文回答，并指出哪些内容需要临床医生进一步核查。
""".strip()


def _patient_parameter() -> dict[str, Any]:
    return {
        "type": "string",
        "description": "当前脱敏展示编号；实际范围始终由前端选择结果覆盖。",
    }


REACT_TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_patient_current_symptoms",
            "description": (
                "获取当前患者截至预测截点已出现的症状、检查异常和病程变化，"
                "并按近0～1天、2天前、3～14天前三个过去观察窗返回。"
            ),
            "parameters": {
                "type": "object",
                "properties": {"patient_id": _patient_parameter()},
                "required": ["patient_id"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calculate_risk",
            "description": (
                "调用心脏破裂预测模型判断当前患者未来14天是否发生心脏破裂。"
                "当问题涉及心脏破裂预测、风险等级、预测标签、发生时间窗或证据支持度时必须调用。"
            ),
            "parameters": {
                "type": "object",
                "properties": {"patient_id": _patient_parameter()},
                "required": ["patient_id"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "knowledge_search",
            "description": (
                "仅当模型明确不知道某个具体医学术语、机制或知识点，无法继续解释时调用。"
                "资料缺失、预测不确定、反向证据、替代病因和鉴别诊断不应触发。"
                "query 不得包含患者标识或完整病历。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "清晰、独立且不含患者标识的医学知识问题。",
                    }
                },
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    },
]


def _tool_call_payload(call: Any) -> dict[str, Any]:
    if hasattr(call, "model_dump"):
        return call.model_dump(exclude_none=True)
    return {
        "id": call.id,
        "type": "function",
        "function": {
            "name": call.function.name,
            "arguments": call.function.arguments,
        },
    }


def _parse_arguments(raw_arguments: Any) -> dict[str, Any]:
    if isinstance(raw_arguments, dict):
        return dict(raw_arguments)
    try:
        parsed = json.loads(str(raw_arguments or "{}"))
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


AgentEventCallback = Callable[[dict[str, Any]], None]


def _emit(callback: AgentEventCallback | None, event: dict[str, Any]) -> None:
    if callback is None:
        return
    try:
        callback(event)
    except Exception:
        # Rendering failures must not interrupt clinical tool execution.
        return


def _requires_risk_prediction(question: str) -> bool:
    normalized = str(question or "").lower()
    return any(
        term in normalized
        for term in (
            "心脏破裂",
            "是否破裂",
            "破裂风险",
            "风险预测",
            "预测标签",
            "发生时间窗",
            "预测时间窗",
            "证据支持度",
            "rupture",
        )
    )


CLINICAL_MODULE_LABELS = {
    "symptoms": "症状与体格表现",
    "circulation": "生命体征与循环状态",
    "laboratory": "检验指标",
    "cardiac_imaging": "心脏影像",
    "infarction_reperfusion": "心肌梗死与再灌注资料",
    "course": "病历与病程记录",
}


def _question_analysis_summary(question: str, risk_required: bool, iteration: int = 1) -> tuple[str, str]:
    if iteration > 1:
        return (
            "补充所需资料",
            "已有资料尚未覆盖当前问题所需内容，正在补充对应的患者资料或专病预测结果。",
        )
    if risk_required:
        return (
            "明确查询内容",
            "本次需要评估未来14天心脏破裂可能性。先核对近期症状演变、循环与低灌注表现、检验趋势、心脏影像及再灌注资料，再调用专病预测模型。",
        )
    normalized = str(question or "")
    if any(term in normalized for term in ("资料", "缺口", "质量", "对齐")):
        return (
            "明确查询内容",
            "本次需要检查资料完整性与时间对齐情况。先读取截点前病历、检验、影像和生命体征记录，再汇总可用资料及数据缺口。",
        )
    return (
        "明确查询内容",
        "本次需要梳理当前症状和病程变化。先读取预测截点前的病历、生命体征、检验、影像与治疗记录，再按三个观察时间窗归纳。",
    )


def _final_step_title(question: str, risk_required: bool) -> str:
    if risk_required:
        return "整理预测结果"
    normalized = str(question or "")
    if any(term in normalized for term in ("资料", "缺口", "质量", "对齐")):
        return "整理资料情况"
    if any(
        term in normalized
        for term in ("症状", "病程", "变化", "生命体征", "循环", "检验", "影像")
    ):
        return "整理病情变化"
    return "整理回答"


def _action_summary(tool_name: str) -> str:
    return {
        "get_patient_current_symptoms": "正在读取并核对近期病历、症状、生命体征、检验、影像与再灌注记录。",
        "calculate_risk": "正在将整理后的截点前资料提交给心脏破裂专病模型，并读取模型依据与预测结果。",
        "knowledge_search": "正在把尚不明确的医学知识点改写为独立问题，并进行医学知识核对。",
    }.get(tool_name, "正在读取并核对相关资料。")


def _available_clinical_modules(result: dict[str, Any]) -> list[str]:
    available: list[str] = []
    windows = result.get("observation_windows") or {}
    for module, label in CLINICAL_MODULE_LABELS.items():
        if any(
            (window.get("modules") or {}).get(module)
            for window in windows.values()
            if isinstance(window, dict)
        ):
            available.append(label)
    return available


def _final_synthesis_summary(
    observations: list[dict[str, Any]],
    question: str = "",
) -> str:
    risk_result = next(
        (
            item.get("result", {})
            for item in observations
            if item.get("tool") == "calculate_risk"
            and not item.get("result", {}).get("error")
        ),
        None,
    )
    knowledge_used = any(
        item.get("tool") == "knowledge_search"
        and not item.get("result", {}).get("error")
        for item in observations
    )
    if not risk_result and any(
        term in str(question or "") for term in ("资料", "缺口", "质量", "对齐")
    ):
        return "当前资料已完成读取和时间归类，正在汇总可用记录、时间或字段质量提示及尚存的数据缺口。"
    if not risk_result:
        return "当前资料已完成时间窗归类，正在提炼主要症状变化、客观检查变化及仍需关注的资料缺口。"

    prediction = risk_result.get("prediction") or {}
    fields = prediction.get("fields") or {}
    label = str(fields.get("rupture_label") or "").strip()
    if label == "1":
        conclusion = "当前专病模型结果支持未来14天内发生心脏破裂"
    elif label == "0":
        conclusion = "当前专病模型结果暂不支持未来14天内发生心脏破裂"
    else:
        conclusion = "已获得专病模型的心脏破裂预测结果"
    time_window = str(fields.get("rupture_time_window") or "").strip()
    window_label = {
        "day_0": "预测截点当天",
        "day_1_2": "预测截点后1至2天",
        "day_3_14": "预测截点后3至14天",
        "no_rupture_within_14d": "未来14天内不发生",
    }.get(time_window, time_window)
    confidence = str(fields.get("evidence_confidence") or "").strip()
    additions = []
    if window_label:
        additions.append(f"最可能时间窗为{window_label}")
    if confidence:
        additions.append(f"证据支持度为{confidence}")
    if knowledge_used:
        additions.append("已补充核对相关医学知识")
    suffix = "；" + "，".join(additions) if additions else ""
    return f"{conclusion}{suffix}。正在整理模型依据、反向证据与不确定性。"


def _observation_summary(tool_name: str, result: dict[str, Any]) -> str:
    if result.get("error"):
        return f"工具调用失败：{result['error']}"
    if tool_name == "get_patient_current_symptoms":
        counts = result.get("window_event_counts", {})
        modules = _available_clinical_modules(result)
        module_text = "、".join(modules) if modules else "可靠对齐的临床记录"
        quality_count = len(result.get("quality_flags") or [])
        quality_text = (
            f"；另识别到 {quality_count} 类时间或字段质量提示"
            if quality_count
            else ""
        )
        return (
            "已核对近14天的病历、症状、生命体征、检验、影像与再灌注字段；"
            f"可靠纳入 {result.get('event_count', 0)} 条事件，当前资料覆盖{module_text}。"
            f"时间分布为近0～1天 {counts.get('recent_0_1d', 0)} 条、"
            f"2天前 {counts.get('day_2', 0)} 条、"
            f"3～14天前 {counts.get('day_3_14', 0)} 条{quality_text}。"
        )
    if tool_name == "calculate_risk":
        return "已获得未来14天心脏破裂预测结果、时间窗和判断依据。"
    if tool_name == "knowledge_search":
        return "已完成相关医学知识核对，正在用于解释证据关系与不确定性。"
    return "工具已返回 Observation。"


def _model_visible_result(tool_name: str, result: dict[str, Any]) -> dict[str, Any]:
    """Remove deployment metadata before giving an Observation back to the LLM."""
    visible = dict(result)
    for key in ("endpoint", "failed_endpoints", "model"):
        visible.pop(key, None)
    if tool_name == "knowledge_search":
        visible["sources"] = ["医学知识核对"]
    if tool_name == "calculate_risk":
        prediction = result.get("prediction")
        compact_prediction = {}
        if isinstance(prediction, dict):
            compact_prediction = {
                key: prediction[key]
                for key in ("answer", "fields")
                if key in prediction
            }
        keep = (
            "patient_id",
            "available",
            "status",
            "notice",
            "sources",
            "error",
        )
        visible = {key: result[key] for key in keep if key in result}
        if compact_prediction:
            visible["prediction"] = compact_prediction
    if tool_name == "get_patient_current_symptoms":
        keep = (
            "patient_id",
            "as_of",
            "observation_window",
            "window_definitions",
            "event_count",
            "window_event_counts",
            "clinical_input",
            "quality_flags",
            "error",
        )
        visible = {key: result[key] for key in keep if key in result}
    return visible


def _error_response(message: str, trace: list[dict[str, str]] | None = None) -> dict[str, Any]:
    return {
        "content": f"当前无法完成 ReAct 推理：{message}",
        "sources": [],
        "simulated": False,
        "mode": "react-unavailable",
        "model": "unavailable",
        "trace": trace or [],
        "react_steps": [],
        "reasoning": {"duration_seconds": 0, "trace": trace or [], "risk_runs": []},
        "task_drafts": [],
        "validation": {"status": "not-completed", "problems": [message]},
    }


class ClinicalReActAgent:
    """A single Reason → Act → Observation loop backed by structured tool calls."""

    def __init__(
        self,
        settings: AgentSettings | None = None,
        client: Any | None = None,
        knowledge_model: str | None = None,
        risk_predictor: Callable[..., dict[str, Any]] | None = None,
        clinical_context_provider: Callable[[str], dict[str, Any]] | None = None,
    ) -> None:
        self.settings = settings or get_agent_settings()
        self.knowledge_model = (knowledge_model or KNOWLEDGE_MODEL).strip()
        self._client = client
        self._knowledge_client: Any | None = None
        self._risk_predictor = risk_predictor
        self._clinical_context_provider = clinical_context_provider

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        from openai import OpenAI

        self._client = OpenAI(
            api_key=self.settings.api_key,
            base_url=self.settings.base_url,
            timeout=self.settings.timeout_seconds,
            max_retries=1,
        )
        return self._client

    def _query_medical_knowledge(self, query: str) -> dict[str, Any]:
        normalized_query = str(query or "").strip()
        normalized_query = re.sub(
            r"\bXD-[A-Z0-9-]+\b",
            "该患者",
            normalized_query,
            flags=re.I,
        )[:1000]
        if not normalized_query:
            return {"error": "knowledge_search 缺少有效 query", "sources": []}

        try:
            if self._client is not None:
                knowledge_client = self._client
            else:
                if self._knowledge_client is None:
                    from openai import OpenAI

                    self._knowledge_client = OpenAI(
                        api_key=self.settings.api_key,
                        base_url=self.settings.base_url,
                        timeout=get_knowledge_timeout_seconds(),
                        max_retries=0,
                    )
                knowledge_client = self._knowledge_client
            completion = knowledge_client.chat.completions.create(
                model=self.knowledge_model,
                messages=[
                    {"role": "system", "content": KNOWLEDGE_SYSTEM_PROMPT},
                    {"role": "user", "content": normalized_query},
                ],
                temperature=0.1,
                extra_body={"enable_thinking": False},
            )
            answer = (completion.choices[0].message.content or "").strip()
        except Exception as exc:
            return {
                "error": f"医学知识模型调用失败：{type(exc).__name__}",
                "query": normalized_query,
                "sources": [],
            }

        if not answer:
            return {
                "error": "医学知识模型未返回有效内容",
                "query": normalized_query,
                "sources": [],
            }
        source = f"阿里百炼模型 / {self.knowledge_model}"
        return {
            "query": normalized_query,
            "answer": answer,
            "model": self.knowledge_model,
            "knowledge_type": "model_generated_general_medical_knowledge",
            "patient_fact": False,
            "literature_search_performed": False,
            "notice": "这是模型生成的通用医学知识说明，不是文献检索结果或患者事实。",
            "sources": [source],
        }

    def _act(
        self,
        tool_name: str,
        arguments: dict[str, Any],
        scope_id: str,
        event_callback: AgentEventCallback | None = None,
    ) -> dict[str, Any]:
        if tool_name == "knowledge_search":
            return self._query_medical_knowledge(str(arguments.get("query", "")))
        if tool_name == "calculate_risk":
            if self._risk_predictor is None:
                from agent.risk_model import predict_patient_risk

                predictor = predict_patient_risk
            else:
                predictor = self._risk_predictor
            return predictor(scope_id, callback=event_callback)
        if tool_name == "get_patient_current_symptoms":
            if self._clinical_context_provider is not None:
                return self._clinical_context_provider(scope_id)
            from services.clinical_context import get_patient_clinical_context

            return get_patient_clinical_context(
                scope_id,
                progress_callback=event_callback,
            )
        return {"error": f"未知或未启用的工具：{tool_name}", "sources": []}

    @staticmethod
    def _final_answer_instruction(has_risk_prediction: bool) -> str:
        instruction = (
            "工具调用已经完成。现在不再调用工具，只基于以上 Observation 直接回答用户问题。"
            "不要输出 <think>、Reason、Act、Observation 或工具过程。"
        )
        if has_risk_prediction:
            return (
                instruction
                + "忠实保留 calculate_risk 的预测标签、时间窗、证据支持度和解释；"
                "结尾只需用一句话说明预测结果需结合临床资料复核。"
            )
        return (
            instruction
            + "只输出用户要求的临床内容；不得提及未调用 calculate_risk，"
            "不得追加数据来源边界、未来事件排除说明、继续提问邀请或通用免责声明。"
        )

    def _stream_final_answer(
        self,
        client: Any,
        messages: list[dict[str, Any]],
        callback: AgentEventCallback | None,
        has_risk_prediction: bool,
    ) -> str:
        response = client.chat.completions.create(
            model=self.settings.model,
            messages=[
                *messages,
                {
                    "role": "user",
                    "content": self._final_answer_instruction(has_risk_prediction),
                },
            ],
            temperature=0.1,
            stream=True,
            extra_body={"enable_thinking": False},
        )

        # Test doubles and a few compatible gateways may ignore stream=True.
        if hasattr(response, "choices"):
            content = str(response.choices[0].message.content or "").strip()
            if content:
                _emit(callback, {"type": "final_delta", "delta": content})
            return content

        chunks: list[str] = []
        for chunk in response:
            choices = getattr(chunk, "choices", None) or []
            if not choices:
                continue
            delta = getattr(choices[0], "delta", None)
            content = getattr(delta, "content", "") if delta is not None else ""
            if not content:
                continue
            text = str(content)
            chunks.append(text)
            _emit(callback, {"type": "final_delta", "delta": text})
        return "".join(chunks).strip()

    def run(
        self,
        scope_id: str,
        question: str,
        history: list[dict[str, Any]] | None = None,
        event_callback: AgentEventCallback | None = None,
    ) -> dict[str, Any]:
        normalized_question = str(question or "").strip()
        if not normalized_question:
            return _error_response("问题为空")
        if not self.settings.is_configured:
            return _error_response("尚未配置百炼 API Key，无法执行 Reason 步骤")

        messages: list[dict[str, Any]] = [{"role": "system", "content": SYSTEM_PROMPT}]
        for item in (history or [])[-8:]:
            role = item.get("role")
            content = item.get("content")
            if role in {"user", "assistant"} and isinstance(content, str) and content.strip():
                messages.append({"role": role, "content": content[:6000]})

        scope_description = (
            "全部脱敏数据库样本"
            if scope_id == COHORT_SCOPE_ID
            else f"前端当前选择的脱敏展示编号 {scope_id}"
        )
        messages.append(
            {
                "role": "user",
                "content": f"当前查询范围：{scope_description}\n用户问题：{normalized_question}",
            }
        )

        trace: list[dict[str, str]] = []
        react_steps: list[dict[str, Any]] = []
        observations: list[dict[str, Any]] = []
        sources: set[str] = set()
        started_at = time.monotonic()
        risk_required = scope_id != COHORT_SCOPE_ID and _requires_risk_prediction(
            normalized_question
        )
        context_required = scope_id != COHORT_SCOPE_ID

        try:
            client = self._get_client()

            def finalize(
                iteration: int,
                precomputed_answer: str = "",
            ) -> dict[str, Any]:
                completed_tools = {
                    item["tool"]
                    for item in observations
                    if not item.get("result", {}).get("error")
                }
                final_title = _final_step_title(normalized_question, risk_required)
                final_summary = _final_synthesis_summary(
                    observations,
                    normalized_question,
                )
                react_steps.append(
                    {
                        "phase": "Final",
                        "iteration": iteration,
                        "title": final_title,
                        "summary": final_summary,
                    }
                )
                _emit(
                    event_callback,
                    {
                        "type": "phase",
                        "phase": "Final",
                        "iteration": iteration,
                        "title": final_title,
                        "detail": final_summary,
                    },
                )

                final_answer = precomputed_answer.strip()
                if final_answer:
                    _emit(
                        event_callback,
                        {"type": "final_delta", "delta": final_answer},
                    )
                else:
                    final_answer = self._stream_final_answer(
                        client,
                        messages,
                        event_callback,
                        "calculate_risk" in completed_tools,
                    )
                if not final_answer:
                    return _error_response("模型没有返回最终回答", trace)

                duration_seconds = round(time.monotonic() - started_at, 2)
                risk_runs = [
                    item["result"]
                    for item in observations
                    if item["tool"] == "calculate_risk"
                    and item.get("result", {}).get("prediction")
                ]
                result_payload = {
                    "content": final_answer,
                    "sources": sorted(source for source in sources if source),
                    "simulated": False,
                    "mode": "bailian-react",
                    "model": self.settings.model,
                    "knowledge_model": self.knowledge_model,
                    "trace": trace,
                    "react_steps": react_steps,
                    "reasoning": {
                        "duration_seconds": duration_seconds,
                        "trace": trace,
                        "risk_runs": risk_runs,
                    },
                    "task_drafts": [],
                    "validation": {
                        "status": "completed-after-observation",
                        "observation_count": len(observations),
                        "problems": [],
                    },
                }
                _emit(
                    event_callback,
                    {
                        "type": "complete",
                        "duration_seconds": duration_seconds,
                        "trace": trace,
                    },
                )
                return result_payload

            for iteration in range(1, self.settings.max_iterations + 1):
                reason_title, reason_detail = _question_analysis_summary(
                    normalized_question,
                    risk_required,
                    iteration,
                )
                _emit(
                    event_callback,
                    {
                        "type": "phase",
                        "phase": "Reason",
                        "iteration": iteration,
                        "title": reason_title,
                        "detail": reason_detail,
                    },
                )
                react_steps.append(
                    {
                        "phase": "Reason",
                        "iteration": iteration,
                        "title": reason_title,
                        "summary": reason_detail,
                    }
                )
                completion = client.chat.completions.create(
                    model=self.settings.model,
                    messages=messages,
                    tools=REACT_TOOL_SCHEMAS,
                    tool_choice="auto",
                    temperature=0.1,
                    extra_body={"enable_thinking": False},
                )
                assistant = completion.choices[0].message
                tool_calls = assistant.tool_calls or []

                if not tool_calls:
                    if not observations:
                        messages.append(
                            {"role": "assistant", "content": assistant.content or ""}
                        )
                        messages.append(
                            {
                                "role": "user",
                                "content": "尚未获得任何 Observation。请先调用相关工具，再生成最终回答。",
                            }
                        )
                        continue

                    completed_tools = {
                        item["tool"]
                        for item in observations
                        if not item.get("result", {}).get("error")
                    }
                    if context_required and "get_patient_current_symptoms" not in completed_tools:
                        messages.append(
                            {"role": "assistant", "content": assistant.content or ""}
                        )
                        messages.append(
                            {
                                "role": "user",
                                "content": (
                                    "尚未获得当前患者预测截点前的临床事实。"
                                    "请先调用 get_patient_current_symptoms。"
                                ),
                            }
                        )
                        continue
                    if risk_required and "calculate_risk" not in completed_tools:
                        messages.append(
                            {"role": "assistant", "content": assistant.content or ""}
                        )
                        messages.append(
                            {
                                "role": "user",
                                "content": (
                                    "该问题需要心脏破裂预测指标，但尚未获得 calculate_risk 的有效 Observation。"
                                    "请先调用 calculate_risk。"
                                ),
                            }
                        )
                        continue

                    return finalize(iteration, str(assistant.content or ""))

                messages.append(
                    {
                        "role": "assistant",
                        "content": assistant.content or "",
                        "tool_calls": [_tool_call_payload(call) for call in tool_calls],
                    }
                )

                ordered_calls = sorted(
                    tool_calls,
                    key=lambda call: {
                        "get_patient_current_symptoms": 0,
                        "calculate_risk": 1,
                        "knowledge_search": 2,
                    }.get(str(call.function.name), 3),
                )
                for call in ordered_calls:
                    tool_name = str(call.function.name)
                    arguments = _parse_arguments(call.function.arguments)
                    cached_result = next(
                        (
                            item["result"]
                            for item in observations
                            if item["tool"] == tool_name
                            and (
                                tool_name == "knowledge_search"
                                or not item.get("result", {}).get("error")
                            )
                        ),
                        None,
                    )
                    if tool_name in {
                        "get_patient_current_symptoms",
                        "calculate_risk",
                        "knowledge_search",
                    } and cached_result is not None:
                        messages.append(
                            {
                                "role": "tool",
                                "tool_call_id": call.id,
                                "content": json.dumps(
                                    _model_visible_result(tool_name, cached_result),
                                    ensure_ascii=False,
                                    default=str,
                                ),
                            }
                        )
                        continue
                    react_steps.append(
                        {
                            "phase": "Act",
                            "iteration": iteration,
                            "tool": tool_name,
                        }
                    )
                    _emit(
                        event_callback,
                        {
                            "type": "phase",
                            "phase": "Act",
                            "iteration": iteration,
                            "tool": tool_name,
                            "title": "执行临床资料核对",
                            "detail": _action_summary(tool_name),
                        },
                    )
                    result = self._act(
                        tool_name,
                        arguments,
                        scope_id,
                        event_callback=event_callback,
                    )
                    observations.append({"tool": tool_name, "result": result})
                    sources.update(result.get("sources", []))
                    summary = _observation_summary(tool_name, result)
                    status = "error" if result.get("error") else "success"
                    trace.append(
                        {
                            "tool": tool_name,
                            "status": status,
                            "observation": summary,
                        }
                    )
                    _emit(
                        event_callback,
                        {
                            "type": "phase",
                            "phase": "Observation",
                            "iteration": iteration,
                            "tool": tool_name,
                            "status": status,
                            "label": summary,
                        },
                    )
                    react_steps.append(
                        {
                            "phase": "Observation",
                            "iteration": iteration,
                            "tool": tool_name,
                            "status": status,
                            "summary": summary,
                        }
                    )
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": call.id,
                            "content": json.dumps(
                                _model_visible_result(tool_name, result),
                                ensure_ascii=False,
                                default=str,
                            ),
                        }
                    )

                completed_tools = {
                    item["tool"]
                    for item in observations
                    if not item.get("result", {}).get("error")
                }
                requirements_met = (
                    (
                        not context_required
                        or "get_patient_current_symptoms" in completed_tools
                    )
                    and (not risk_required or "calculate_risk" in completed_tools)
                )
                if requirements_met:
                    return finalize(iteration)

            return _error_response(
                f"达到最大 ReAct 循环次数 {self.settings.max_iterations}，仍未形成最终回答",
                trace,
            )
        except Exception as exc:
            return _error_response(f"ReAct 调用失败：{type(exc).__name__}", trace)
