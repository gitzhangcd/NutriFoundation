#!/usr/bin/env python3
import unittest,sys,json
from pathlib import Path
ROOT=Path.cwd()
sys.path.insert(0,str(ROOT/"scripts"));import a28_p45_p12_prepare_local as m
sys.path.insert(0,str(ROOT/"src/model_gateway"));import gateway_v02 as g
ID="rc_"+"a"*32
def ev():
 return {"source_role":"reference recipe dish","evidence":[{"id":"N","kind":"native_label","text":"合成菜肴"},{"id":"I1","kind":"reference_recipe_ingredient","text":"合成食材"}]}
class Checks(unittest.TestCase):
 def test_exact_minimized_messages(self):
  e=ev();x=m.project(e,ID);self.assertEqual(set(x),{"case_id","classification","task_type","messages"});self.assertEqual(json.loads(x["messages"][1]["content"]),e);self.assertEqual(x["messages"][0]["content"],m.SYSTEM);self.assertEqual(m.check_pack_projection(x),x);self.assertNotIn(ID,x["messages"][1]["content"])
 def test_extra_source_metadata_rejected(self):
  e=ev();e["cohort"]="EXPOSED19"
  with self.assertRaises(ValueError):m.project(e,ID)
 def test_extra_anchor_fields_rejected(self):
  e=ev();e["evidence"][0]["source_ref"]="synthetic"
  with self.assertRaises(ValueError):m.project(e,ID)
 def test_ingredient_cap(self):
  e=ev();e["evidence"]=[e["evidence"][0]]+[{"id":f"I{i}","kind":"reference_recipe_ingredient","text":"synthetic"} for i in range(1,7)]
  with self.assertRaises(ValueError):m.project(e,ID)
 def test_invalid_anchor_order(self):
  e=ev();e["evidence"][1]["id"]="I2"
  with self.assertRaises(ValueError):m.project(e,ID)
 def test_no_legacy_gateway_admission(self):
  with self.assertRaises(ValueError):g.case(m.project(ev(),ID))
 def test_no_external_gate(self):
  with self.assertRaises(PermissionError):m.release_gate({"claimed_approval":True})
 def test_chunk_coverage(self):
  ids=[f"rc_{i:032x}" for i in range(51)];z=m.chunks(ids)
  self.assertEqual([len(a) for a in z],[8,8,8,8,8,8,3]);self.assertEqual(sum(z,[]),ids)
 def test_duplicate_cases_rejected(self):
  with self.assertRaises(ValueError):m.chunks([ID]*51)
if __name__=="__main__":
 suite=unittest.defaultTestLoader.loadTestsFromTestCase(Checks)
 result=unittest.TextTestRunner().run(suite)
 if not result.wasSuccessful():raise SystemExit(1)
 # No actual file read or socket connection: test audit events on known forbidden paths.
 c={"pins":{}};st=m.fence(c)
 for event,args in (("open",(str(ROOT/"runs/B2/U3-B/C2/R2/real_001/controller_private/FrozenTargetUniverse.json"),"r",0)),("open",(str(ROOT/"runs/model_gateway/_forbidden"),"w",1)),("socket.connect",(None,None)),("subprocess.Popen",(None,None,None,None))):
  try:sys.audit(event,*args)
  except PermissionError:pass
  else:raise AssertionError("FENCE_DENIAL_REQUIRED")
 assert st["denied"]==4
 print("PASS_FOUR_SYNTHETIC_IO_DENIALS")
