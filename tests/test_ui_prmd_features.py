from src.ingestion.ui_prmd_vicon import decode_angles, decode_positions
from src.ingestion.ui_prmd_features import extract_frame_features


def _position_row(offset=0.0):
    return [float(i) + offset for i in range(117)]


def _angle_row(offset=0.0):
    return [float(i) + offset for i in range(117)]


def test_feature_extraction_preserves_raw_and_derives_geometric_features():
    positions = decode_positions([_position_row(), _position_row(1.0)])
    angles = decode_angles([_angle_row(), _angle_row(2.0)])
    rows = extract_frame_features(positions, angles)

    assert len(rows) == 2
    assert rows[0]["marker_LKNE_x_mm"] == 81.0
    assert rows[0]["euler_LeftKnee_y_deg"] == 51.0
    assert rows[1]["marker_LKNE_x_velocity_mm_s"] == 100.0
    assert rows[0]["L_knee_to_ankle_marker_distance_mm"] >= 0
    assert "assessment_label" not in rows[0]


def test_feature_extraction_rejects_unpaired_frames():
    positions = decode_positions([_position_row()])
    angles = decode_angles([_angle_row(), _angle_row()])
    try:
        extract_frame_features(positions, angles)
    except ValueError as exc:
        assert "frame counts" in str(exc)
    else:
        raise AssertionError("expected mismatched frame count to fail")
