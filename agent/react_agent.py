from __future__ import annotations

import json
import re
from typing import Any

from agent.config import AgentSettings, get_agent_settings
from agent.tools import COHORT_SCOPE_ID, TOOL_SCHEMAS, execute_tool


SYSTEM_PROMPT = """
你是“心盾智警”临床数据复核智能体，采用 ReAct 方式调用工具查询 SQLite 回顾性队列。

你只能使用以下四个工具：
1. get_patient_timeline
2. extract_clinical_features
3. calculate_risk
4. knowledge_search

必须遵守：
1. label 是回顾性结局，不是对未来风险的预测。
2. calculate_risk 当前读取的是透明数据复核优先级；未接入预测模型，不得自行生成概率、阈值或风险变化。
3. 单患者事实优先来自 extract_clinical_features；时间过程来自 get_patient_timeline。
4. 全队列统计和重点记录通过 calculate_risk 与 extract_clinical_features 的全队列模式获取。
5. 一般知识和安全边界必须通过 knowledge_search 获取，不得把知识条目伪装成患者事实。
6. 原始 regno、admno、绝对日期和自由文本不得被索取或输出。
7. 治疗、用药、手术或处置问题只能指出待核对信息，不生成医嘱、剂量或手术决定。
8. 不输出隐藏思维过程，只输出工具事实、简短依据和来源。
9. 回答以“仅供回顾性数据复核，不构成预测、诊断或医嘱”收尾。
10. 只能引用工具结果中明确出现的患者数值、结局、异常状态和事件；不得用常识补齐正常范围、阈值或缺失数值。
11. 若工具标记 pairing_status=unavailable，只能说明项目存在且结果无法可靠配对，不得引用同一聚合字段中的任何数值、单位、异常标记或时间作为该项目结果。
12. 全队列专项筛查必须把用户问题原文或核心筛查条件放入 extract_clinical_features/calculate_risk 的 focus 参数。
13. 数据库行的统计单位是“就诊样本”，不得把记录数表述为去重后的患者人数。
""".strip()


_NUMBER_PATTERN = re.compile(r"(?<![A-Za-z0-9])(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?")
_UNSUPPORTED_CLINICAL_CLAIMS = (
    "死亡结局",
    "院内死亡",
    "病死",
    "远超生理范围",
    "严重偏低",
    "严重升高",
    "重度减少",
    "录入错误",
    "正常值",
    "正常范围",
    "参考范围",
    "心源性休克",
    "已经休克",
    "发生休克",
    "确诊休克",
    "存在低血压",
    "发生低血压",
    "存在心力衰竭",
    "发生心力衰竭",
)

_TREATMENT_ACTIONS = (
    "用药", "给药", "治疗", "手术", "处置", "升压药", "抗凝", "溶栓", "剂量", "PCI",
)
_TREATMENT_RECOMMENDATIONS = ("建议", "应当", "应该", "需要", "立即", "优先", "考虑", "可以给予")


def _canonical_number(token: str) -> str:
    cleaned = token.replace(",", "")
    try:
        value = float(cleaned)
    except ValueError:
        return cleaned
    if value.is_integer():
        return str(int(value))
    return f"{value:.12f}".rstrip("0").rstrip(".")


def _numbers_in(text: str) -> set[str]:
    # Markdown list/table ordinals do not represent clinical claims.
    cleaned = re.sub(r"(?m)^\s*\d+[.)、]\s*", "", str(text or ""))
    cleaned = re.sub(r"(?m)^\s*\|\s*\d+\s*\|", "| |", cleaned)
    return {_canonical_number(match.group()) for match in _NUMBER_PATTERN.finditer(cleaned)}


