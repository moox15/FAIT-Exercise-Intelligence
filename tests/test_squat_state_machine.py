import unittest
from src.kinematics.squat_state_machine import SquatRepCounter

class SquatRepCounterTests(unittest.TestCase):
    def feed(self,c,angle,start,count=3,step=40):
        for i in range(count): result=c.update(angle,start+i*step)
        return result
    def test_complete_cycle_counts_once(self):
        c=SquatRepCounter(smoothing_window=1,min_rep_duration_ms=400)
        self.feed(c,175,0); self.feed(c,140,120); self.feed(c,100,240)
        self.feed(c,135,360); r=self.feed(c,175,520)
        self.assertEqual(r["rep_count"],1); self.assertEqual(r["event"],"rep_completed")
    def test_partial_cycle_not_counted(self):
        c=SquatRepCounter(smoothing_window=1)
        self.feed(c,175,0); self.feed(c,140,120); self.feed(c,100,240)
        r=self.feed(c,135,360)
        self.assertEqual(r["rep_count"],0); self.assertEqual(r["phase"],"ascending")
    def test_invalid_frame_resets_cycle(self):
        c=SquatRepCounter(smoothing_window=1)
        self.feed(c,175,0); self.feed(c,140,120)
        r=c.update(None,160,valid=False)
        self.assertEqual(r["phase"],"waiting_for_top"); self.assertEqual(r["rep_count"],0)
    def test_short_cycle_rejected(self):
        c=SquatRepCounter(smoothing_window=1,min_rep_duration_ms=800)
        self.feed(c,175,0); self.feed(c,140,100); self.feed(c,100,200)
        self.feed(c,135,300); r=self.feed(c,175,400)
        self.assertEqual(r["rep_count"],0); self.assertEqual(r["event"],"rep_rejected_too_short")
    def test_long_gap_resets_cycle(self):
        c=SquatRepCounter(smoothing_window=1,max_gap_ms=200)
        self.feed(c,175,0); r=c.update(140,500)
        self.assertEqual(r["phase"],"waiting_for_top"); self.assertEqual(r["rep_count"],0)
    def test_non_monotonic_timestamp_invalid(self):
        c=SquatRepCounter(smoothing_window=1); c.update(175,100)
        r=c.update(140,100)
        self.assertFalse(r["valid"]); self.assertEqual(r["event"],"invalid_timestamp")
if __name__=="__main__": unittest.main()
