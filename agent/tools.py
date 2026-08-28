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
        "content": "数据库 label 是回顾性队列结局，不是未来风险概率。当前系统未接入经过验证的预测模型。",
        "source": "本地审核知识条目 / CR-KB-005",
    },
]


def get_patient_timeline(patient_id: str) -> dict[str, Any]:
    """Read one deidentified patient's relative clinical timeline."""
    if patient_id == COHORT_SCOPE_ID:
        return {
            "scope": COHORT_SCOPE_ID,
            "window_days": 15,
            "window_label": "15天窗口",
            "event_count": 0,
            "events": [],
            "notice": "时间轴工具仅适用于单个患者；全队列问题请使用 calculate_risk 或 extract_clinical_features。",
            "sources": [DATABASE_SOURCE],
        }

    from services.data_api import get_patient_timeline as load_timeline

    events = load_timeline(patient_id)
    return {
        "patient_id": patient_id,
        "window_days": 15,
        "window_label": "15天窗口",
        "event_count": len(events),
        "events": events,
        "privacy_notice": "仅返回相对时间和脱敏结构化摘要。",
        "sources": sorted({event.get("source", "") for event in events if event.get("source")}),
    }


def extract_clinical_features(patient_id: str, focus: str = "") -> dict[str, Any]:
    """Extract structured features for one patient or summarize features for the full cohort."""
    if patient_id == COHORT_SCOPE_ID:
        from services.data_api import get_cohort_metrics, get_feature_coverage, get_patient_screen

        metrics = get_cohort_metrics()
        screening = get_patient_screen(focus or "综合复核", limit=10)
        priority = screening["items"]
        return {
            "scope": COHORT_SCOPE_ID,
            "cohort_features": {
                "patient_count": metrics["total"],
                "encounter_count": metrics["total"],
                "record_unit": "就诊样本",
                "outcome_distribution": {
                    "break": metrics["break_count"],
                    "nonbreak": metrics["nonbreak_count"],
                },
                "group_statistics": metrics["groups"],
                "feature_coverage": get_feature_coverage(),
                "priority_records": [
                    {
                        "patient_id": row["patient_id"],
                        "age": row["age"],
                        "gender": row["gender"],
                        "diagnosis": row["diagnosis"],
                        "cohort_group": row["cohort_group"],
                        "signal_count": row["signal_count"],
                        "factors": row["factors"],
                        "missing_count": row["missing_count"],
                    }
                    for row in priority
                ],
                "screening": {
                    "focus": screening["focus"],
                    "mode": screening["mode"],
                    "scanned_rows": screening["scanned_rows"],
                    "matched_rows": screening["matched_rows"],
                    "scanned_tables": screening["scanned_tables"],
                    "ranking_complete": screening["ranking_complete"],
                    "match_count_complete": screening["match_count_complete"],
                    "ranking_rule": screening["ranking_rule"],
                },
            },
            "notice": "队列统计来自全部数据库记录；重点记录按指定 focus 执行透明规则筛查，label 是回顾性结局。",
            "sources": [
                f"{DATABASE_SOURCE} / break_data",
                f"{DATABASE_SOURCE} / nonbreak_data",
                "结构化字段解析规则",
            ],
        }

    from services.data_api import get_patient_detail

    detail = get_patient_detail(patient_id)
    pairing_issues = [
        item["title"]
        for item in detail["evidence"].get("missing", [])
        if "无法可靠" in item.get("title", "")
    ]
    return {
        "patient_id": patient_id,
        "profile": detail["profile"],
        "review": detail["review"],
        "important_features": detail["important_features"][:12],
        "features": detail["evidence"],
        "latest_observations": {
            "vitals": detail["observations"].get("vitals", [])[:12],
            "laboratory": detail["observations"].get("laboratory", [])[:12],
        },
        "data_quality": {
            "event_pairing_reliable": not pairing_issues,
            "issues": pairing_issues,
            "rule": (
                "只有单项且元数据唯一时才配对名称、数值、单位和时间；"
                "聚合集合不按列表位置猜测对应关系。"
            ),
        },
        "privacy_notice": "原始 regno、admno、绝对日期与自由文本未提供给智能体。",
        "sources": [DATABASE_SOURCE, "结构化字段解析规则"],
    }


