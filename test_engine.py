import unittest
import pandas as pd
from engine import calculate, validate_movements

class SignalEngineTests(unittest.TestCase):
    def setUp(self):
        self.movements=pd.DataFrame([
            ["N-T","North","Through",500,1.0,2000,1,0],
            ["S-T","South","Through",400,1.0,2000,1,0],
            ["E-T","East","Through",300,1.0,1800,2,0],
            ["W-T","West","Through",250,1.0,1800,2,0],
        ],columns=["Movement ID","Approach","Movement","Volume (veh/h)","PCU factor","Saturation flow (PCU/h)","Phase","Pedestrian minimum green (s)"])
        self.phases=pd.DataFrame([[1,8,16,3,0],[2,8,16,3,0]],columns=["Phase","Total lost time per phase (s)","Minimum green (s)","Amber (s)","All-red (s)"])
    def test_critical_group_selected_per_phase(self):
        r=calculate(self.movements,self.phases,5,60,120)
        self.assertEqual(r["phase"]["Critical movement"].tolist(),["N-T","E-T"])
        self.assertAlmostEqual(r["Y"],500/2000+300/1800)
    def test_cycle_reconciles(self):
        r=calculate(self.movements,self.phases,5,60,120)
        self.assertIsNotNone(r["cycle"])
        self.assertAlmostEqual(r["phase"]["Allocated effective green (s)"].sum()+r["L"],r["cycle"])
    def test_minimum_pedestrian_green_is_enforced(self):
        m=self.movements.copy()
        m.loc[m["Phase"]==1,"Pedestrian minimum green (s)"]=40
        r=calculate(m,self.phases,5,60,120)
        self.assertGreaterEqual(r["phase"].loc[r["phase"]["Phase"]==1,"Allocated effective green (s)"].iloc[0],40)
    def test_oversaturated_critical_ratios_has_no_finite_cycle(self):
        m=self.movements.copy()
        m["Volume (veh/h)"]=3000
        r=calculate(m,self.phases,5,60,120)
        self.assertIsNone(r["cycle"])
    def test_bad_inputs_flagged(self):
        m=self.movements.copy()
        m.loc[0,"PCU factor"]=0
        self.assertTrue(validate_movements(m))

if __name__=="__main__":
    unittest.main()
