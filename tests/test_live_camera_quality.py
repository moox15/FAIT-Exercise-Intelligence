import pytest

from src.live_camera import live_frame_quality


def _points():
    names = (
        "left_shoulder", "right_shoulder",
        "left_hip", "right_hip",
        "left_knee", "right_knee",
        "left_ankle", "right_ankle",
    )
    return {
        name: {"x": 0.5, "y": 0.5, "visibility": 0.9}
        for name in names
    }


def test_live_frame_quality_accepts_complete_confident_side_frame():
    ok, message = live_frame_quality(
        _points(), width=640, height=480, declared_view="side"
    )
    assert ok is True
    assert message


@pytest.mark.parametrize("view", ["front", "oblique", "unknown"])
def test_live_frame_quality_rejects_unsupported_view(view):
    ok, _ = live_frame_quality(
        _points(), width=640, height=480, declared_view=view
    )
    assert ok is False


def test_live_frame_quality_rejects_missing_landmark():
    points = _points()
    del points["left_ankle"]
    ok, _ = live_frame_quality(
        points, width=640, height=480, declared_view="side"
    )
    assert ok is False


def test_live_frame_quality_rejects_low_visibility():
    points = _points()
    points["right_knee"]["visibility"] = 0.2
    ok, _ = live_frame_quality(
        points, width=640, height=480, declared_view="side"
    )
    assert ok is False


def test_live_frame_quality_rejects_landmark_outside_frame_margin():
    points = _points()
    points["left_ankle"]["x"] = 0.005
    ok, _ = live_frame_quality(
        points, width=640, height=480, declared_view="side"
    )
    assert ok is False
