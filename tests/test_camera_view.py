import pytest

from src.validation.camera_view import audit_camera_view

REQUIRED = ("left_shoulder", "right_shoulder", "left_hip", "right_hip",
            "left_knee", "right_knee", "left_ankle", "right_ankle")


def make_frame(*, edge_name=None, low_name=None, missing_name=None):
    frame = {
        name: {"x": 0.5, "y": 0.5, "visibility": 0.9}
        for name in REQUIRED
    }
    if edge_name:
        frame[edge_name]["x"] = 0.005
    if low_name:
        frame[low_name]["visibility"] = 0.2
    if missing_name:
        del frame[missing_name]
    return frame


def test_declared_allowed_side_view_and_full_frame_pass():
    report = audit_camera_view(
        [make_frame(), make_frame()],
        declared_view="side", allowed_views=("side",),
        required_landmarks=REQUIRED,
    )
    assert report["status"] == "camera_view_usable_for_review"
    assert report["in_frame_landmark_coverage"] == 1.0
    assert report["view_orientation_automatically_verified"] is False


def test_front_view_passes_when_explicitly_allowed_for_measurement_review():
    report = audit_camera_view(
        [make_frame()], declared_view="front", allowed_views=("side", "front"),
        required_landmarks=REQUIRED,
    )
    assert report["status"] == "camera_view_usable_for_review"
    assert report["view_orientation_automatically_verified"] is False


@pytest.mark.parametrize("view", ["front", "oblique", "unknown"])
def test_unsupported_or_unknown_view_requires_review(view):
    report = audit_camera_view(
        [make_frame()], declared_view=view, allowed_views=("side",),
        required_landmarks=REQUIRED,
    )
    assert report["status"] == "review_required"
    assert "declared_camera_view_not_supported" in report["issues"]


def test_missing_landmark_requires_review():
    report = audit_camera_view(
        [make_frame(missing_name="left_ankle")], declared_view="side",
        allowed_views=("side",), required_landmarks=REQUIRED,
    )
    assert report["missing_landmarks"]
    assert report["status"] == "review_required"


def test_landmark_near_frame_edge_requires_review():
    report = audit_camera_view(
        [make_frame(edge_name="right_ankle")], declared_view="side",
        allowed_views=("side",), required_landmarks=REQUIRED,
    )
    assert report["out_of_frame_landmarks"]
    assert "required_landmarks_near_or_outside_frame_boundary" in report["issues"]


def test_low_visibility_requires_review():
    report = audit_camera_view(
        [make_frame(low_name="left_knee")], declared_view="side",
        allowed_views=("side",), required_landmarks=REQUIRED,
    )
    assert report["low_visibility_landmarks"]
    assert report["status"] == "review_required"


def test_empty_frames_and_invalid_configuration_are_rejected_or_reviewed():
    report = audit_camera_view(
        [], declared_view="side", allowed_views=("side",),
        required_landmarks=REQUIRED,
    )
    assert report["status"] == "review_required"
    with pytest.raises(ValueError):
        audit_camera_view(
            [make_frame()], declared_view="side", allowed_views=("unknown",),
            required_landmarks=REQUIRED,
        )
