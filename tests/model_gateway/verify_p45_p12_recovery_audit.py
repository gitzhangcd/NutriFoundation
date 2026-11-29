#!/usr/bin/env python3
import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/"scripts"));import a28_p45_p12_recovery_audit as m
class Tests(unittest.TestCase):
 def test_pair(self):
  self.assertEqual(m.pair([0,1,1,0],[1,0,1,0]),{"matched":4,"baseline_positive":2,"new_positive":2,"gained":1,"lost":1,"both":1,"neither":1})
 def test_prefix(self):
  rows=[{"case_id":"a","review_id":"r"}];m.check_rows(rows,["a","b"],False)
  with self.assertRaises(ValueError):m.check_rows(rows,["b","a"],False)
 def test_duplicate(self):
  with self.assertRaises(ValueError):m.check_rows([{"case_id":"a","review_id":"r"}]*2,["a","a"],False)
 def test_full(self):
  rows=[{"case_id":str(i),"review_id":str(i),"cohort":"EXPOSED19" if i<19 else "EXPOSED32"} for i in range(51)]
  m.check_rows(rows,[x["case_id"] for x in rows],True)
  with self.assertRaises(ValueError):m.check_rows(rows[:-1],[x["case_id"] for x in rows],True)
 def test_recount_timeout(self):
  def row(ok):
   return {"execution_status":m.m.OK if ok else "CLI_TIMEOUT","runtime_seconds":1,"baseline":{"structure_valid":True,"identity_nonempty":True},"new":{"structure_valid":ok,"identity_nonempty":ok,"identity_abstain":not ok,"state_nonempty":False,"composition_nonempty":False,"region_nonempty":False,"validation_error":None if ok else "EXECUTION_NOT_ADMITTED","view_stats":{"monolithic_truncated_views":0,"omitted_segment_terms":0}}}
  z=m.recount([row(True),row(False)],51);self.assertEqual(z["not_attempted_or_not_returned"],49);self.assertEqual(z["execution_status_counts"]["CLI_TIMEOUT"],1);self.assertEqual(z["paired_structure_valid"]["lost"],1)
if __name__=="__main__":unittest.main()
