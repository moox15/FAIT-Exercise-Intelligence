import pytest

from src.live_camera import live_frame_quality, select_visible_squat_side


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
    del points["right_ankle"]
    ok, _ = live_frame_quality(
        points, width=640, height=480, declared_view="side"
    )
    assert ok is False


def test_live_frame_quality_rejects_low_visibility():
    points = _points()
    points["right_knee"]["visibility"] = 0.2
    points["left_knee"]["visibility"] = 0.2
    ok, _ = live_frame_quality(
        points, width=640, height=480, declared_view="side"
    )
    assert ok is False


def test_live_frame_quality_rejects_landmark_outside_frame_margin():
    points = _points()
    points["left_ankle"]["x"] = 0.005
    points["right_ankle"]["x"] = 0.005
    ok, _ = live_frame_quality(
        points, width=640, height=480, declared_view="side"
    )
    assert ok is False



def test_side_view_can_use_one_visible_chain_when_far_side_is_occluded():
    points = _points()
    for name in ("left_shoulder", "left_hip", "left_knee", "left_ankle"):
        points[name]["visibility"] = 0.1
    assert select_visible_squat_side(points) == "right"
    ok, _ = live_frame_quality(points, width=640, height=480, declared_view="side")
    assert ok is True


def test_side_view_rejects_when_neither_complete_chain_is_visible():
    points = _points()
    for side in ("left", "right"):
        points[f"{side}_knee"]["visibility"] = 0.1
    assert select_visible_squat_side(points) is None
    ok, _ = live_frame_quality(points, width=640, height=480, declared_view="side")
    assert ok is False