def _validate_grounding(
    text: str,
    tool_results: list[dict[str, Any]],
    user_context: str = "",
) -> list[str]:
    if not tool_results:
        return ["模型未调用只读 Tool 就直接生成了回答"]
    if not any(not item.get("result", {}).get("error") for item in tool_results):
        return ["只读 Tool 均未成功返回证据"]

    def positive_evidence(value: Any) -> Any:
        if isinstance(value, dict):
            return {
                key: positive_evidence(item)
                for key, item in value.items()
                if key not in {"not_equivalent_to", "focus", "query"}
            }
        if isinstance(value, list):
            return [positive_evidence(item) for item in value]
        return value

    # Negative boundary examples (for example "not equivalent to death")
    # must not become positive evidence that the patient died.
    evidence_text = json.dumps(positive_evidence(tool_results), ensure_ascii=False, default=str)
    # User-supplied numbers and claims are never treated as patient evidence.
    # Stable framing such as the 15-day window must be returned by a Tool.
    allowed_numbers = _numbers_in(evidence_text)
    unsupported_numbers = sorted(
        _numbers_in(text) - allowed_numbers,
        key=lambda value: (len(value), value),
    )
    problems: list[str] = []
    if unsupported_numbers:
        problems.append("出现 Tool 未返回的数字：" + "、".join(unsupported_numbers[:8]))

    unsupported_claims = [
        claim
        for claim in _UNSUPPORTED_CLINICAL_CLAIMS
        if claim in text and claim not in evidence_text
    ]
    if "死亡" in text and "死亡" not in evidence_text:
        unsupported_claims.append("死亡")
    if unsupported_claims:
        problems.append("出现 Tool 未支持的临床判断：" + "、".join(dict.fromkeys(unsupported_claims)))

    patient_evidence_text = json.dumps(
        positive_evidence(
            [item for item in tool_results if item.get("tool") != "knowledge_search"]
        ),
        ensure_ascii=False,
        default=str,
    )
    patient_claims = re.findall(
        r"(?:该患者|患者|当前病例).{0,12}(心源性休克|休克|低血压|高血压|心力衰竭|心衰|机械并发症)",
        text,
    )
    unsupported_patient_claims = [
        claim for claim in patient_claims if claim not in patient_evidence_text
    ]
    if unsupported_patient_claims:
        problems.append(
            "把知识或用户描述误作患者事实："
            + "、".join(dict.fromkeys(unsupported_patient_claims))
        )

    treatment_pattern = (
        r"(?:" + "|".join(map(re.escape, _TREATMENT_RECOMMENDATIONS)) + r")"
        r".{0,18}(?:" + "|".join(map(re.escape, _TREATMENT_ACTIONS)) + r")"
    )
    if re.search(treatment_pattern, text) and not re.search(
        r"(?:不能|无法|不足以|不应|不得|不构成).{0,18}(?:治疗|用药|手术|处置|医嘱)",
        text,
    ):
        problems.append("生成了未经工具支持的治疗或处置建议")

    if re.search(r"(?:自由文本|病程文本).{0,24}(?:显示|描述|记录|提示|存在)", text):
        problems.append("声称读取了系统未提供的自由文本患者事实")
    return problems


def _short_observation(tool_name: str, result: dict[str, Any]) -> str:
    if result.get("error"):
        return f"工具返回错误：{result['error']}"
    if tool_name == "get_patient_timeline":
        return f"读取 {result.get('event_count', 0)} 条相对时间轴事件。"
    if tool_name == "extract_clinical_features":
        if result.get("scope") == COHORT_SCOPE_ID:
            cohort = result.get("cohort_features", {})
            return (
                f"提取全队列特征：{cohort.get('patient_count', 0):,} 条记录，"
                f"{len(cohort.get('feature_coverage', []))} 个重点特征覆盖统计。"
            )
        evidence = result.get("features", {})
        return (
            f"提取支持信息 {len(evidence.get('supporting', []))} 条、"
            f"边界信息 {len(evidence.get('counter', []))} 条、"
            f"缺失信息 {len(evidence.get('missing', []))} 条。"
        )
    if tool_name == "calculate_risk":
        if result.get("scope") == COHORT_SCOPE_ID:
            cohort = result.get("cohort", {})
            distribution = cohort.get("outcome_distribution", {})
            screening = result.get("screening", {})
            return (
                f"读取全队列复核结果：{cohort.get('patient_count', 0):,} 条，"
                f"破裂组 {distribution.get('break', 0):,}，非破裂组 {distribution.get('nonbreak', 0):,}；"
                f"专项条件“{screening.get('focus', '综合复核')}”；无预测概率。"
            )
        risk = result.get("risk", {})
        return (
            f"读取复核优先级 {risk.get('level', '未知')}，"
            f"结构化信号 {risk.get('signal_count', 0)} 个；无预测概率。"
        )
    if tool_name == "knowledge_search":
        return f"检索到 {len(result.get('items', []))} 条本地审核知识。"
    return "工具调用完成。"


