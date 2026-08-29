from __future__ import annotations

import json
import os
from collections import Counter
from copy import deepcopy
from functools import lru_cache
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PREDICTION_PATH = Path(
    "/home/wenlong/project/20251114_DL/shixi/xinzangpolie/train/result/test_prediction.jsonl"
)

TIME_WINDOW_LABELS = {
    "day_0": "当天",
    "day_1": "后1天",
    "day_2": "后2天",
    "day_1_2": "后1至2天",
    "day_3_14": "后3至14天",
    "no_rupture_within_14d": "未来14天内不发生",
}


def get_prediction_path() -> Path:
    configured = os.getenv("PREDICTION_RESULTS_PATH", "").strip()
    path = Path(configured).expanduser() if configured else DEFAULT_PREDICTION_PATH
    return path if path.is_absolute() else PROJECT_ROOT / path


def _prediction_signature(path: Path) -> tuple[str, int, int]:
    resolved = path.resolve()
    if not resolved.is_file():
        return str(resolved), 0, 0
    stat = resolved.stat()
    return str(resolved), stat.st_mtime_ns, stat.st_size


def _risk_level(record: dict[str, Any]) -> str | None:
    """Convert model output to a transparent three-level ordinal group."""
    label = record.get("predicted_label")
    confidence = record.get("predicted_evidence_confidence")
    if label not in (0, 1) or confidence not in {"低", "中", "高"}:
        return None
    if confidence == "低":
        return "MEDIUM"
    return "HIGH" if label == 1 else "LOW"


def _needs_review(record: dict[str, Any]) -> bool:
    return (
        record.get("predicted_label") == 1
        or record.get("predicted_evidence_confidence") == "低"
    )


@lru_cache(maxsize=4)
def _load_prediction_overview(signature: tuple[str, int, int]) -> dict[str, Any]:
    path_text, _, size = signature
    path = Path(path_text)
    if not size or not path.is_file():
        return {
            "available": False,
            "reason": "尚未找到模型预测结果，无法计算科室研判分布。",
            "path": str(path),
        }

    records: list[dict[str, Any]] = []
    invalid_lines = 0
    with path.open("r", encoding="utf-8") as file:
        for line in file:
            if not line.strip():
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                invalid_lines += 1
                continue
            if isinstance(item, dict):
                records.append(item)
            else:
                invalid_lines += 1

    if not records:
        return {
            "available": False,
            "reason": "模型预测结果为空或无法解析，暂不能计算分布。",
            "path": str(path),
        }

    parsed = [
        record
        for record in records
        if record.get("parse_ok")
        and record.get("predicted_label") in (0, 1)
        and record.get("predicted_time_window") in TIME_WINDOW_LABELS
    ]
    positive = [record for record in parsed if record["predicted_label"] == 1]

    window_counter = Counter(record["predicted_time_window"] for record in positive)
    risk_counter = Counter(
        level for record in parsed if (level := _risk_level(record)) is not None
    )
    review_count = sum(_needs_review(record) for record in parsed)
    total = len(parsed)

    return {
        "available": True,
        "scope": "留出测试集",
        "source_file": path.name,
        "total": total,
        "source_record_count": len(records),
        "invalid_record_count": len(records) - total + invalid_lines,
        "predicted_positive_count": len(positive),
        "predicted_positive_rate": len(positive) / total if total else 0.0,
        "time_window_distribution": [
            {"key": key, "label": TIME_WINDOW_LABELS[key], "count": window_counter[key]}
            for key in ("day_0", "day_1", "day_2", "day_1_2", "day_3_14")
            if window_counter[key]
        ],
        "risk_distribution": [
            {"key": key, "label": label, "count": risk_counter[key]}
            for key, label in (("HIGH", "高风险"), ("MEDIUM", "中风险"), ("LOW", "低风险"))
        ],
        "review_distribution": [
            {"key": "REVIEW", "label": "建议复核", "count": review_count},
            {"key": "ROUTINE", "label": "常规随访", "count": total - review_count},
        ],
        "review_count": review_count,
        "review_rate": review_count / total if total else 0.0,
        "risk_rule": (
            "高风险：预测发生且证据支持度为中或高；中风险：证据支持度低；"
            "低风险：预测不发生且证据支持度为中或高。该分层不是校准后的发生概率。"
        ),
        "review_rule": "预测为14天内发生或证据支持度低的记录，列为建议复核。",
    }


def get_prediction_overview() -> dict[str, Any]:
    path = get_prediction_path()
    return deepcopy(_load_prediction_overview(_prediction_signature(path)))
