import unittest
from src.pose.landmark_adapter import mediapipe_landmarks_to_named
from src.kinematics.exercise_features import extract_squat_kinematics

class AdapterTests(unittest.TestCase):
    def test_index_mapping(self):
        pts=[{"x":float(i),"y":0.,"z":0.,"visibility":.9} for i in range(33)]
        named=mediapipe_landmarks_to_named(pts)
        self.assertEqual(named["left_hip"]["x"],23.)
        self.assertEqual(named["right_knee"]["x"],26.)
        self.assertEqual(named["left_ankle"]["visibility"],.9)
    def test_missing_indices(self):
        self.assertNotIn("left_hip",mediapipe_landmarks_to_named([]))

class SquatFeatureTests(unittest.TestCase):
    def points(self, confidence=.9):
        coords={"left_shoulder":(0,2,0),"left_hip":(0,1,0),"left_knee":(1,1,0),"left_ankle":(1,0,0),"right_shoulder":(0,2,1),"right_hip":(0,1,1),"right_knee":(1,1,1),"right_ankle":(1,0,1)}
        return {n:{"x":p[0],"y":p[1],"z":p[2],"visibility":confidence,"presence":confidence} for n,p in coords.items()}
    def test_four_angles(self):
        r=extract_squat_kinematics(self.points())
        self.assertEqual(r["valid_angle_count"],4)
        self.assertTrue(r["valid"])
    def test_low_confidence_abstains(self):
        r=extract_squat_kinematics(self.points(.2))
        self.assertFalse(r["valid"])
        self.assertEqual(r["valid_angle_count"],0)
    def test_missing_landmark(self):
        p=self.points(); del p["left_ankle"]
        r=extract_squat_kinematics(p)
        self.assertFalse(r["angles"]["left_knee"]["valid"])
        self.assertTrue(r["angles"]["right_knee"]["valid"])

if __name__=="__main__": unittest.main()
