"""Offline integration tests for the pipeline orchestrator."""
import unittest
from unittest.mock import Mock
from types import SimpleNamespace
from pipeline import run_pipeline, AUTO, HUMAN


class TestPipeline(unittest.TestCase):
    def setUp(self):
        self.exists = Mock(return_value=True)
        self.classify = Mock(return_value=SimpleNamespace(model_dump=lambda: {"priority": "high"}))
        self.route = Mock(return_value=HUMAN)
        self.investigate = Mock(return_value={"campaign_id": "C103", "report": "draft", "tool_trace": []})
        self.review = Mock(return_value={"validation_passed": True, "reflection_used": False,
                                        "route": HUMAN, "report": {"campaign_id": "C103"}})

    def run_case(self, campaign="C103", ticket="Conversion decline"):
        return run_pipeline(campaign, ticket, exists=self.exists, classify=self.classify,
                            route_for=self.route, investigate_fn=self.investigate, review_fn=self.review)

    def test_success(self):
        result = self.run_case(" c103 ")
        self.assertEqual(result["status"], "completed")
        self.assertTrue(result["validation_passed"])
        self.assertEqual(result["route"], HUMAN)
        self.review.assert_called_once()

    def test_unknown_campaign_before_inference(self):
        self.exists.return_value = False
        result = self.run_case("C999")
        self.assertEqual(result["route"], HUMAN)
        self.assertEqual(result["stage"], "input_validation")
        self.classify.assert_not_called()

    def test_empty_ticket(self):
        result = self.run_case(ticket=" ")
        self.assertEqual(result["status"], "failed")
        self.exists.assert_not_called()
        self.classify.assert_not_called()

    def test_investigation_failure(self):
        self.investigate.side_effect = RuntimeError("Required evidence missing")
        result = self.run_case()
        self.assertEqual(result["stage"], "investigation")
        self.assertEqual(result["route"], HUMAN)
        self.review.assert_not_called()

    def test_review_failure_overrides_auto(self):
        self.route.return_value = AUTO
        self.review.return_value = {"validation_passed": False, "reflection_used": True, "route": HUMAN}
        result = self.run_case()
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["route"], HUMAN)
        self.assertTrue(result["reflection_used"])

    def test_review_cannot_downgrade_human(self):
        self.review.return_value["route"] = AUTO
        self.assertEqual(self.run_case()["route"], HUMAN)

    def test_valid_auto_route(self):
        self.route.return_value = AUTO
        self.review.return_value["route"] = AUTO
        self.assertEqual(self.run_case()["route"], AUTO)

    def test_scope_mismatch(self):
        self.investigate.return_value["campaign_id"] = "C102"
        self.assertEqual(self.run_case()["status"], "failed")
        self.review.assert_not_called()


if __name__ == "__main__":
    unittest.main()
