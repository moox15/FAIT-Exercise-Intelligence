import unittest
from scripts.evaluate_rep_counter import evaluate_records, match_events


class EventMatchingTests(unittest.TestCase):
    def test_one_to_one_matching_with_tolerance(self):
        result = match_events([1000, 2000, 3000], [1100, 2900, 4000], 250)
        self.assertEqual(result["true_positives"], 2)
        self.assertEqual(result["false_positives"], 1)
        self.assertEqual(result["false_negatives"], 1)
        self.assertAlmostEqual(result["precision"], 2/3)
        self.assertAlmostEqual(result["recall"], 2/3)
        self.assertAlmostEqual(result["f1"], 2/3)

    def test_empty_both_sides_is_perfect(self):
        result = match_events([], [], 100)
        self.assertEqual(result["f1"], 1.0)
        self.assertEqual(result["absolute_count_error"], 0)

    def test_tolerance_is_inclusive(self):
        result = match_events([1250], [1000], 250)
        self.assertEqual(result["true_positives"], 1)

    def test_negative_tolerance_rejected(self):
        with self.assertRaises(ValueError):
            match_events([], [], -1)


class RecordEvaluationTests(unittest.TestCase):
    def test_reads_only_completed_rep_events(self):
        records = [
            {"timestamp_ms": 100, "rep_tracking": {"valid": True, "event": "top_position_detected"}},
            {"timestamp_ms": 800, "rep_tracking": {"valid": True, "event": "rep_completed"}},
            {"timestamp_ms": 900, "rep_tracking": {"valid": False, "event": "invalid_landmarks"}},
        ]
        report = evaluate_records(records, [850], tolerance_ms=100)
        self.assertEqual(report["predicted_rep_count"], 1)
        self.assertEqual(report["true_positives"], 1)
        self.assertEqual(report["valid_tracking_frames"], 2)
        self.assertAlmostEqual(report["tracking_valid_frame_ratio"], 2/3)


if __name__ == "__main__":
    unittest.main()
