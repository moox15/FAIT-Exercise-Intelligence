import unittest

from src.validation.movement_quality import (
    AssessmentContext,
    IndicatorDefinition,
    evaluate_exercise_indicators,
    evaluate_indicator_eligibility,
)


def definition(**overrides):
    values = {
        "indicator_id": "squat_candidate_observation",
        "definition_version": "0.1.0-draft",
        "status": "draft",
        "supported_views": ("side",),
        "required_features": ("left_knee_rom", "right_knee_rom"),
        "minimum_valid_samples": 5,
        "rationale_reference": None,
        "protocol_version": None,
        "expert_reviewed": False,
        "validation_report_id": None,
    }
    values.update(overrides)
    return IndicatorDefinition(**values)


def context(**overrides):
    values = {
        "camera_view": "side",
        "observed_features": {"left_knee_rom": 60.0, "right_knee_rom": 58.0},
        "valid_sample_counts": {"left_knee_rom": 20, "right_knee_rom": 20},
        "safety_decision": "allow",
        "evidence_record_ids": ("evidence_pseudo_001",),
    }
    values.update(overrides)
    return AssessmentContext(**values)


class EligibilityGateTests(unittest.TestCase):
    def test_draft_indicator_cannot_be_assessed_even_with_values(self):
        result = evaluate_indicator_eligibility(definition(), context())
        self.assertEqual(result["decision"], "cannot_assess")
        self.assertIn("indicator_not_validated", result["blockers"])
        self.assertFalse(result["automated_feedback_permitted"])

    def test_missing_feature_abstains(self):
        result = evaluate_indicator_eligibility(
            definition(), context(observed_features={"left_knee_rom": 60.0})
        )
        self.assertIn("required_feature_missing:right_knee_rom", result["blockers"])

    def test_insufficient_samples_abstain(self):
        result = evaluate_indicator_eligibility(
            definition(),
            context(valid_sample_counts={"left_knee_rom": 4, "right_knee_rom": 20}),
        )
        self.assertIn("insufficient_valid_samples:left_knee_rom", result["blockers"])

    def test_unsupported_view_abstains(self):
        result = evaluate_indicator_eligibility(
            definition(), context(camera_view="front")
        )
        self.assertIn("unsupported_camera_view", result["blockers"])

    def test_safety_block_is_never_overridden(self):
        result = evaluate_indicator_eligibility(
            definition(status="validated", expert_reviewed=True,
                       rationale_reference="ref", protocol_version="v1",
                       validation_report_id="report_001"),
            context(safety_decision="block"),
        )
        self.assertEqual(result["decision"], "cannot_assess")
        self.assertIn("safety_gate_block", result["blockers"])
        self.assertEqual(result["safety_decision"], "block")

    def test_complete_evidence_only_qualifies_for_human_review(self):
        result = evaluate_indicator_eligibility(
            definition(status="validated", expert_reviewed=True,
                       rationale_reference="ref", protocol_version="v1",
                       validation_report_id="report_001"),
            context(),
        )
        self.assertEqual(result["decision"], "eligible_for_human_review")
        self.assertFalse(result["automated_feedback_permitted"])
        self.assertEqual(result["assessment_status"], "eligibility_only_not_form_assessment")

    def test_exercise_has_no_aggregate_score(self):
        result = evaluate_exercise_indicators([definition()], context())
        self.assertIsNone(result["aggregate_score"])
        self.assertEqual(result["exercise_assessment"], "not_assessed")
        self.assertEqual(result["policy"], "evidence_before_feedback")


if __name__ == "__main__":
    unittest.main()
