"""Experimental squat phase and repetition state machine, version 0.4."""
from __future__ import annotations

from collections import deque
from statistics import median


class SquatRepCounter:
    """Track setup -> descent -> bottom -> ascent -> return-to-top cycles.

    Phase labels intentionally match the manual annotation vocabulary.
    Thresholds remain experimental engineering defaults, not form standards.
    """

    def __init__(
        self, *, top_angle_degrees=160.0, setup_entry_degrees=150.0, descent_start_degrees=145.0,
        bottom_angle_degrees=110.0, ascent_start_degrees=125.0,
        smoothing_window=3, min_rep_duration_ms=500, max_gap_ms=500,
    ):
        if not (
            180 >= top_angle_degrees >= setup_entry_degrees > descent_start_degrees
            > bottom_angle_degrees >= 0
        ):
            raise ValueError("Expected 180 >= top >= setup_entry > descent_start > bottom >= 0")
        if not bottom_angle_degrees < ascent_start_degrees < top_angle_degrees:
            raise ValueError("ascent_start must be between bottom and top")
        if smoothing_window < 1 or min_rep_duration_ms < 0 or max_gap_ms < 1:
            raise ValueError("Invalid temporal configuration")

        self.top_angle = float(top_angle_degrees)
        self.setup_entry = float(setup_entry_degrees)
        self.descent_start = float(descent_start_degrees)
        self.bottom_angle = float(bottom_angle_degrees)
        self.ascent_start = float(ascent_start_degrees)
        self.window = deque(maxlen=smoothing_window)
        self.min_rep_duration_ms = int(min_rep_duration_ms)
        self.max_gap_ms = int(max_gap_ms)
        self.rep_count = 0
        self.phase = "waiting_for_top"
        self.rep_started_at_ms = None
        self.last_timestamp_ms = None
        self.attempts = []
        self.active_attempt = None
        self.ascent_counted = False

    def _close_attempt(self, timestamp_ms, status, reason):
        if self.active_attempt is None:
            return
        attempt = dict(self.active_attempt)
        attempt.update({
            "end_timestamp_ms": timestamp_ms,
            "duration_ms": (
                timestamp_ms - attempt["start_timestamp_ms"]
                if timestamp_ms is not None else None
            ),
            "status": status,
            "reason": reason,
        })
        self.attempts.append(attempt)
        self.active_attempt = None

    def finalize(self, timestamp_ms=None):
        """Close an unfinished movement at end of video without counting it."""
        if self.active_attempt is not None:
            self._close_attempt(timestamp_ms, "incomplete", "انتهى الفيديو قبل اكتمال العودة لوضع البداية")
        return [dict(item) for item in self.attempts]

    def _reset_motion(self):
        self.phase = "waiting_for_top"
        self.rep_started_at_ms = None
        self.ascent_counted = False
        self.window.clear()

    def _result(self, angle, event, valid):
        return {
            "valid": valid,
            "phase": self.phase,
            "rep_count": self.rep_count,
            "smoothed_knee_angle_degrees": angle,
            "event": event,
            "method": "bilateral_knee_angle_temporal_state_machine",
            "state_machine_version": "0.4",
            "assessment_status": "experimental_rep_tracking_not_form_assessment",
            "attempts": [dict(item) for item in self.attempts],
            "active_attempt": dict(self.active_attempt) if self.active_attempt else None,
        }

    def update(self, knee_angle_degrees, timestamp_ms, *, valid=True):
        try:
            timestamp = int(timestamp_ms)
        except (TypeError, ValueError):
            self._reset_motion()
            return self._result(None, "invalid_timestamp", False)

        if timestamp < 0 or (
            self.last_timestamp_ms is not None
            and timestamp <= self.last_timestamp_ms
        ):
            self._reset_motion()
            return self._result(None, "invalid_timestamp", False)

        gap_reset = (
            self.last_timestamp_ms is not None
            and timestamp - self.last_timestamp_ms > self.max_gap_ms
        )
        self.last_timestamp_ms = timestamp
        if gap_reset:
            self._close_attempt(timestamp, "interrupted", "فجوة زمنية في التتبع")
            self._reset_motion()

        if not valid or knee_angle_degrees is None:
            self._close_attempt(timestamp, "interrupted", "نقاط الجسم أو زاوية الركبة غير صالحة")
            self._reset_motion()
            return self._result(None, "invalid_landmarks", False)

        try:
            angle = float(knee_angle_degrees)
        except (TypeError, ValueError):
            self._reset_motion()
            return self._result(None, "invalid_angle", False)

        if not 0 <= angle <= 180:
            self._close_attempt(timestamp, "interrupted", "زاوية الركبة خارج النطاق")
            self._reset_motion()
            return self._result(None, "angle_out_of_range", False)

        self.window.append(angle)
        smoothed = float(median(self.window))
        event = "none"
        if self.active_attempt is not None:
            self.active_attempt["minimum_knee_angle_degrees"] = min(
                self.active_attempt["minimum_knee_angle_degrees"], smoothed
            )
            if self.phase in {"bottom_transition", "ascent"}:
                self.active_attempt["maximum_ascent_angle_degrees"] = max(
                    self.active_attempt["maximum_ascent_angle_degrees"], smoothed
                )

        if self.phase == "waiting_for_top":
            if smoothed >= self.setup_entry:
                self.phase = "setup"
                event = "setup_position_detected"

        elif self.phase in {"setup", "return_to_top"}:
            if smoothed <= self.descent_start:
                self.phase = "descent"
                self.rep_started_at_ms = timestamp
                self.active_attempt = {
                    "attempt_number": len(self.attempts) + 1,
                    "start_timestamp_ms": timestamp,
                    "minimum_knee_angle_degrees": smoothed,
                    "maximum_ascent_angle_degrees": smoothed,
                    "bottom_return_count": 0,
                    "status": "in_progress",
                }
                self.rep_started_at_ms = timestamp
                self.ascent_counted = False
                event = "descent_started"

        elif self.phase == "descent":
            if smoothed <= self.bottom_angle:
                self.phase = "bottom_transition"
                event = "bottom_position_reached"
            elif smoothed >= self.top_angle:
                self.phase = "setup" if self.rep_count == 0 else "return_to_top"
                self._close_attempt(timestamp, "incomplete", "لم تصل الحركة إلى أدنى نقطة المحددة")
                self.rep_started_at_ms = None
                event = "descent_aborted"

        elif self.phase == "bottom_transition":
            if smoothed >= self.ascent_start:
                self.phase = "ascent"
                duration = (
                    timestamp - self.rep_started_at_ms
                    if self.rep_started_at_ms is not None else 0
                )
                if duration >= self.min_rep_duration_ms:
                    self.rep_count += 1
                    self.ascent_counted = True
                    event = "rep_completed"
                else:
                    event = "rep_rejected_too_short"
                # Count when upward movement begins, not only at the top angle.

        elif self.phase == "ascent":
            if smoothed <= self.bottom_angle:
                self.phase = "bottom_transition"
                if self.active_attempt is not None:
                    self.active_attempt["bottom_return_count"] += 1
                self.rep_started_at_ms = timestamp
                self.ascent_counted = False
                event = "returned_to_bottom"
            elif smoothed >= self.top_angle:
                self.phase = "return_to_top"
                self._close_attempt(
                    timestamp, "completed",
                    "وصلت الحركة إلى حد العودة لوضع البداية بعد تسجيل الصعود",
                )
                self.rep_started_at_ms = None

        return self._result(smoothed, event, True)
