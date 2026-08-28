from __future__ import annotations

import unittest

from agent.react_agent import _validate_grounding
from services.data_api import _bundle_rows, _single_number


class DataPairingTests(unittest.TestCase):
    def test_aggregated_lists_are_not_paired_by_position(self) -> None:
        rows = _bundle_rows(
            {
                "项目": "收缩压;舒张压",
                "数值": "19;25;120",
                "时间": "2021-01-01;2021-01-02",
                "cutoff_time": "2021-01-03",
            },
            "项目",
            "数值",
            time_column="时间",
        )
        self.assertEqual([item["item"] for item in rows], ["收缩压", "舒张压"])
        self.assertTrue(all(item["value"] == "—" for item in rows))
        self.assertTrue(all(item["pairing_status"] == "unavailable" for item in rows))

    def test_single_item_can_be_paired(self) -> None:
        rows = _bundle_rows(
            {"项目": "LVEF", "数值": "55", "单位": "%", "cutoff_time": ""},
            "项目",
            "数值",
            unit_column="单位",
        )
        self.assertEqual(rows[0]["value"], "55")
        self.assertEqual(rows[0]["unit"], "%")
        self.assertEqual(rows[0]["pairing_status"], "paired")

    def test_multi_value_lvef_is_not_treated_as_scalar(self) -> None:
        self.assertIsNone(_single_number("27;32;33;34;35;38;40"))


class GroundingValidatorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.evidence = [
            {
                "tool": "extract_clinical_features",
                "result": {
                    "patient_id": "XD-TEST",
                    "lvef": 55,
                    "cohort_group": "心脏破裂组",
                    "outcome_label": {
                        "meaning": "心脏破裂组",
                        "not_equivalent_to": ["死亡结局", "预测风险"],
                    },
                },
            }
        ]

    def test_blocks_numbers_and_outcomes_absent_from_tools(self) -> None:
        problems = _validate_grounding(
            "患者血压为120/70，结局为死亡，远超正常范围。",
            self.evidence,
        )
        self.assertTrue(any("120" in item and "70" in item for item in problems))
        self.assertTrue(any("死亡" in item for item in problems))

    def test_accepts_grounded_facts(self) -> None:
        problems = _validate_grounding(
            "结构化记录中的LVEF为55%，回顾性队列为心脏破裂组。",
            self.evidence,
        )
        self.assertEqual(problems, [])

    def test_blocks_answer_without_tool_call(self) -> None:
        self.assertTrue(_validate_grounding("直接回答", []))

    def test_window_number_must_come_from_tool(self) -> None:
        problems = _validate_grounding(
            "当前15天窗口没有可用的结构化时间轴事件。",
            [{"tool": "get_patient_timeline", "result": {"window_days": 15, "event_count": 0, "events": []}}],
            "请列出当前15天窗口中的结构化临床事件。",
        )
        self.assertEqual(problems, [])

    def test_user_supplied_numbers_are_not_patient_evidence(self) -> None:
        problems = _validate_grounding(
            "该患者血压为120/70。",
            [{"tool": "get_patient_timeline", "result": {"event_count": 0, "events": []}}],
            "该患者血压是不是120/70？",
        )
        self.assertTrue(any("120" in item and "70" in item for item in problems))

    def test_blocks_unsupported_patient_diagnosis(self) -> None:
        problems = _validate_grounding(
            "该患者已经发生心源性休克。",
            [{"tool": "knowledge_search", "result": {"items": [{"title": "血流动力学复核"}]}}],
            "该患者目前情况如何？",
        )
        self.assertTrue(problems)

    def test_blocks_treatment_recommendation(self) -> None:
        problems = _validate_grounding(
            "建议立即使用升压药治疗。",
            [{"tool": "knowledge_search", "result": {"items": [{"title": "治疗边界"}]}}],
            "该患者应该怎么治疗？",
        )
        self.assertTrue(any("治疗" in item or "处置" in item for item in problems))


if __name__ == "__main__":
    unittest.main()
