import unittest

from src.kinematics.biomechanical_features import (
    SquatRepFeatureAccumulator,
    extract_squat_biomechanical_features,
)


def kin(left_knee=100, right_knee=95, left_hip=110, right_hip=108):
    values = {
        "left_knee": left_knee, "right_knee": right_knee,
        "left_hip": left_hip, "right_hip": right_hip,
    }
    return {"angles": {
        key: {"valid": value is not None, "value_degrees": value}
        for key, value in values.items()
    }}


class FrameFeatureTests(unittest.TestCase):
    def test_angles_asymmetry_and_first_sample_velocity(self):
        result = extract_squat_biomechanical_features(kin(), 100)
        self.assertEqual(result["joint_angles_degrees"]["left_knee"], 100.0)
        self.assertEqual(result["bilateral_asymmetry"]["knee"]["absolute_difference_degrees"], 5.0)
        self.assertFalse(result["angular_velocity"]["left_knee"]["valid"])
        self.assertEqual(result["angular_velocity"]["left_knee"]["reason"], "no_previous_sample")

    def test_velocity_uses_seconds_and_timestamp(self):
        previous = extract_squat_biomechanical_features(kin(), 100)
        current = extract_squat_biomechanical_features(kin(left_knee=110), 200, previous=previous)
        self.assertAlmostEqual(current["angular_velocity"]["left_knee"]["value_degrees_per_second"], 100.0)

    def test_velocity_rejects_nonpositive_or_large_delta(self):
        previous = extract_squat_biomechanical_features(kin(), 100)
        same = extract_squat_biomechanical_features(kin(), 100, previous=previous)
        late = extract_squat_biomechanical_features(kin(), 701, previous=previous, max_gap_ms=500)
        self.assertFalse(same["angular_velocity"]["left_knee"]["valid"])
        self.assertFalse(late["angular_velocity"]["left_knee"]["valid"])

    def test_invalid_angle_and_asymmetry_abstain(self):
        result = extract_squat_biomechanical_features(kin(left_knee=None), 100)
        self.assertIsNone(result["joint_angles_degrees"]["left_knee"])
        self.assertFalse(result["bilateral_asymmetry"]["knee"]["valid"])
        self.assertFalse(result["angular_velocity"]["left_knee"]["valid"])

    def test_rejects_invalid_timestamp_and_gap_configuration(self):
        with self.assertRaises(ValueError):
            extract_squat_biomechanical_features(kin(), -1)
        with self.assertRaises(ValueError):
            extract_squat_biomechanical_features(kin(), 1, max_gap_ms=0)


class RepAggregationTests(unittest.TestCase):
    def features(self, lk, rk):
        return {
            "joint_angles_degrees": {
                "left_knee": lk, "right_knee": rk,
                "left_hip": 120.0, "right_hip": 118.0,
            },
            "bilateral_asymmetry": {
                "knee": {"valid": True, "absolute_difference_degrees": abs(lk-rk)},
                "hip": {"valid": True, "absolute_difference_degrees": 2.0},
            },
        }

    def test_rom_tempo_phase_duration_and_asymmetry(self):
        acc = SquatRepFeatureAccumulator()
        acc.start(0)
        acc.update(100, "descent", self.features(160, 158))
        acc.update(300, "bottom_transition", self.features(90, 95))
        acc.update(500, "ascent", self.features(140, 138))
        result = acc.finish(700)
        self.assertEqual(result["duration_ms"], 700)
        self.assertEqual(result["phase_durations_ms"]["descent"], 200)
        self.assertEqual(result["phase_durations_ms"]["bottom_transition"], 200)
        self.assertEqual(result["range_of_motion"]["left_knee"]["range_degrees"], 70)
        self.assertTrue(result["bilateral_asymmetry_summary"]["knee"]["valid"])

    def test_insufficient_samples_abstain_for_rom(self):
        acc = SquatRepFeatureAccumulator(minimum_valid_samples=3)
        acc.start(0)
        acc.update(100, "descent", self.features(150, 148))
        result = acc.finish(200)
        self.assertFalse(result["range_of_motion"]["left_knee"]["valid"])
        self.assertIsNone(result["range_of_motion"]["left_knee"]["range_degrees"])

    def test_same_frame_start_and_completion_boundaries_are_supported(self):
        acc = SquatRepFeatureAccumulator()
        acc.start(100)
        acc.update(100, "descent", self.features(150, 148))
        result = acc.finish(100)
        self.assertEqual(result["duration_ms"], 0)
        self.assertEqual(result["frame_count"], 1)

    def test_duplicate_sample_timestamp_is_rejected(self):
        acc = SquatRepFeatureAccumulator()
        acc.start(100)
        acc.update(100, "descent", self.features(150, 148))
        with self.assertRaises(ValueError):
            acc.update(100, "descent", self.features(149, 147))

    def test_abort_discards_partial_rep_and_deactivates_accumulator(self):
        acc = SquatRepFeatureAccumulator()
        acc.start(0)
        acc.update(100, "descent", self.features(150, 148))
        acc.abort()
        self.assertFalse(acc.is_active)
        self.assertEqual(acc.frame_count, 0)
        self.assertEqual(acc.samples["left_knee"], [])
        with self.assertRaises(RuntimeError):
            acc.update(200, "ascent", self.features(120, 118))
        with self.assertRaises(RuntimeError):
            acc.finish(300)

    def test_new_rep_after_abort_starts_with_clean_samples(self):
        acc = SquatRepFeatureAccumulator()
        acc.start(0)
        acc.update(100, "descent", self.features(150, 148))
        acc.abort()
        acc.start(1000)
        acc.update(1100, "descent", self.features(130, 128))
        result = acc.finish(1200)
        self.assertEqual(result["frame_count"], 1)
        self.assertEqual(result["range_of_motion"]["left_knee"]["valid_sample_count"], 1)

    def test_finish_deactivates_accumulator(self):
        acc = SquatRepFeatureAccumulator()
        acc.start(0)
        acc.update(100, "descent", self.features(150, 148))
        acc.finish(200)
        self.assertFalse(acc.is_active)
        with self.assertRaises(RuntimeError):
            acc.finish(300)


if __name__ == "__main__":
    unittest.main()
