#!/usr/bin/env python3
import unittest,sys,json
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/"scripts"));import a28_p45_p12_codex_audit as m
E={"source_role":"food ingredient","evidence":[{"id":"N","kind":"native_label","text":"合成燕麦"}]}
Q=["query: 合成燕麦","query: 合成燕麦"]
def rec(b,n):
 return {"execution_status":m.m.OK,"runtime_seconds":1,"baseline":{"structure_valid":b,"identity_nonempty":b},"new":{"structure_valid":n,"identity_nonempty":n,"identity_abstain":not n,"state_nonempty":False,"composition_nonempty":False,"region_nonempty":False,"validation_error":None if n else "TERM_TEXT","view_stats":{"monolithic_truncated_views":0,"omitted_segment_terms":0}}}
class T(unittest.TestCase):
 def test_pair(self):
  z=m.paired([rec(False,True),rec(True,False),rec(True,True),rec(False,False)],"structure_valid");self.assertEqual(z,{"matched":4,"baseline_positive":2,"new_positive":2,"gained":1,"lost":1,"both":1,"neither":1})
 def test_partial(self):
  z=m.summary([rec(False,True),rec(True,True)],51);self.assertEqual(z["not_attempted_or_not_returned"],49);self.assertEqual(z["paired_structure_valid"]["gained"],1)
 def test_validate_and_abstain(self):
  raw=json.dumps({"identity":[{"q":"oat","e":["N"]}],"state":[],"composition":[],"region":[]})
  h,err,v,st=m.classify({"status":m.m.OK,"raw_response":raw},E,Q,lambda s:len(s.split()))
  self.assertIsNone(err);self.assertEqual(v["O0"],Q[0]);self.assertFalse(st["identity_abstain"])
  h,err,v,st=m.classify({"status":"CLI_FAILED","raw_response":""},E,Q,len);self.assertTrue(st["identity_abstain"]);self.assertEqual(err,"EXECUTION_NOT_ADMITTED");self.assertIsNone(v["I"])
if __name__=="__main__":unittest.main()
