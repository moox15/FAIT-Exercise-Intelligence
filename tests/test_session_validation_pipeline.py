import unittest

from src.validation.session_pipeline import build_session_validation_report


def temporal(status="stream_usable_for_measurements", issues=None):
    return {"status": status, "issues": issues or []}


def camera(status="camera_view_usable_for_review", issues=None):
    return {"status": status, "issues": issues or []}


class SessionValidationPipelineTests(unittest.TestCase):
    def test_both_usable_components_allow_measurement_display(self):
        report = build_session_validation_report(temporal(), camera())
        self.assertEqual(report["status"], "data_quality_usable_for_measurements")
        self.assertTrue(report["measurements_display_allowed"])

    def test_camera_review_blocks_measurement_display(self):
        report = build_session_validation_report(temporal(), camera("review_required", ["declared_camera_view_not_supported"]))
        self.assertEqual(report["status"], "review_required")
        self.assertFalse(report["measurements_display_allowed"])
        self.assertEqual(report["issues"][0]["component"], "camera")

    def test_temporal_review_blocks_measurement_display(self):
        report = build_session_validation_report(temporal("review_required", ["pose_not_detected_in_some_frames"]), camera())
        self.assertEqual(report["status"], "review_required")
        self.assertFalse(report["measurements_display_allowed"])

    def test_insufficient_temporal_data_has_highest_priority(self):
        report = build_session_validation_report(temporal("insufficient_data", ["empty_stream"]), camera("review_required", ["no_camera_frames_available"]))
        self.assertEqual(report["status"], "insufficient_data")

    def test_unknown_component_status_fails_closed(self):
        report = build_session_validation_report(temporal("unexpected"), camera())
        self.assertEqual(report["status"], "review_required")
        self.assertFalse(report["measurements_display_allowed"])

    def test_form_assessment_never_becomes_permitted(self):
        report = build_session_validation_report(temporal(), camera())
        self.assertFalse(report["automated_form_assessment_permitted"])
        self.assertFalse(report["safety_gate_replaced"])

    def test_component_issues_are_preserved_with_provenance(self):
        report = build_session_validation_report(temporal(issues=["frame_index_gaps_observed"]), camera(issues=["required_image_landmarks_missing"]))
        self.assertEqual(report["issue_count"], 2)
        self.assertEqual(report["issues"], [
            {"component": "temporal", "code": "frame_index_gaps_observed"},
            {"component": "camera", "code": "required_image_landmarks_missing"},
        ])

    def test_invalid_issue_shape_is_rejected(self):
        with self.assertRaises(ValueError):
            build_session_validation_report(temporal(issues="not-a-list"), camera())

    def test_invalid_component_input_is_rejected(self):
        with self.assertRaises(TypeError):
            build_session_validation_report(None, camera())


if __name__ == "__main__":
    unittest.main()
