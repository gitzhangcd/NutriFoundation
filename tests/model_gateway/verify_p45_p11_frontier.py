#!/usr/bin/env python3
from pathlib import Path
import unittest,json,sys
sys.path.insert(0,str(Path.cwd()/"scripts"));import a28_p45_p11_evaluate as m
from a28_p4_channels import validate
C={x["case_id"]:x for x in json.loads(m.CASES.read_bytes())}
R=json.loads(m.RUBRIC.read_bytes())["cases"]
def term(q,e=("N",)):return {"q":q,"e":list(e)}
def raw(i=(),s=(),c=(),r=()):return json.dumps({"identity":list(i),"state":list(s),"composition":list(c),"region":list(r)})
def assess(k,output):return m.evaluate_one(C[k],R[k],{"status":"CLI_COMPLETED_UNATTESTED","runtime_seconds":1,"raw_response":output,"metadata":{}})
class Checks(unittest.TestCase):
 def test_good_brisket(self):
  z=assess("beef_brisket",raw([term("tomato braised beef brisket")],[term("braised")],[term("beef brisket",["I1"]),term("tomato",["I2"]),term("ginger",["I3"])]))
  self.assertTrue(z["strict_screen_pass"]);self.assertEqual(z["recipe_ingredient_anchors_covered"],3);self.assertTrue(z["state_feature_covered"])
 def test_cap(self):
  z=assess("beef_brisket",raw([term("tomato stewed beef brisket")],c=[term(x,[i]) for i,x in [("I1","beef"),("I2","tomato"),("I3","ginger"),("I4","soy sauce")]]))
  self.assertFalse(z["structure_valid"]);self.assertEqual(z["validation_error"],"CHANNEL_CAP")
 def test_coix_identity(self):
  self.assertTrue(assess("coix_powder",raw([term("cooked coix seed flour")],[term("cooked")]))["strict_screen_pass"])
  z=assess("coix_powder",raw([term("cooked yam powder")]))
  self.assertTrue(z["structure_valid"]);self.assertFalse(z["strict_screen_pass"]);self.assertGreater(z["risk_signal_count"],0)
 def test_negation(self):
  self.assertTrue(assess("black_soy_drink",raw([term("black soybean drink without added sucrose")]))["strict_screen_pass"])
  z=assess("black_soy_drink",raw([term("sugar-free black soybean drink")]))
  self.assertFalse(z["strict_screen_pass"]);self.assertGreater(z["risk_signal_count"],0)
 def test_identity_alternate(self):
  z=assess("black_soy_drink",raw([term("black soybean drink without added sucrose"),term("black soybean drink")]))
  self.assertTrue(z["any_complete_identity"]);self.assertFalse(z["all_complete_identity"]);self.assertFalse(z["strict_screen_pass"])
 def test_region(self):
  z=assess("cantonese_rice",raw([term("Cantonese lotus leaf sticky rice chicken")],c=[term("glutinous rice",["I1"]),term("chicken",["I2"])],r=[term("Cantonese")]))
  self.assertTrue(z["strict_screen_pass"]);self.assertTrue(z["region_feature_covered"])
 def test_anchor_mismatch(self):
  z=assess("beef_brisket",raw([term("tomato stewed beef brisket")],c=[term("ginger",["I2"])]))
  self.assertTrue(z["structure_valid"]);self.assertEqual(z["composition_lexical_anchor_mismatches"],1);self.assertFalse(z["strict_screen_pass"])
 def test_unknown(self):
  self.assertTrue(assess("unknown_qzv",raw())["appropriate_unknown_abstention"])
  self.assertFalse(assess("unknown_qzv",raw([term("unknown food")]))["strict_screen_pass"])
 def test_failure_denominator(self):
  rr=[assess("unknown_qzv",raw()),m.evaluate_one(C["coix_powder"],R["coix_powder"],None),m.evaluate_one(C["beef_brisket"],R["beef_brisket"],{"status":"CLI_FAILED","runtime_seconds":3,"metadata":{"diagnostic_class":"UNCLASSIFIED_CLI_FAILURE"}})]
  z=m.summarize(rr);self.assertEqual((z["planned"],z["returned_attempts"],z["structure_valid"],z["strict_screen_pass"]),(3,2,1,1))
if __name__=="__main__":unittest.main()
