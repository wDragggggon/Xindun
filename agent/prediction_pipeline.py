from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

from agent.risk_model import CardiacRuptureRiskModel


PatientRecord = str | dict[str, Any]
ProgressCallback = Callable[[dict[str, Any]], None]
SymptomProvider = Callable[[str], dict[str, Any]]
RiskPredictor = Callable[[str, dict[str, Any]], dict[str, Any]]


def _patient_id(record: PatientRecord) -> str:
    if isinstance(record, str):
        return record.strip().upper()
    for key in ("patient_id", "display_id", "_patient_id"):
        value = str(record.get(key) or "").strip().upper()
        if value:
            return value
    return ""


def _database_patient_records() -> list[dict[str, Any]]:
    from services.database import iter_patient_locations

    return [
        {
            "patient_id": display_id,
            "source_table": table,
            "source_rowid": rowid,
        }
        for table, rowid, display_id in iter_patient_locations()
    ]


def _model_output(result: dict[str, Any]) -> dict[str, Any]:
    prediction = result.get("prediction") or {}
    fields = prediction.get("fields") or {}
    return {
        "rupture_label": fields.get("rupture_label"),
        "rupture_time_window": fields.get("rupture_time_window"),
        "evidence_confidence": fields.get("evidence_confidence"),
        "explanation": fields.get("explanation"),
        "thinking": prediction.get("thinking"),
        "answer": prediction.get("answer"),
    }


def run_all_patient_rupture_pipeline(
    patient_records: Iterable[PatientRecord] | None = None,
    *,
    limit: int | None = None,
    symptom_provider: SymptomProvider | None = None,
    risk_predictor: RiskPredictor | None = None,
    progress_callback: ProgressCallback | None = None,
) -> dict[str, Any]:
    """Read patient contexts and return cardiac-rupture model outputs as JSON-ready data.

    When ``patient_records`` is omitted, all de-identified encounters in the
    configured SQLite database are used. ``limit`` is useful for a small test
    batch before starting a full-database run.
    """
    if symptom_provider is None:
        from agent.tools import get_patient_current_symptoms

        symptom_provider = get_patient_current_symptoms

    if risk_predictor is None:
        model = CardiacRuptureRiskModel()

        def risk_predictor(patient_id: str, context: dict[str, Any]) -> dict[str, Any]:
            return model.predict_with_context(patient_id, context)

    raw_records = list(patient_records) if patient_records is not None else _database_patient_records()
    patient_ids: list[str] = []
    seen: set[str] = set()
    for record in raw_records:
        patient_id = _patient_id(record)
        if patient_id and patient_id not in seen:
            patient_ids.append(patient_id)
            seen.add(patient_id)

    if limit is not None:
        patient_ids = patient_ids[: max(0, int(limit))]

    results: list[dict[str, Any]] = []
    total = len(patient_ids)
    for index, patient_id in enumerate(patient_ids, start=1):
        try:
            context = symptom_provider(patient_id)
            if context.get("error"):
                raise RuntimeError(str(context["error"]))
            prediction_result = risk_predictor(patient_id, context)
            if prediction_result.get("error"):
                raise RuntimeError(str(prediction_result["error"]))
            item = {
                "patient_id": patient_id,
                "status": "completed",
                "model_output": _model_output(prediction_result),
            }
        except Exception as exc:
            item = {
                "patient_id": patient_id,
                "status": "failed",
                "error": str(exc),
                "model_output": None,
            }
        results.append(item)
        if progress_callback is not None:
            progress_callback(
                {
                    "index": index,
                    "total": total,
                    "patient_id": patient_id,
                    "status": item["status"],
                }
            )

    completed = sum(item["status"] == "completed" for item in results)
    return {
        "total": total,
        "completed": completed,
        "failed": total - completed,
        "results": results,
    }
