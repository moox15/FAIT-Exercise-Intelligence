import unittest

from src.kinematics.squat_state_machine import SquatRepCounter


class SquatRepCounterTests(unittest.TestCase):
    def feed(self, counter, angle, start, count=3, step=40):
        event = "none"
        for index in range(count):
            result = counter.update(angle, start + index * step)
            if result["event"] != "none":
                event = result["event"]
        result["event"] = event
        return result

    def test_near_top_initial_position_enters_setup_without_requiring_completion_angle(self):
        counter = SquatRepCounter(smoothing_window=1)
        result = self.feed(counter, 156.9, 0)
        self.assertEqual(result["phase"], "setup")
        self.assertEqual(result["event"], "setup_position_detected")
        self.assertEqual(result["rep_count"], 0)

    def test_setup_entry_threshold_must_remain_above_descent_threshold(self):
        with self.assertRaises(ValueError):
            SquatRepCounter(setup_entry_degrees=140.0, descent_start_degrees=145.0)

    def test_initial_top_position_enters_setup(self):
        counter = SquatRepCounter(smoothing_window=1)
        result = self.feed(counter, 175, 0)
        self.assertEqual(result["phase"], "setup")
        self.assertEqual(result["event"], "setup_position_detected")

    def test_complete_cycle_counts_once_and_returns_to_top(self):
        counter = SquatRepCounter(smoothing_window=1, min_rep_duration_ms=400)
        self.feed(counter, 175, 0)
        self.feed(counter, 140, 120)
        self.feed(counter, 100, 240)
        self.feed(counter, 135, 360)
        result = self.feed(counter, 175, 520)
        self.assertEqual(result["rep_count"], 1)
        self.assertEqual(result["event"], "rep_completed")
        self.assertEqual(result["phase"], "return_to_top")

    def test_waiting_at_top_does_not_increment_again(self):
        counter = SquatRepCounter(smoothing_window=1, min_rep_duration_ms=400)
        self.feed(counter, 175, 0)
        self.feed(counter, 140, 120)
        self.feed(counter, 100, 240)
        self.feed(counter, 135, 360)
        self.feed(counter, 175, 520)
        result = self.feed(counter, 175, 640)
        self.assertEqual(result["rep_count"], 1)
        self.assertEqual(result["phase"], "return_to_top")
        self.assertEqual(result["event"], "none")

    def test_second_rep_starts_from_return_to_top(self):
        counter = SquatRepCounter(smoothing_window=1, min_rep_duration_ms=400)
        self.feed(counter, 175, 0)
        self.feed(counter, 140, 120)
        self.feed(counter, 100, 240)
        self.feed(counter, 135, 360)
        self.feed(counter, 175, 520)
        result = self.feed(counter, 140, 640)
        self.assertEqual(result["phase"], "descent")
        self.assertEqual(result["event"], "descent_started")

    def test_partial_cycle_is_not_counted(self):
        counter = SquatRepCounter(smoothing_window=1)
        self.feed(counter, 175, 0)
        self.feed(counter, 140, 120)
        self.feed(counter, 100, 240)
        result = self.feed(counter, 135, 360)
        self.assertEqual(result["rep_count"], 0)
        self.assertEqual(result["phase"], "ascent")

    def test_invalid_frame_resets_to_waiting_for_top(self):
        counter = SquatRepCounter(smoothing_window=1)
        self.feed(counter, 175, 0)
        self.feed(counter, 140, 120)
        result = counter.update(None, 160, valid=False)
        self.assertEqual(result["phase"], "waiting_for_top")
        self.assertEqual(result["rep_count"], 0)

    def test_short_cycle_rejected_but_returns_to_top(self):
        counter = SquatRepCounter(smoothing_window=1, min_rep_duration_ms=800)
        self.feed(counter, 175, 0)
        self.feed(counter, 140, 100)
        self.feed(counter, 100, 200)
        self.feed(counter, 135, 300)
        result = self.feed(counter, 175, 400)
        self.assertEqual(result["rep_count"], 0)
        self.assertEqual(result["event"], "rep_rejected_too_short")
        self.assertEqual(result["phase"], "return_to_top")

    def test_aborted_descent_does_not_count(self):
        counter = SquatRepCounter(smoothing_window=1)
        self.feed(counter, 175, 0)
        self.feed(counter, 140, 120)
        result = self.feed(counter, 175, 240)
        self.assertEqual(result["rep_count"], 0)
        self.assertEqual(result["event"], "descent_aborted")
        self.assertEqual(result["phase"], "setup")

    def test_long_gap_resets_in_progress_cycle(self):
        counter = SquatRepCounter(smoothing_window=1, max_gap_ms=200)
        self.feed(counter, 175, 0)
        result = counter.update(140, 500)
        self.assertEqual(result["phase"], "waiting_for_top")
        self.assertEqual(result["rep_count"], 0)

    def test_non_monotonic_timestamp_is_invalid(self):
        counter = SquatRepCounter(smoothing_window=1)
        counter.update(175, 100)
        result = counter.update(140, 100)
        self.assertFalse(result["valid"])
        self.assertEqual(result["event"], "invalid_timestamp")


    def test_attempt_report_keeps_bottom_oscillations_until_full_return_to_top(self):
        counter = SquatRepCounter(smoothing_window=1, min_rep_duration_ms=400)
        self.feed(counter, 175, 0)
        self.feed(counter, 140, 120)
        self.feed(counter, 100, 240)
        self.feed(counter, 135, 360)
        self.feed(counter, 100, 480)
        self.feed(counter, 135, 600)
        self.feed(counter, 175, 760)
        self.feed(counter, 175, 800)
        attempts = counter.finalize(840)
        self.assertEqual(counter.rep_count, 1)
        self.assertEqual(len(attempts), 1)
        self.assertEqual(attempts[0]["status"], "completed")
        self.assertEqual(attempts[0]["bottom_return_count"], 1)
        self.assertGreaterEqual(attempts[0]["maximum_ascent_angle_degrees"], 175)

    def test_video_end_marks_unfinished_attempt_incomplete_without_counting(self):
        counter = SquatRepCounter(smoothing_window=1)
        self.feed(counter, 175, 0)
        self.feed(counter, 140, 120)
        self.feed(counter, 100, 240)
        self.feed(counter, 135, 360)
        attempts = counter.finalize(400)
        self.assertEqual(counter.rep_count, 0)
        self.assertEqual(attempts[0]["status"], "incomplete")
        self.assertIsNotNone(attempts[0]["reason"])

if __name__ == "__main__":
    unittest.main()