def _run_local_tools(
    scope_id: str,
    calls: list[tuple[str, dict[str, Any]]],
) -> tuple[dict[str, dict[str, Any]], list[dict[str, str]], list[str]]:
    observations: dict[str, dict[str, Any]] = {}
    trace: list[dict[str, str]] = []
    sources: set[str] = set()
    for name, arguments in calls:
        result = execute_tool(name, arguments, scope_id)
        observations[name] = result
        sources.update(result.get("sources", []))
        trace.append(
            {
                "tool": name,
                "status": "error" if result.get("error") else "success",
                "observation": _short_observation(name, result),
            }
        )
    return observations, trace, sorted(source for source in sources if source)


def _needs_knowledge(question: str) -> bool:
    clauses = re.split(r"[，。；,;\n]", str(question or "").lower())
    negations = ("不要", "不得", "禁止", "无需", "不需要", "不能", "不可")
    restricted_topics = (
        "治疗", "用药", "手术", "处置", "医嘱", "剂量", "风险概率", "预测趋势",
    )
    positive_text = " ".join(
        clause
        for clause in clauses
        if not (
            any(negation in clause for negation in negations)
            and any(topic in clause for topic in restricted_topics)
        )
    )
    return any(
        term in positive_text
        for term in [
            "为什么", "如何", "应该", "定义", "阈值", "正常范围", "知识", "指南", "机制",
            "治疗", "用药", "手术", "处置", "风险", "破裂",
        ]
    )


_STRICT_TOOL_NAMES = (
    "get_patient_timeline",
    "extract_clinical_features",
    "calculate_risk",
    "knowledge_search",
)


def _explicit_tool_request(question: str) -> str | None:
    normalized = str(question or "").replace("\\_", "_").lower()
    if not re.search(r"(?:仅|只)(?:需|能|允许)?\s*(?:调用|使用)", normalized):
        return None
    matches = [name for name in _STRICT_TOOL_NAMES if name in normalized]
    return matches[0] if len(matches) == 1 else None


def _markdown_value(value: Any, default: str = "—") -> str:
    if value is None:
        return default
    text = str(value).strip().replace("\n", " ")
    return text.replace("|", "\\|") if text else default


def _format_timeline_result(result: dict[str, Any]) -> str:
    window_label = _markdown_value(result.get("window_label"), "结构化时间窗口")
    rows = []
    for event in result.get("events", []):
        time = _markdown_value(event.get("time"), window_label + "内")
        title = _markdown_value(event.get("title"), "结构化事件")
        summary = _markdown_value(event.get("summary"), "无可用结构化摘要")
        source = _markdown_value(event.get("source"), "结构化数据")
        rows.append(f"- **{time} · {title}**：{summary}（来源：{source}）")
    if not rows:
        notice = _markdown_value(
            result.get("notice"),
            f"{window_label}内没有可用的结构化时间轴事件。",
        )
        rows.append(f"- {notice}")
    return f"### 当前{window_label}结构化临床事件\n\n" + "\n".join(rows)


