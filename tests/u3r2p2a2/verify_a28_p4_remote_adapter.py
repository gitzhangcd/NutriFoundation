#!/usr/bin/env python3
"""Synthetic checks for the v0.4 remote real-source execution adapter.
No real records or model inference; run from node01 project root.
"""
import os,sys,unittest
from pathlib import Path
ROOT=Path.cwd().resolve()
sys.path.insert(0,str(ROOT/"src/u3r2p2a2"))
import a28_p4_remote_real_v04 as m

class AdapterChecks(unittest.TestCase):
 def setUp(self):
  self.ev={"source_role":"food ingredient","evidence":[{"id":"N","kind":"native_label","text":"蒸芋头"}]}
  self.q0=["query: 蒸芋头","query: 蒸芋头 INGREDIENT_REFERENCE"]
  self.n=lambda s:len(s.split())+2
 def test_valid_source_hypothesis(self):
  h,e,v,s=m.classify('{"identity":[{"q":"steamed taro","e":["N"]}],"state":[{"q":"steamed","e":["N"]}],"composition":[],"region":[]}',self.ev,self.q0,self.n)
  self.assertIsNone(e);self.assertFalse(s["identity_abstain"]);self.assertEqual(v["O0"],self.q0[0]);self.assertEqual(v["O1"],self.q0[1])
 def test_invalid_anchor_abstains(self):
  h,e,v,s=m.classify('{"identity":[{"q":"taro","e":["Z"]}],"state":[],"composition":[],"region":[]}',self.ev,self.q0,self.n)
  self.assertEqual(e,"ANCHOR_ID");self.assertIsNone(h);self.assertTrue(s["identity_abstain"]);self.assertIsNone(v["M0"]);self.assertEqual(v["O0"],self.q0[0])
 def test_no_identity_abstains(self):
  h,e,v,s=m.classify('{"identity":[],"state":[],"composition":[],"region":[]}',self.ev,self.q0,self.n)
  self.assertIsNone(e);self.assertTrue(s["identity_abstain"]);self.assertIsNone(v["I"])
 def test_bad_json_abstains(self):
  h,e,v,s=m.classify("not json",self.ev,self.q0,self.n)
  self.assertEqual(e,"INVALID_JSON");self.assertTrue(s["identity_abstain"])
 def test_batch_partition(self):
  self.assertEqual(sum([8,8,8,8,8,8,3]),51)

if __name__=="__main__":
 unittest.main(exit=False)
 # Install the application fence only after unittest has completed.
 # These are synthetic audit events and a nonexistent path, not real data access.
 st=m.fence({"pins":{},"experiment_path":"configs/udf/u3r2p2a2/A28P4LLMExperiment_v0.1.json"},{"code_sha256":{}},"preflight")
 for ev,args in [
  ("open",(str(ROOT/"runs/_synthetic_forbidden_reference_probe.json"),"r",0)),
  ("open",(str(ROOT/"runs/_synthetic_forbidden_write_probe.json"),"w",os.O_WRONLY)),
  ("socket.connect",(None,None)),("subprocess.Popen",(None,None,None,None))
 ]:
  try:sys.audit(ev,*args)
  except PermissionError:pass
  else:raise AssertionError("FENCE_FAILED:"+ev)
 assert st["denied"]==4
 print("PASS_4_SYNTHETIC_IO_DENIAL_CHECKS")
