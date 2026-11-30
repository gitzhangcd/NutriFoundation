#!/usr/bin/env python3
import unittest,sys,copy,json
from pathlib import Path
ROOT=Path.cwd();sys.path.insert(0,str(ROOT/"src/model_gateway"));import restricted_codex_recovery_v01 as r
m=r.m;g=r.g
S=next(x for x in json.loads((ROOT/"configs/model_gateway/P4SyntheticCases_v0.1.json").read_bytes()) if x["case_id"]=="oat_drink")
H="a"*64
class Tests(unittest.TestCase):
 def setUp(self):
  ids=[f"rc_{i:032x}" for i in range(51)];self.groups=[ids[i:i+8] for i in range(0,48,8)]+[ids[48:]];self.ids=ids
 def test_disjoint(self):
  g=r.complement(self.groups,self.ids[:18]);self.assertEqual([len(x) for x in g],[6,8,8,8,3]);self.assertEqual(sum(g,[]),self.ids[18:]);self.assertNotIn(self.ids[17],sum(g,[]))
 def test_wrong_prefix(self):
  with self.assertRaises(ValueError):r.complement(self.groups,self.ids[1:19])
 def test_duplicate(self):
  with self.assertRaises(ValueError):r.complement(self.groups,self.ids[:17]+[self.ids[16]])
 def test_original_frame_preserved(self):
  c={**S,"case_id":"smoke_oat"};p=r.taskpack(r.SMOKE,[c],m.SYN,0,H,None,H);ph=g.objhash(p);a=r.approval(p,ph);r.checkapproval(p,ph,a,g.objhash(a));self.assertEqual(p["tasks"][0]["framed_prompt_sha256"],g.digest(m.frame(c["messages"])))
 def test_real_requires_qualification(self):
  cs=[{**S,"case_id":i,"classification":m.CLASS} for i in self.ids[18:24]]
  with self.assertRaises(ValueError):r.taskpack("P45-P12-R1-B01",cs,m.CLASS,1,H,None,H)
  self.assertEqual(r.taskpack("P45-P12-R1-B01",cs,m.CLASS,1,H,H,H)["max_calls"],6)
 def test_model_change_rejected(self):
  p=r.taskpack(r.SMOKE,[{**S,"case_id":"smoke_oat"}],m.SYN,0,H,None,H);p["model_requested"]="auto"
  with self.assertRaises(ValueError):r.checkpack(p)
 def test_original_batch_id_denied(self):
  self.assertFalse(r.name_ok("P45-P12-CODEX-B04"))
if __name__=="__main__":unittest.main()