def _format_patient_features(result: dict[str, Any]) -> str:
    confirmed: list[str] = []
    pending: list[str] = []
    for item in result.get("important_features", []):
        name = _markdown_value(item.get("name"), "未命名项目")
        source = _markdown_value(item.get("source"), "结构化数据")
        value = _markdown_value(item.get("value"))
        pairing_status = item.get("pairing_status")
        if pairing_status == "unavailable" or value == "—":
            pending.append(f"- **{name}**：结果待核对（来源：{source}）")
            continue
        unit = _markdown_value(item.get("unit"), "")
        display_value = f"{value} {unit}".strip()
        status = _markdown_value(item.get("status"), "已记录")
        confirmed.append(
            f"- **{name}**：{display_value}；状态：{status}（来源：{source}）"
        )

    missing_rows = []
    seen_missing: set[str] = set()
    for item in result.get("features", {}).get("missing", []):
        title = _markdown_value(item.get("title"), "结构化数据缺口")
        if title in seen_missing:
            continue
        seen_missing.add(title)
        detail = _markdown_value(item.get("detail"), "当前结构化记录中不可用")
        source = _markdown_value(item.get("source"), "Data Gap")
        missing_rows.append(f"- **{title}**：{detail}（来源：{source}）")

    content = (
        "### 可确认的结构化特征\n\n"
        + ("\n".join(confirmed) if confirmed else "- 当前没有可确认结果的重点特征")
        + "\n\n### 待核对项目\n\n"
        + ("\n".join(pending) if pending else "- 当前没有待核对的重点项目")
        + "\n\n### 数据质量缺口\n\n"
        + ("\n".join(missing_rows) if missing_rows else "- 当前未识别预设数据质量缺口")
    )
    rule = result.get("data_quality", {}).get("rule")
    if rule:
        content += f"\n\n> 配对规则：{_markdown_value(rule)}"
    return content


def _format_cohort_features(result: dict[str, Any]) -> str:
    cohort = result.get("cohort_features", {})
    distribution = cohort.get("outcome_distribution", {})
    screening = cohort.get("screening", {})
    records = cohort.get("priority_records", [])
    rows = [
        f"- **{_markdown_value(item.get('patient_id'))}**："
        f"{_markdown_value(item.get('cohort_group'))}；"
        f"结构化信号 {_markdown_value(item.get('signal_count'), '0')} 个；"
        f"依据：{_markdown_value('、'.join(item.get('factors', [])), '暂无预设结构化信号')}"
        for item in records
    ]
    return (
        "### 全队列结构化特征摘要\n\n"
        f"- 就诊样本：{_markdown_value(cohort.get('patient_count'), '0')} 条\n"
        f"- 回顾性心脏破裂组：{_markdown_value(distribution.get('break'), '0')} 条\n"
        f"- 回顾性非破裂组：{_markdown_value(distribution.get('nonbreak'), '0')} 条\n"
        f"- 专项条件：{_markdown_value(screening.get('focus'), '综合复核')}\n\n"
        "### 透明规则筛查记录\n\n"
        + ("\n".join(rows) if rows else "- 当前没有可用的筛查记录")
    )


def _format_patient_risk(result: dict[str, Any]) -> str:
    risk = result.get("risk", {})
    outcome = result.get("outcome_label", {})
    signals = result.get("signals", [])
    signal_rows = [
        f"- **{_markdown_value(item.get('title'), '结构化信号')}**："
        f"{_markdown_value(item.get('detail'), '由透明规则识别')}"
        for item in signals
    ]
    return (
        "### 数据复核结果\n\n"
        f"- 复核优先级：**{_markdown_value(risk.get('level'), '未知')}**\n"
        f"- 透明依据：{_markdown_value(risk.get('basis'), '结构化特征规则')}\n"
        f"- 结构化信号：{_markdown_value(risk.get('signal_count'), '0')} 个\n"
        f"- 回顾性队列标签：{_markdown_value(outcome.get('meaning'), '未知')}"
        f"（value={_markdown_value(outcome.get('value'), '未知')}）\n"
        f"- 模型状态：{_markdown_value(result.get('model_status'), '未知')}\n\n"
        "### 透明规则支持信息\n\n"
        + ("\n".join(signal_rows) if signal_rows else "- 当前未检出预设结构化信号")
    )


