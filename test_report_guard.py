import copy
import json
import unittest
from unittest.mock import Mock

from report_guard import get_evidence, review


# Synthetic fixture representing the C103 tool trace; no live LLM is used.
KPIS = {"ctr_percent": 2.0, "conversion_rate_percent": 10.0,
        "cpa_usd": 10.0, "cpc_usd": 1.0}
CHANGES = {key: -50.0 for key in ("impressions", "clicks", "conversions", "spend_usd")}
RECORD = {
    "ticket": "Conversions fell by 50%.",
    "route": "HUMAN_REVIEW",
    "investigation": {
        "campaign_id": "C103", "report": "Volume declined; efficiency stable.",
        "tool_trace": [
            {"tool": "lookup_metrics", "result": {
                "campaign_id": "C103", "percentage_changes": CHANGES,
                "derived_kpis": {"baseline": KPIS, "current": KPIS},
            }},
            {"tool": "lookup_changes", "result": [
                {"campaign_id": "C103", "event_id": "EVT003", "description": "Budget reduced."}
            ]},
        ],
    },
}
GOOD = {
    key: value for key, value in get_evidence(RECORD).items()
    if key != "recorded_changes"
}
GOOD.update({"causation_status": "unproven", "hypotheses": ["Budget change may explain lower volume."],
             "next_steps": ["Verify measurement periods."]})


class TestReportGuard(unittest.TestCase):
    def test_valid_first_attempt(self):
        call = Mock(return_value=json.dumps(GOOD))
        result = review(RECORD, call)
        self.assertTrue(result["validation_passed"])
        self.assertFalse(result["reflection_used"])
        self.assertEqual(call.call_count, 1)
        self.assertEqual(result["route"], "HUMAN_REVIEW")

    def test_wrong_number_triggers_correction(self):
        bad = copy.deepcopy(GOOD)
        bad["current_kpis"]["cpa_usd"] = 15.0
        call = Mock(side_effect=[json.dumps(bad), json.dumps(GOOD)])
        result = review(RECORD, call)
        self.assertTrue(result["validation_passed"])
        self.assertTrue(result["reflection_used"])
        self.assertEqual(call.call_count, 2)
        self.assertIn("expected 10.0, got 15.0", result["attempts"][0]["errors"][0])

    def test_invented_event_fails_closed(self):
        bad = dict(GOOD, event_ids=["EVT999"])
        call = Mock(return_value=json.dumps(bad))
        record = dict(RECORD, route="AUTOMATED_QUEUE")
        result = review(record, call)
        self.assertFalse(result["validation_passed"])
        self.assertEqual(result["route"], "HUMAN_REVIEW")
        self.assertEqual(call.call_count, 2)

    def test_invalid_json_triggers_correction(self):
        call = Mock(side_effect=["not JSON", json.dumps(GOOD)])
        result = review(RECORD, call)
        self.assertTrue(result["validation_passed"])
        self.assertTrue(result["reflection_used"])

    def test_missing_evidence_never_calls_model(self):
        record = copy.deepcopy(RECORD)
        record["investigation"]["tool_trace"].pop()
        call = Mock()
        result = review(record, call)
        self.assertFalse(result["validation_passed"])
        self.assertEqual(result["route"], "HUMAN_REVIEW")
        call.assert_not_called()

    def test_causation_status_rejected(self):
        bad = dict(GOOD, causation_status="proven")
        result = review(RECORD, Mock(return_value=json.dumps(bad)))
        self.assertFalse(result["validation_passed"])

    def test_missing_metric_rejected(self):
        bad = copy.deepcopy(GOOD)
        del bad["current_kpis"]["cpc_usd"]
        result = review(RECORD, Mock(return_value=json.dumps(bad)))
        self.assertFalse(result["validation_passed"])


if __name__ == "__main__":
    unittest.main()
