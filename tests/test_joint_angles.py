import pytest
from src.kinematics.angles import calculate_joint_angle, calculate_angle_from_landmarks

def test_right_angle_2d():
    r = calculate_joint_angle((1,0),(0,0),(0,1),dimensions=2,coordinate_space="image_normalized")
    assert r.valid and r.value_degrees == pytest.approx(90)

def test_straight_angle_3d():
    r = calculate_joint_angle((-1,0,0),(0,0,0),(1,0,0),dimensions=3)
    assert r.valid and r.value_degrees == pytest.approx(180)

def test_acute_angle():
    r = calculate_joint_angle((1,0),(0,0),(1,1),dimensions=2)
    assert r.valid and r.value_degrees == pytest.approx(45)

def test_zero_length_segment_abstains():
    r = calculate_joint_angle((0,0),(0,0),(1,0),dimensions=2)
    assert not r.valid and r.reason == "zero_length_segment" and r.value_degrees is None

def test_nan_coordinate_abstains():
    r = calculate_joint_angle((float("nan"),0),(0,0),(1,0),dimensions=2)
    assert not r.valid and r.reason == "missing_or_non_finite_coordinates"

def test_low_visibility_abstains():
    r = calculate_joint_angle(
        {"x":1,"y":0,"visibility":0.2},{"x":0,"y":0,"visibility":0.99},
        {"x":0,"y":1,"visibility":0.99},dimensions=2,min_visibility=0.5)
    assert not r.valid and r.reason == "low_landmark_confidence"

def test_missing_named_landmark_abstains():
    r = calculate_angle_from_landmarks(
        {"hip":{"x":0,"y":0},"ankle":{"x":1,"y":0}},
        "hip","knee","ankle",dimensions=2)
    assert not r.valid and r.reason == "required_landmark_missing"

def test_invalid_dimensions_raise():
    with pytest.raises(ValueError):
        calculate_joint_angle((0,0),(1,1),(2,2),dimensions=4)

def test_metadata_is_preserved():
    r = calculate_joint_angle((1,0),(0,0),(0,1),dimensions=2,coordinate_space="image_normalized")
    assert r.to_dict()["unit"] == "degree"
    assert r.to_dict()["coordinate_space"] == "image_normalized"