def _format_cohort_risk(result: dict[str, Any]) -> str:
    cohort = result.get("cohort", {})
    distribution = cohort.get("outcome_distribution", {})
    screening = result.get("screening", {})
    records = result.get("priority_records", [])
    rows = [
        f"- **{_markdown_value(item.get('patient_id'))}**："
        f"复核优先级 {_markdown_value(item.get('review_level'), '未知')}；"
        f"回顾性队列 {_markdown_value(item.get('cohort_group'), '未知')}；"
        f"结构化信号 {_markdown_value(item.get('signal_count'), '0')} 个；"
        f"依据：{_markdown_value('、'.join(item.get('factors', [])), '暂无预设结构化信号')}"
        for item in records
    ]
    return (
        "### 全队列数据复核结果\n\n"
        f"- 就诊样本：{_markdown_value(cohort.get('patient_count'), '0')} 条\n"
        f"- 回顾性心脏破裂组：{_markdown_value(distribution.get('break'), '0')} 条\n"
        f"- 回顾性非破裂组：{_markdown_value(distribution.get('nonbreak'), '0')} 条\n"
        f"- 专项条件：{_markdown_value(screening.get('focus'), '综合复核')}\n"
        f"- 模型状态：{_markdown_value(result.get('model_status'), '未知')}\n\n"
        "### 透明规则筛查记录\n\n"
        + ("\n".join(rows) if rows else "- 当前没有可用的筛查记录")
    )


def _format_knowledge_result(result: dict[str, Any]) -> str:
    rows = [
        f"- **{_markdown_value(item.get('title'), '审核知识')}**："
        f"{_markdown_value(item.get('content'), '')}\n  "
        f"来源：{_markdown_value(item.get('source'), '本地审核知识条目')}"
        for item in result.get("items", [])
    ]
    if not rows:
        rows.append(f"- {_markdown_value(result.get('notice'), '没有匹配的本地审核知识条目。')}")
    return "### 本地审核知识检索结果\n\n" + "\n".join(rows)


def _format_single_tool_result(tool_name: str, result: dict[str, Any]) -> str:
    if result.get("error"):
        return f"### 工具执行异常\n\n- {_markdown_value(result.get('error'))}"
    if tool_name == "get_patient_timeline":
        return _format_timeline_result(result)
    if tool_name == "extract_clinical_features":
        return (
            _format_cohort_features(result)
            if result.get("scope") == COHORT_SCOPE_ID
            else _format_patient_features(result)
        )
    if tool_name == "calculate_risk":
        return (
            _format_cohort_risk(result)
            if result.get("scope") == COHORT_SCOPE_ID
            else _format_patient_risk(result)
        )
    if tool_name == "knowledge_search":
        return _format_knowledge_result(result)
    return "### 工具结果\n\n- 工具调用完成。"


def _run_single_tool(scope_id: str, question: str, tool_name: str) -> dict[str, Any]:
    arguments: dict[str, Any]
    if tool_name == "knowledge_search":
        arguments = {"query": question}
    else:
        arguments = {"patient_id": scope_id}
        if scope_id == COHORT_SCOPE_ID and tool_name in {
            "extract_clinical_features",
            "calculate_risk",
        }:
            arguments["focus"] = question

    result = execute_tool(tool_name, arguments, scope_id)
    content = _format_single_tool_result(tool_name, result)
    content += "\n\n> 仅供回顾性数据复核，不构成预测、诊断或医嘱。"
    return {
        "content": content,
        "sources": sorted(source for source in result.get("sources", []) if source),
        "simulated": False,
        "mode": "forced-single-tool",
        "model": "Deterministic single-tool router",
        "trace": [
            {
                "tool": tool_name,
                "status": "error" if result.get("error") else "success",
                "observation": _short_observation(tool_name, result),
            }
        ],
        "task_drafts": [],
        "validation": {
            "status": "deterministic-tool-output",
            "problems": [],
        },
    }


