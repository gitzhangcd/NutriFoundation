#!/usr/bin/env python3
from pathlib import Path
import unittest,sys
sys.path.insert(0,str(Path.cwd()/"src/u3r2p2a2"))
import a28_p45_p2_ablation_v01 as a
class Tests(unittest.TestCase):
 def test_A(self):
  pr={k:k in ("O0","O1","I","C") for k in a.p.SLOTS_ALL}
  for s,T in (("FoodOn",40),("FOODON_EXTENSION",24)):
   x,k=a.plan_for(a.A[2],s,pr);y,q=a.plan_for(a.A[3],s,pr)
   self.assertEqual(k,q);self.assertEqual({j:v["weight"] for j,v in x.items()},{j:v["weight"] for j,v in y.items()})
   self.assertEqual(y["I"]["topk"],3*T//8);self.assertEqual(y["O0"],x["O0"]);self.assertEqual(y["C"],x["C"])
 def test_abstain_no_cross_family(self):
  pr={k:k in a.ORIG for k in a.p.SLOTS_ALL}
  self.assertEqual(a.plan_for(a.A[2],"FoodOn",pr),a.plan_for(a.A[3],"FoodOn",pr))
 def test_B_equal_slots(self):
  for bit in range(8):
   pr={k:k=="I" or (k in "SCR" and bool(bit&(1<<"SCR".index(k)))) for k in a.p.SLOTS_ALL}
   for arm in a.B:
    z,k=a.plan_for(arm,"FoodOn",pr);self.assertEqual(sum(v["topk"] for s,v in z.items() if pr[s]),40);self.assertEqual({v["weight"] for v in z.values()},{.25})
 def test_B_absence_and_factorial(self):
  pr={k:k=="I" for k in a.p.SLOTS_ALL}
  self.assertEqual(a.plan_for(a.B[0],"FoodOn",pr),a.plan_for(a.B[-1],"FoodOn",pr));self.assertEqual(len(a.factorial_pairs()),12)
 def test_C_one_factor(self):
  pr={k:True for k in a.p.SLOTS_ALL};base,k=a.plan_for(a.C[0],"FoodOn",pr)
  for arm in a.C:
   x,q=a.plan_for(arm,"FoodOn",pr);self.assertEqual({s:v["topk"] for s,v in x.items()},{s:v["topk"] for s,v in base.items()})
   if q!=k:self.assertEqual(x,base)
 def test_fusion_original(self):
  pr={k:True for k in a.p.SLOTS_ALL}
  for arm,old in ((a.A[0],"L01"),(a.A[2],"L11")):
   z,k=a.plan_for(arm,"FoodOn",pr);ts=[("FoodOn","v",f"{i:03d}") for i in range(50)];ls={s:list(range(i,i+v["topk"])) for i,(s,v) in enumerate(z.items())}
   self.assertEqual(a.fuse(z,k,ls,ts,30),a.p.fuse(old,"FoodOn",{s:[ts[i] for i in v] for s,v in ls.items()},30))
if __name__=="__main__":unittest.main()
