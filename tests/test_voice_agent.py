from __future__ import annotations

import importlib.util
import json
import unittest
from pathlib import Path

from voice_agent.guardrails import ValidationError, process_postcall, validate_postcall


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("validate_workflow", ROOT / "scripts" / "validate_workflow.py")
assert SPEC and SPEC.loader
VALIDATOR = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(VALIDATOR)


def fixture(name: str) -> dict:
    return json.loads((ROOT / "fixtures" / name).read_text(encoding="utf-8"))


class VoiceAgentTests(unittest.TestCase):
    def test_workflow_graph_and_write_surfaces_validate(self) -> None:
        self.assertEqual(VALIDATOR.validate(), [])

    def test_hot_fixture_creates_held_follow_up_and_executes_nothing(self) -> None:
        result = process_postcall(fixture("postcall-hot.json"), fixture("assessment-hot.json"))
        actions = [item["action"] for item in result["intents"]]
        self.assertIn("send_follow_up", actions)
        self.assertEqual(result["executed_actions"], [])
        self.assertTrue(all(item["status"] == "held_for_approval" for item in result["intents"]))

    def test_opt_out_suppresses_follow_up(self) -> None:
        result = process_postcall(fixture("postcall-opt-out.json"), fixture("assessment-opt-out.json"))
        actions = [item["action"] for item in result["intents"]]
        self.assertIn("suppress_contact", actions)
        self.assertNotIn("send_follow_up", actions)
        self.assertTrue(result["opt_out"])

    def test_transcript_opt_out_overrides_model(self) -> None:
        result = process_postcall(fixture("postcall-opt-out.json"), fixture("assessment-hot.json"))
        self.assertTrue(result["opt_out"])
        self.assertNotIn("send_follow_up", [item["action"] for item in result["intents"]])

    def test_missing_disclosure_blocks_follow_up(self) -> None:
        payload = fixture("postcall-hot.json")
        payload["metadata"]["ai_disclosure"] = False
        result = process_postcall(payload, fixture("assessment-hot.json"))
        self.assertNotIn("send_follow_up", [item["action"] for item in result["intents"]])

    def test_invalid_assessment_becomes_review(self) -> None:
        result = process_postcall(fixture("postcall-hot.json"), {"qualification_status": "hot"})
        self.assertEqual(result["analysis_status"], "unavailable")
        self.assertEqual(result["qualification_status"], "review")
        self.assertNotIn("send_follow_up", [item["action"] for item in result["intents"]])

    def test_invalid_payload_is_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            validate_postcall({"event_id": "only-one-field"})


if __name__ == "__main__":
    unittest.main()