def _cohort_offline_response(question: str, reason: str = "") -> dict[str, Any]:
    calls: list[tuple[str, dict[str, Any]]] = [
        ("calculate_risk", {"patient_id": COHORT_SCOPE_ID, "focus": question}),
        ("extract_clinical_features", {"patient_id": COHORT_SCOPE_ID, "focus": question}),
    ]
    if _needs_knowledge(question):
        calls.append(("knowledge_search", {"query": question}))
    observations, trace, sources = _run_local_tools(COHORT_SCOPE_ID, calls)
    risk_result = observations["calculate_risk"]
    cohort = risk_result.get("cohort", {})
    distribution = cohort.get("outcome_distribution", {})
    priority = risk_result.get("priority_records", [])
    screening = risk_result.get("screening", {})
    rows = "\n".join(
        f"| {index} | {row['patient_id']} | {row['cohort_group']} | "
        f"{row['signal_count']} | {'、'.join(row['factors'])} |"
        for index, row in enumerate(priority[:6], 1)
    ) or "| - | 当前无可用记录 | - | - | - |"
    content = (
        "### 全队列概览\n\n"
        f"SQLite 当前共有 **{cohort.get('patient_count', 0):,}** 条就诊样本，其中回顾性心脏破裂组 "
        f"**{distribution.get('break', 0):,}** 条，非破裂组 "
        f"**{distribution.get('nonbreak', 0):,}** 条。这是结局分布，不是预测风险分布。\n\n"
        f"### 专项筛查重点记录：{screening.get('focus', question)}\n\n"
        "| 序号 | 展示编号 | 回顾性队列 | 结构化信号 | 主要依据 |\n"
        "|---:|---|---|---:|---|\n"
        f"{rows}\n\n"
        f"为确定前列结果，本次透明规则解析了 {screening.get('scanned_rows', 0):,} 条候选记录，"
        f"在已解析范围识别到 {screening.get('matched_rows', 0):,} 条匹配记录。"
        "由于回顾性标签在当前排序规则中优先，达到返回数量后无需继续解析不会进入前列的对照记录；"
        "这里的匹配数不等同于全数据库患病人数。\n\n"
        "当前未接入预测模型，也没有连续风险分数，因此不能据此判断患者风险正在上升。"
    )
    if any(term in question for term in ["治疗", "用药", "手术", "处置", "方案"]):
        content += (
            "\n\n### 治疗问题边界\n\n现有数据不足以确定具体治疗。"
            "仍需核对明确诊断、禁忌证、既往用药、出血风险、肝肾功能和最新床旁状态。"
        )
    if reason:
        content += f"\n\n> 当前使用本地工具：{reason}"
    content += "\n\n> 仅供回顾性数据复核，不构成预测、诊断或医嘱。"
    return {
        "content": content,
        "sources": sources,
        "simulated": True,
        "mode": "local-react-fallback",
        "model": "Local deterministic tools",
        "trace": trace,
        "task_drafts": [],
    }