def calculate_risk(patient_id: str, focus: str = "") -> dict[str, Any]:
    """Read the transparent review-priority result; never invent a model probability."""
    if patient_id == COHORT_SCOPE_ID:
        from services.data_api import get_cohort_metrics, get_patient_screen

        metrics = get_cohort_metrics()
        screening = get_patient_screen(focus or "综合复核", limit=10)
        priority = screening["items"]
        return {
            "scope": COHORT_SCOPE_ID,
            "cohort": {
                "patient_count": metrics["total"],
                "encounter_count": metrics["total"],
                "record_unit": "就诊样本",
                "outcome_distribution": {
                    "break": metrics["break_count"],
                    "nonbreak": metrics["nonbreak_count"],
                },
                "break_rate": metrics["break_rate"],
            },
            "priority_records": [
                {
                    "patient_id": row["patient_id"],
                    "cohort_group": row["cohort_group"],
                    "diagnosis": row["diagnosis"],
                    "review_level": row["risk_level"],
                    "signal_count": row["signal_count"],
                    "factors": row["factors"],
                    "missing_count": row["missing_count"],
                }
                for row in priority
            ],
            "screening": {
                "focus": screening["focus"],
                "mode": screening["mode"],
                "scanned_rows": screening["scanned_rows"],
                "matched_rows": screening["matched_rows"],
                "scanned_tables": screening["scanned_tables"],
                "ranking_complete": screening["ranking_complete"],
                "match_count_complete": screening["match_count_complete"],
                "ranking_rule": screening["ranking_rule"],
            },
            "model_status": "No predictive model connected",
            "probability": None,
            "trend_available": False,
            "notice": (
                "结果是回顾性标签与透明特征规则生成的数据复核优先级，"
                "不是模型预测概率；数据库没有连续风险分数。"
            ),
            "sources": [DATABASE_SOURCE, "结构化字段解析规则"],
        }

    from services.data_api import get_patient_review

    review = get_patient_review(patient_id)
    current = review["current"]
    pairing_issues = [
        item.get("title", "")
        for item in review.get("missing", [])
        if "无法可靠" in item.get("title", "")
    ]
    return {
        "patient_id": patient_id,
        "risk": current,
        "signals": review["signals"],
        "outcome_label": {
            "value": current.get("cohort_label"),
            "meaning": current.get("cohort_group"),
            "not_equivalent_to": ["死亡结局", "预测风险", "风险概率"],
        },
        "data_quality_issues": pairing_issues,
        "model_status": "No predictive model connected",
        "probability": None,
        "notice": "当前返回数据复核优先级，不是预测概率；大模型不会自行计算风险值。",
        "sources": [DATABASE_SOURCE, "结构化字段解析规则"],
    }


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
            "name": "get_patient_timeline",
            "description": "读取单个患者的相对临床时间轴和脱敏结构化事件。",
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
            "name": "extract_clinical_features",
            "description": "提取单患者结构化特征与数据缺口；在全队列范围返回分组统计、特征覆盖和重点记录。",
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
            "name": "calculate_risk",
            "description": "读取透明数据复核优先级。当前无预测模型，因此不返回风险概率；全队列范围返回结局分布和重点记录。",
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
    "get_patient_timeline": get_patient_timeline,
    "extract_clinical_features": extract_clinical_features,
    "calculate_risk": calculate_risk,
    "knowledge_search": knowledge_search,
}

PATIENT_CONTEXT_TOOLS = {
    "get_patient_timeline",
    "extract_clinical_features",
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
