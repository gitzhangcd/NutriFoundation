#!/usr/bin/env python3
"""Synthetic-only checks for P4.4 post-freeze evaluation semantics."""
import sys,unittest,os
from pathlib import Path
ROOT=Path.cwd().resolve()
sys.path.insert(0,str(ROOT/"src/u3r2p2a2"))
import a28_p4_reference_evaluate as m
class Checks(unittest.TestCase):
 def test_topk_is_per_scope(self):
  r={("i","FoodOn","C0"):[("FoodOn","v","a"),("FoodOn","v","b")],("i","FNDDS","C0"):[("FNDDS","v","c"),("FNDDS","v","d")]}
  self.assertEqual(m.rank_candidates(r,"i",("FoodOn","FNDDS"),"C0",1),{("FoodOn","v","a"),("FNDDS","v","c")})
 def test_partition_is_not_precision(self):
  r=m.row_metrics({"a","b","c","d","e"},{"a","z"},{"b"},{"a","b","c","z"})
  self.assertEqual((r["reference_hits"],r["negative_overlap"],r["reviewed_neither"],r["unreviewed_edges"]),(1,1,1,2))
  self.assertTrue(r["hit"])
 def test_zero_reference_retained(self):
  a=m.row_metrics({"x"},set(),set(),set())
  b=m.row_metrics(set(),{"p"},set(),{"p"})
  c=m.row_metrics({"p"},{"p"},set(),{"p"})
  z=m.aggregate([a,b,c])
  self.assertEqual((z["cases"],z["reference_cases"],z["hit_cases"],z["cases_with_candidates"]),(3,2,1,2))
  self.assertEqual(z["reference_hit_fraction"],0.5)
  self.assertAlmostEqual(z["all_case_observed_hit_fraction"],1/3)
  self.assertIsNone(m.aggregate([a])["reference_hit_fraction"])
 def test_pair(self):
  v=m.pair({"1","2"},{"2","3","4"},{"1","2","3","4","5"})
  self.assertEqual((v["gain"],v["loss"],v["both"],v["neither"],v["delta_cases"],v["delta_pp"]),(1,2,1,1,-1,-20.0))
 def test_interaction(self):
  h={"L11":{"a","b"},"L10":{"c"},"L01":{"c"},"L00":{"a"}}
  z=m.interaction(h,{"a","b","c","d"})
  self.assertEqual(z["case_delta_histogram"],{"-2":1,"-1":0,"0":1,"1":1,"2":1})
  self.assertEqual(z["delta_cases"],1)
  self.assertEqual(z["delta_pp"],25.0)
 def test_historical_modes(self):
  def sup(x):return x["relation"]!="UNRESOLVED"
  def nr(x):return sup(x) and x["relation"]!="RELATED"
  r={"i":{"independent_candidates":[{"target_key":["a"],"relation":"RELATED"},{"target_key":["b"],"relation":"CLOSE"}],"hard_negatives":[{"target_key":["c"],"conflict_type":"TARGET_SPECIFIC_CONDITION"},{"target_key":["d"],"conflict_type":"OTHER"}]}}
  p,n,_=m.selections(r,["i"],"RAW_PRIMARY",sup,nr)
  self.assertEqual(p["i"],{("a",),("b",)});self.assertEqual(n["i"],{("c",),("d",)})
  p,n,_=m.selections(r,["i"],"CONSERVATIVE_SECONDARY",sup,nr)
  self.assertEqual(p["i"],{("b",)});self.assertEqual(n["i"],{("d",)})
if __name__=="__main__":
 suite=unittest.defaultTestLoader.loadTestsFromTestCase(Checks)
 result=unittest.TextTestRunner(verbosity=1).run(suite)
 if not result.wasSuccessful():raise SystemExit(1)
 # A synthetic path acts as reference payload; do not touch real refs.
 fake="runs/_p44_synthetic_reference_probe.json"
 st=m.fence({"pins":{fake:"0"*64},"reference_payload_paths":[fake]},"evaluate")
 for event,args in [("open",(str(ROOT/fake),"r",0)),("open",(str(ROOT/"runs/_p44_forbidden_write"),"w",os.O_WRONLY)),("socket.connect",(None,None)),("subprocess.Popen",(None,None,None,None))]:
  try:sys.audit(event,*args)
  except PermissionError:pass
  else:raise AssertionError("FENCE_NOT_DENIED")
 assert st["denied"]==4 and not st["reference_payload_opens"]
 print("PASS_4_SYNTHETIC_IO_DENIAL_CHECKS")