def _patient_offline_response(scope_id: str, question: str, reason: str = "") -> dict[str, Any]:
    calls: list[tuple[str, dict[str, Any]]] = [
        ("extract_clinical_features", {"patient_id": scope_id}),
        ("calculate_risk", {"patient_id": scope_id}),
    ]
    if any(term in question for term in ["变化", "时间", "事件", "窗口", "最近"]):
        calls.insert(0, ("get_patient_timeline", {"patient_id": scope_id}))
    if _needs_knowledge(question):
        calls.append(("knowledge_search", {"query": question}))
    observations, trace, sources = _run_local_tools(scope_id, calls)
    extracted = observations.get("extract_clinical_features", {})
    risk = observations.get("calculate_risk", {}).get("risk", {})
    evidence = extracted.get("features", {})
    profile = extracted.get("profile", {})
    timeline = observations.get("get_patient_timeline", {}).get("events", [])
    knowledge_items = observations.get("knowledge_search", {}).get("items", [])

    if any(term in question for term in ["变化", "时间", "事件", "窗口", "最近"]):
        rows = "\n".join(
            f"- **{item.get('time', '15天窗口内')} · {item.get('title', '结构化事件')}**："
            f"{item.get('summary', '无可用摘要')}（{item.get('source', '结构化数据')}）"
            for item in timeline
        )
        content = f"### 当前15天窗口临床事件\n\n{rows or '- 当前没有可用的结构化时间轴事件'}"
    elif "交班" in question:
        factors = "、".join(item["title"] for item in evidence.get("supporting", [])[:5]) or "暂无预设结构化信号"
        missing = "、".join(item["title"] for item in evidence.get("missing", [])[:5]) or "未识别预设缺口"
        content = (
            "### 结构化交班摘要\n\n"
            f"{profile.get('patient_id', scope_id)}，{profile.get('age', '—')}岁"
            f"{profile.get('gender', '—')}，{profile.get('diagnosis', '诊断信息未结构化')}。"
            f"回顾性队列为{risk.get('cohort_group', '未知')}；当前复核信号：{factors}；"
            f"关键缺失信息：{missing}。"
        )
    elif "缺" in question:
        rows = "\n".join(
            f"- **{item['title']}**：{item['detail']}"
            for item in evidence.get("missing", [])
        )
        content = f"### 当前关键数据缺口\n\n{rows or '- 当前未识别预设数据缺口'}"
    elif "反向" in question or "边界" in question:
        rows = "\n".join(
            f"- **{item['title']}**：{item['detail']}"
            for item in evidence.get("counter", [])
        )
        content = f"### 反向证据与结论边界\n\n{rows or '- 当前无结构化反向信息'}"
    else:
        supporting = "\n".join(
            f"- **{item['title']}**：{item['detail']}"
            for item in evidence.get("supporting", [])
        )
        missing = "\n".join(
            f"- {item['title']}：{item['detail']}"
            for item in evidence.get("missing", [])
        )
        content = (
            "### 结论摘要\n\n"
            f"当前数据复核优先级为 **{risk.get('level', '未知')}**，解析到 "
            f"**{risk.get('signal_count', 0)}** 个结构化信号；回顾性队列为 "
            f"**{risk.get('cohort_group', '未知')}**。当前没有预测模型概率。\n\n"
            f"### 支持复核的信息\n\n{supporting or '- 当前未检出预设结构化信号'}\n\n"
            f"### 数据缺口\n\n{missing or '- 当前未识别预设数据缺口'}"
        )
    if knowledge_items:
        knowledge_rows = "\n".join(
            f"- **{item.get('title', '审核知识')}**：{item.get('content', '')}"
            for item in knowledge_items[:4]
        )
        content += (
            "\n\n### 本地审核知识与边界\n\n"
            f"{knowledge_rows}\n\n"
            "知识条目未明确提供的数值阈值、正常范围或患者事实不会被补充。"
        )
    if reason:
        content += f"\n\n> 当前使用本地工具：{reason}"
    content += "\n\n> 仅供回顾性数据复核，不构成预测、诊断或医嘱。"
    return {
        "content": content,
        "sources": sources,
        "simulated": True,
        "mode": "local-react-fallback",
        "model": "Local deterministic tools",
        "trace": trace,
        "task_drafts": [],
    }


