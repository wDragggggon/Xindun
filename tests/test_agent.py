from __future__ import annotations

import json
import unittest

from agent.config import AgentSettings
from agent.react_agent import ClinicalReActAgent
from agent.tools import (
    COHORT_SCOPE_ID,
    TOOL_FUNCTIONS,
    TOOL_SCHEMAS,
    execute_tool,
)
from services.data_api import get_case_replay, get_patient_screen, get_patients


EXPECTED_TOOLS = {
    "get_patient_timeline",
    "extract_clinical_features",
    "calculate_risk",
    "knowledge_search",
}


class _Function:
    def __init__(self, name: str, arguments: dict) -> None:
        self.name = name
        self.arguments = json.dumps(arguments, ensure_ascii=False)


class _ToolCall:
    def __init__(self, call_id: str, name: str, arguments: dict) -> None:
        self.id = call_id
        self.type = "function"
        self.function = _Function(name, arguments)

    def model_dump(self, exclude_none: bool = True) -> dict:
        return {
            "id": self.id,
            "type": self.type,
            "function": {
                "name": self.function.name,
                "arguments": self.function.arguments,
            },
        }


class _Message:
    def __init__(self, content: str = "", tool_calls: list | None = None) -> None:
        self.content = content
        self.tool_calls = tool_calls


class _Choice:
    def __init__(self, message: _Message) -> None:
        self.message = message


class _Completion:
    def __init__(self, message: _Message) -> None:
        self.choices = [_Choice(message)]


class _Completions:
    def __init__(self) -> None:
        self.calls = 0

    def create(self, **kwargs):
        self.calls += 1
        if self.calls == 1:
            return _Completion(
                _Message(
                    tool_calls=[
                        _ToolCall(
                            "call-risk",
                            "calculate_risk",
                            {"patient_id": "WRONG"},
                        )
                    ]
                )
            )
        return _Completion(
            _Message(content="数据库工具返回复核优先级；当前没有预测概率。")
        )


class _Chat:
    def __init__(self) -> None:
        self.completions = _Completions()


class _Client:
    def __init__(self) -> None:
        self.chat = _Chat()


class FourToolAgentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.patient_id = get_patients(limit=2)[0]["patient_id"]

    def test_exactly_four_tools_are_registered(self) -> None:
        schema_names = {
            item["function"]["name"]
            for item in TOOL_SCHEMAS
        }
        self.assertEqual(schema_names, EXPECTED_TOOLS)
        self.assertEqual(set(TOOL_FUNCTIONS), EXPECTED_TOOLS)
        self.assertEqual(len(TOOL_SCHEMAS), 4)

    def test_example_api_key_is_not_treated_as_configured(self) -> None:
        self.assertFalse(AgentSettings(api_key="sk-替换为你的百炼Key").is_configured)

    def test_patient_scope_cannot_be_overridden(self) -> None:
        result = execute_tool(
            "calculate_risk",
            {"patient_id": "WRONG"},
            self.patient_id,
        )
        self.assertEqual(result["patient_id"], self.patient_id)
        self.assertIsNone(result["probability"])

    def test_patient_offline_mode_uses_new_tools(self) -> None:
        result = ClinicalReActAgent(settings=AgentSettings(api_key="")).run(
            self.patient_id,
            "该患者为什么需要重点复核？",
        )
        tools = [step["tool"] for step in result["trace"]]
        self.assertEqual(result["mode"], "local-react-fallback")
        self.assertIn("extract_clinical_features", tools)
        self.assertIn("calculate_risk", tools)
        self.assertIn("knowledge_search", tools)
        self.assertTrue(set(tools).issubset(EXPECTED_TOOLS))

    def test_timeline_tool_reads_selected_patient(self) -> None:
        result = execute_tool(
            "get_patient_timeline",
            {"patient_id": "WRONG"},
            self.patient_id,
        )
        self.assertEqual(result["patient_id"], self.patient_id)
        self.assertGreaterEqual(result["event_count"], 0)

    def test_model_tool_loop_uses_calculate_risk(self) -> None:
        settings = AgentSettings(api_key="sk-test-key-long-enough", model="qwen-plus")
        result = ClinicalReActAgent(settings=settings, client=_Client()).run(
            self.patient_id,
            "当前复核优先级是什么？",
        )
        self.assertEqual(result["mode"], "bailian-react")
        self.assertEqual(result["trace"][0]["tool"], "calculate_risk")

    def test_explicit_single_tool_requests_execute_exactly_one_tool(self) -> None:
        prompts = {
            "get_patient_timeline": (
                "请仅调用 get_patient_timeline，列出当前患者15天窗口中的结构化临床事件。"
            ),
            "extract_clinical_features": (
                "请仅调用 extract_clinical_features，说明可确认的结构化特征和数据缺口。"
            ),
            "calculate_risk": (
                "请仅调用 calculate_risk，说明复核优先级，不要生成风险概率、预测趋势或治疗建议。"
            ),
            "knowledge_search": (
                "请仅调用 knowledge_search，检索低血压和血流动力学信号的复核边界。"
            ),
        }
        agent = ClinicalReActAgent(
            settings=AgentSettings(api_key="sk-test-key-long-enough"),
            client=_Client(),
        )
        for tool_name, prompt in prompts.items():
            with self.subTest(tool=tool_name):
                result = agent.run(self.patient_id, prompt)
                self.assertEqual(result["mode"], "forced-single-tool")
                self.assertEqual(len(result["trace"]), 1)
                self.assertEqual(result["trace"][0]["tool"], tool_name)
                self.assertEqual(
                    result["validation"]["status"],
                    "deterministic-tool-output",
                )

    def test_explicit_single_tool_request_does_not_need_api_key(self) -> None:
        result = ClinicalReActAgent(settings=AgentSettings(api_key="")).run(
            self.patient_id,
            "请仅调用 calculate_risk，说明当前复核优先级。",
        )
        self.assertEqual(result["mode"], "forced-single-tool")
        self.assertEqual([step["tool"] for step in result["trace"]], ["calculate_risk"])

    def test_negated_treatment_clause_does_not_trigger_knowledge_search(self) -> None:
        result = ClinicalReActAgent(settings=AgentSettings(api_key="")).run(
            self.patient_id,
            "说明复核优先级，不要生成风险概率、预测趋势或治疗建议。",
        )
        tools = [step["tool"] for step in result["trace"]]
        self.assertNotIn("knowledge_search", tools)

    def test_cohort_calculate_risk_reads_all_rows(self) -> None:
        result = execute_tool(
            "calculate_risk",
            {"patient_id": "WRONG"},
            COHORT_SCOPE_ID,
        )
        self.assertEqual(result["cohort"]["patient_count"], 63630)
        self.assertEqual(result["cohort"]["outcome_distribution"]["break"], 2303)
        self.assertIsNone(result["probability"])
        self.assertFalse(result["trend_available"])

    def test_cohort_feature_extraction(self) -> None:
        result = execute_tool(
            "extract_clinical_features",
            {"patient_id": "WRONG"},
            COHORT_SCOPE_ID,
        )
        self.assertEqual(result["cohort_features"]["patient_count"], 63630)
        self.assertTrue(result["cohort_features"]["feature_coverage"])

    def test_cohort_focus_is_forwarded_to_screening(self) -> None:
        focus = "哪些就诊样本需要优先补充超声或关键检验？"
        result = execute_tool(
            "extract_clinical_features",
            {"patient_id": "WRONG", "focus": focus},
            COHORT_SCOPE_ID,
        )
        screening = result["cohort_features"]["screening"]
        self.assertEqual(screening["focus"], focus)
        self.assertEqual(screening["mode"], "missing")

    def test_general_screen_uses_complete_break_group_ranking(self) -> None:
        result = get_patient_screen("综合复核", limit=10)
        self.assertEqual(result["scanned_tables"], ["break_data"])
        self.assertEqual(result["scanned_rows"], 2303)
        self.assertEqual(len(result["items"]), 10)

    def test_case_replay_does_not_fabricate_point_in_time_risk(self) -> None:
        patient_id = get_patients(limit=1, cohort_label=1)[0]["patient_id"]
        replay = get_case_replay(patient_id)
        self.assertTrue(replay["snapshots"])
        for snapshot in replay["snapshots"]:
            self.assertIsNone(snapshot["point_in_time_risk"])
            self.assertNotIn("review_signal_count", snapshot)
            self.assertNotIn("risk_level", snapshot)

    def test_knowledge_search(self) -> None:
        result = execute_tool(
            "knowledge_search",
            {"query": "低血压应该如何复核？"},
            self.patient_id,
        )
        self.assertTrue(result["items"])
        self.assertIn("知识条目", result["items"][0]["source"])

    def test_knowledge_search_does_not_substitute_unrelated_entries(self) -> None:
        result = execute_tool(
            "knowledge_search",
            {"query": "感染与抗菌药物"},
            self.patient_id,
        )
        self.assertEqual(result["items"], [])
        self.assertEqual(result["sources"], [])

    def test_treatment_question_uses_knowledge_search(self) -> None:
        result = ClinicalReActAgent(settings=AgentSettings(api_key="")).run(
            COHORT_SCOPE_ID,
            "哪些患者需要进行特定治疗？",
        )
        tools = [step["tool"] for step in result["trace"]]
        self.assertIn("knowledge_search", tools)
        self.assertIn("不足以确定具体治疗", result["content"])
        self.assertTrue(set(tools).issubset(EXPECTED_TOOLS))


if __name__ == "__main__":
    unittest.main()
