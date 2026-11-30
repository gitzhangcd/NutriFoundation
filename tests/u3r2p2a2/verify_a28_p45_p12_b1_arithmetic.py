#!/usr/bin/env python3
from pathlib import Path
import sys,unittest
sys.path.insert(0,str(Path.cwd()/"scripts"))
from a28_p45_p12_b1_verify_evaluation import paired,interaction,aggregate
class B1(unittest.TestCase):
 def test_pair(self):
  self.assertEqual(paired({"a","b"},{"b","c"},{"a","b","c","d"}),{"denominator":4,"gain":1,"loss":1,"both":1,"neither":1,"delta_cases":0,"delta_pp":0.0})
 def test_interaction(self):
  self.assertEqual(interaction([-2,1,1,0])["delta_cases"],0)
 def test_missing_reference(self):
  row={"has_reference":False,"reference_edges":0,"hit":False,"has_candidates":True,"candidate_edges":1,"reference_hits":0,"negative_overlap":0,"unreviewed_edges":1,"reviewed_neither":0}
  a=aggregate([row]);self.assertIsNone(a["reference_hit_fraction"]);self.assertEqual(a["cases"],1);self.assertEqual(a["cases_with_candidates"],1)
if __name__=="__main__":unittest.main()