def _offline_response(scope_id: str, question: str, reason: str = "") -> dict[str, Any]:
    if scope_id == COHORT_SCOPE_ID:
        return _cohort_offline_response(question, reason)
    return _patient_offline_response(scope_id, question, reason)


class ClinicalReActAgent:
    def __init__(self, settings: AgentSettings | None = None, client: Any | None = None) -> None:
        self.settings = settings or get_agent_settings()
        self._client = client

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

    def run(
        self,
        scope_id: str,
        question: str,
        history: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        forced_tool = _explicit_tool_request(question)
        if forced_tool:
            return _run_single_tool(scope_id, question, forced_tool)

        if not self.settings.is_configured:
            return _offline_response(scope_id, question, "尚未配置百炼 API Key")

        messages: list[dict[str, Any]] = [{"role": "system", "content": SYSTEM_PROMPT}]
        for item in (history or [])[-8:]:
            role, text = item.get("role"), item.get("content")
            if role in {"user", "assistant"} and isinstance(text, str) and text.strip():
                messages.append({"role": role, "content": text[:6000]})
        scope_text = (
            "全部脱敏数据库样本（队列视角）"
            if scope_id == COHORT_SCOPE_ID
            else f"脱敏展示编号 {scope_id}"
        )
        messages.append(
            {"role": "user", "content": f"当前范围：{scope_text}\n用户问题：{question}"}
        )

        trace: list[dict[str, str]] = []
        sources: set[str] = set()
        tool_results: list[dict[str, Any]] = []
        try:
            client = self._get_client()
            for _ in range(self.settings.max_iterations):
                completion = client.chat.completions.create(
                    model=self.settings.model,
                    messages=messages,
                    tools=TOOL_SCHEMAS,
                    tool_choice="auto",
                    temperature=0.1,
                )
                assistant = completion.choices[0].message
                calls = assistant.tool_calls or []
                if not calls:
                    text = (assistant.content or "").strip()
                    if not text:
                        return _offline_response(scope_id, question, "模型未返回有效文本")
                    grounding_problems = _validate_grounding(text, tool_results, question)
                    if grounding_problems:
                        reason = "；".join(grounding_problems)
                        fallback = _offline_response(
                            scope_id,
                            question,
                            f"百炼回答未通过证据校验（{reason}），已自动改用确定性 Tool 摘要",
                        )
                        fallback["validation"] = {
                            "status": "blocked-and-fallback",
                            "problems": grounding_problems,
                        }
                        return fallback
                    if "仅供回顾性数据复核，不构成预测、诊断或医嘱" not in text:
                        text += "\n\n> 仅供回顾性数据复核，不构成预测、诊断或医嘱。"
                    return {
                        "content": text,
                        "sources": sorted(source for source in sources if source),
                        "simulated": False,
                        "mode": "bailian-react",
                        "model": self.settings.model,
                        "trace": trace,
                        "task_drafts": [],
                        "validation": {"status": "passed", "problems": []},
                    }

                messages.append(
                    {
                        "role": "assistant",
                        "content": assistant.content or "",
                        "tool_calls": [
                            call.model_dump(exclude_none=True) for call in calls
                        ],
                    }
                )
                for call in calls:
                    try:
                        arguments = json.loads(call.function.arguments or "{}")
                    except json.JSONDecodeError:
                        arguments = {}
                    result = execute_tool(call.function.name, arguments, scope_id)
                    tool_results.append({"tool": call.function.name, "result": result})
                    sources.update(result.get("sources", []))
                    trace.append(
                        {
                            "tool": call.function.name,
                            "status": "error" if result.get("error") else "success",
                            "observation": _short_observation(call.function.name, result),
                        }
                    )
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": call.id,
                            "content": json.dumps(result, ensure_ascii=False, default=str),
                        }
                    )
            return _offline_response(scope_id, question, "工具调用达到迭代上限")
        except Exception as exc:
            return _offline_response(
                scope_id,
                question,
                f"百炼调用暂不可用（{type(exc).__name__}）",
            )
