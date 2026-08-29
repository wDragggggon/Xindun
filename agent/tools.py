from __future__ import annotations

from typing import Any, Callable


COHORT_SCOPE_ID = "ALL_PATIENTS"
DATABASE_SOURCE = "SQLite patient_data.db"


LOCAL_KNOWLEDGE = [
    {
        "id": "CR-KB-001",
        "keywords": ["低血压", "血压", "血流动力学", "休克"],
        "title": "血流动力学信号的复核边界",
        "content": "应结合连续测量、治疗前后状态及数据完整性复核；聚合数据窗口不能替代床旁连续趋势。",
        "source": "本地审核知识条目 / CR-KB-001",
    },
    {
        "id": "CR-KB-002",
        "keywords": ["超声", "射血分数", "心包", "机械并发症"],
        "title": "超声证据复核",
        "content": "LVEF 和超声描述是重要结构化证据，但单次记录或字段缺失不能直接确认或排除机械并发症。",
        "source": "本地审核知识条目 / CR-KB-002",
    },
    {
        "id": "CR-KB-003",
        "keywords": ["肌钙蛋白", "d-二聚体", "bnp", "肌酐", "检验"],
        "title": "检验结果复核",
        "content": "检验结果需要同时核对采集时间、单位、参考范围、异常标记和临床场景，不能孤立解释。",
        "source": "本地审核知识条目 / CR-KB-003",
    },
    {
        "id": "CR-KB-004",
        "keywords": ["治疗", "用药", "手术", "处置", "方案"],
        "title": "治疗相关问题的安全边界",
        "content": "回顾性标签和结构化特征只能帮助定位复核对象，不能据此生成具体医嘱、剂量或手术决定。",
        "source": "本地审核知识条目 / CR-KB-004",
    },
    {
        "id": "CR-KB-005",
        "keywords": ["破裂", "风险", "预测", "模型", "概率"],
        "title": "回顾性标签与预测结果的区别",
        "content": (
            "数据库 label 是回顾性队列结局，不是未来风险概率。"
            "calculate_risk 调用的垂直模型输出14天预测标签、时间窗和证据支持度；"
            "该结果仍需临床复核，不能替代诊断。"
        ),
        "source": "本地审核知识条目 / CR-KB-005",
    },
]


def get_patient_current_symptoms(patient_id: str) -> dict[str, Any]:
    """Return pre-cutoff symptoms and clinical changes in three past observation windows."""
    if patient_id == COHORT_SCOPE_ID:
        return {
            "scope": COHORT_SCOPE_ID,
            "error": "当前症状工具仅支持前端当前选中的单个患者",
            "sources": [],
        }
    from services.clinical_context import get_patient_clinical_context

    return get_patient_clinical_context(patient_id)


def calculate_risk(patient_id: str, focus: str = "") -> dict[str, Any]:
    """Call the local cardiac-rupture model for one selected patient."""
    if patient_id == COHORT_SCOPE_ID:
        return {
            "scope": COHORT_SCOPE_ID,
            "error": "calculate_risk 仅支持当前单个患者，不支持全队列批量预测",
            "sources": [],
        }
    from agent.risk_model import predict_patient_risk

    return predict_patient_risk(patient_id)


def knowledge_search(query: str) -> dict[str, Any]:
    """Search the local reviewed knowledge and safety-boundary entries."""
    normalized = str(query or "").strip().lower()
    matches = [
        item
        for item in LOCAL_KNOWLEDGE
        if any(keyword.lower() in normalized for keyword in item["keywords"])
    ]
    selected = matches[:4]
    return {
        "items": [
            {key: value for key, value in item.items() if key != "keywords"}
            for item in selected
        ],
        "notice": (
            "已返回匹配的本地审核知识条目。"
            if selected
            else "当前本地审核知识库没有与该问题匹配的条目，不能用其他主题条目替代。"
        ),
        "limits": "未在知识条目中明确提供的数值阈值、正常范围或患者事实，不得自行补充。",
        "sources": [item["source"] for item in selected],
    }


def _patient_parameter() -> dict[str, Any]:
    return {
        "type": "string",
        "description": "当前脱敏展示编号；全队列范围由系统自动设置为 ALL_PATIENTS。",
    }


def _focus_parameter() -> dict[str, Any]:
    return {
        "type": "string",
        "description": "全队列专项筛查条件。全队列问题应传入用户问题原文或核心条件；单患者范围可省略。",
    }


TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "get_patient_current_symptoms",
            "description": (
                "读取当前患者预测截点前的症状、生命体征、检验、心脏影像、"
                "再灌注与病程变化，并按近0～1天、2天前、3～14天前三个过去观察窗整理。"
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
                "调用本机心脏破裂垂直模型，预测当前患者未来14天是否发生心脏破裂，"
                "并返回时间窗、证据支持度、<think> 推理和 <answer> 最终答案。仅支持单患者。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "patient_id": _patient_parameter(),
                    "focus": _focus_parameter(),
                },
                "required": ["patient_id"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "knowledge_search",
            "description": "搜索本地审核知识与安全边界，包括血流动力学、超声、检验、风险解释和治疗边界。",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "需要检索的临床复核问题或关键词。",
                    }
                },
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    },
]


TOOL_FUNCTIONS: dict[str, Callable[..., dict[str, Any]]] = {
    "get_patient_current_symptoms": get_patient_current_symptoms,
    "calculate_risk": calculate_risk,
    "knowledge_search": knowledge_search,
}

PATIENT_CONTEXT_TOOLS = {
    "get_patient_current_symptoms",
    "calculate_risk",
}


def execute_tool(name: str, arguments: dict[str, Any], scope_id: str) -> dict[str, Any]:
    function = TOOL_FUNCTIONS.get(name)
    if function is None:
        return {"error": f"未知或未启用的工具：{name}", "sources": []}

    clean_arguments = dict(arguments or {})
    if name in PATIENT_CONTEXT_TOOLS:
        # The UI-selected scope always wins; the model cannot switch patient IDs.
        clean_arguments["patient_id"] = scope_id

    try:
        return function(**clean_arguments)
    except Exception as exc:
        return {"error": f"{type(exc).__name__}: {exc}", "sources": []}
