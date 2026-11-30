#!/usr/bin/env python3
"""Synthetic-only tests of P4.3 exact-text query reuse, slot budgets and ranks."""
import sys,unittest,os
from pathlib import Path
import numpy as np
ROOT=Path.cwd().resolve()
sys.path.insert(0,str(ROOT/"src/u3r2p2a2"))
import a28_p4_six_arm_retrieve_v03 as m

class SixArmChecks(unittest.TestCase):
 def row(self,abstain):
  v={k:None for k in m.SLOTS_ALL}
  v.update({"O0":"query: A","O1":"query: A","D0":"query: B","D1":"query: B"})
  if not abstain:v.update({"M0":"query: C","M1":"query: C","I":"query: C","C":"query: D"})
  return {"review_id":"synthetic","cohort":"EXPOSED19","identity_abstain":abstain,"views":v}
 def test_query_dedup_and_missing_slots(self):
  texts,slots=m.query_catalog([self.row(True)])
  self.assertEqual(texts,["query: A","query: B"])
  self.assertEqual(slots["synthetic","O0"],slots["synthetic","O1"])
  self.assertIsNone(slots["synthetic","I"])
 def test_planned_slot_totals(self):
  for s in m.SCOPES:
   for a in m.ARMS:
    self.assertEqual(sum(x["topk"] for x in m.slot_plan(a,s).values()),24 if s=="FOODON_EXTENSION" else 40)
 def check_case(self,abstain,scope):
  row=self.row(abstain);texts,slots=m.query_catalog([row])
  targets=[(scope,"v",str(i).zfill(3)) for i in range(40)]
  # All cosine scores tied: stable target tuple order must determine proposals.
  scores=np.ones((len(texts),len(targets)),dtype=np.float32)
  props=m.top_proposals([row],slots,scores,scope,targets)
  ranks,counts,co=m.arm_ranks([row],{("synthetic",scope):10},scope,targets,props)
  self.assertEqual(len(ranks),6)
  for x in ranks:
   a=x["arm"];c=counts[a]
   self.assertEqual(c["used_slots"]+c["unspent_slots"],c["planned_slots"])
   self.assertEqual(c["candidate_edges"],len(x["targets"]))
   self.assertEqual(x["targets"],[list(t) for t in targets[:len(x["targets"])]])
   self.assertLessEqual(len(x["targets"]),10)
   if abstain and a in ("L00","L01"):self.assertFalse(x["targets"])
   else:self.assertTrue(x["targets"])
  return counts
 def test_original_preserved_under_abstention(self):
  c=self.check_case(True,"FoodOn")
  self.assertEqual(c["L00"]["unspent_slots"],40)
  self.assertEqual(c["L01"]["unspent_slots"],40)
  self.assertEqual(c["L10"]["unspent_slots"],20)
  self.assertEqual(c["L11"]["unspent_slots"],20)
 def test_partial_channels_no_reallocation(self):
  c=self.check_case(False,"FoodOn")
  self.assertEqual(c["L00"]["used_slots"],40)
  self.assertEqual(c["L01"]["used_slots"],20)
  self.assertEqual(c["L10"]["used_slots"],40)
  self.assertEqual(c["L11"]["used_slots"],30)
 def test_extension_budget(self):
  c=self.check_case(False,"FOODON_EXTENSION")
  self.assertEqual(c["L01"]["used_slots"],12)
  self.assertEqual(c["L11"]["used_slots"],18)
 def test_weighted_rrf_tie_order(self):
  a=("FoodOn","v","a");b=("FoodOn","v","b")
  p={"O0":[a,b],"O1":[b,a]}
  self.assertEqual(m.fuse("C0","FoodOn",p,2),[a,b])
 def test_budget_no_duplicates(self):
  a=("FoodOn","v","a");b=("FoodOn","v","b")
  p={"O0":[a,b],"O1":[a,b]}
  self.assertEqual(m.fuse("C0","FoodOn",p,1),[a])

if __name__=="__main__":
 suite=unittest.defaultTestLoader.loadTestsFromTestCase(SixArmChecks)
 r=unittest.TextTestRunner(verbosity=1).run(suite)
 if not r.wasSuccessful():raise SystemExit(1)
 st=m.setup({"pins":{}},"prepare",None)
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
