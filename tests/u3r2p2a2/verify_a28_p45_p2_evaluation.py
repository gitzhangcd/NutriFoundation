#!/usr/bin/env python3
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/"src/u3r2p2a2"))
from a28_p45_p2_evaluate_v01 import negative_pair,verdict
class Tests(unittest.TestCase):
 def test_negative_edge_pairs(self):
  v=negative_pair({"x":{1,2},"y":{3}},{"x":{1,4},"y":{3,5}})
  self.assertEqual(v,{"negative_added_edges":1,"negative_removed_edges":2,"net_negative_delta":-1,"negative_count_increase_cases":0,"negative_count_decrease_cases":1})
 def test_pseudo_optimization(self):
  x=[{"k":1,"delta_cases":0,"net_negative_delta":0},{"k":3,"delta_cases":0,"net_negative_delta":0},{"k":12,"delta_cases":1,"net_negative_delta":20}]
  self.assertEqual(verdict(x),"TRADEOFF")
 def test_dominance(self):
  x=[{"k":k,"delta_cases":1,"net_negative_delta":-1} for k in (1,3,12)];self.assertEqual(verdict(x),"STRICT_DOMINANCE")
 def test_early_loss(self):
  x=[{"k":1,"delta_cases":-1,"net_negative_delta":0},{"k":3,"delta_cases":1,"net_negative_delta":-1},{"k":12,"delta_cases":2,"net_negative_delta":-1}];self.assertEqual(verdict(x),"TRADEOFF")
if __name__=="__main__":unittest.main()
