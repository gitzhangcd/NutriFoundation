#!/usr/bin/env python3
"""Predeclared P4.5 frontier synthetic lexical screen. CPU only; no model calls."""
from pathlib import Path
import argparse,sys,json,hashlib,re,collections,os,socket
ROOT=Path.cwd().resolve()
sys.path.insert(0,str(ROOT/"src/model_gateway"));import gateway_v02 as g
sys.path.insert(0,str(ROOT/"src/u3r2p2a2"));from a28_p4_channels import validate,SYSTEM
RUBRIC=ROOT/"configs/model_gateway/P4FrontierLexicalRubric_v0.2.json"
CASES=ROOT/"configs/model_gateway/P4FrontierSyntheticCases_v0.1.json"
PROFILES=ROOT/"configs/model_gateway/Profiles_Frontier_v0.1.json"
BASE=ROOT/"runs/model_gateway/P45-P11-FRONTIER-001"
def need(ok,msg):
 if not ok:raise ValueError(msg)
def match(p,t):return bool(re.search(p,t,re.I))
def inspect(h,r):
 known=r["known"];identity=h["identity"]
 f=[{"q":x["q"],"e":x["e"],"missing_features":[k for k,p in r["identity_features"].items() if not match(p,x["q"])]} for x in identity]
 complete=sum(not x["missing_features"] for x in f)
 flags=[{"channel":k,"q":x["q"],"pattern_index":i} for k,v in h.items() for x in v for i,p in enumerate(r["contradiction_patterns"]) if match(p,x["q"])]
 comp=[]
 for x in h["composition"]:
  # Every cited anchor must have a matching lexical concept. This does NOT prove
  # support of every modifier or all ingredients. Missing citation coverage is separate.
  bad=[e for e in x["e"] if e not in r["composition_patterns"] or not match(r["composition_patterns"][e],x["q"])]
  comp.append({"q":x["q"],"e":x["e"],"unmatched_anchor_ids":bad})
 comp_anchors={e for x in comp for e in x["e"] if e.startswith("I") and e not in x["unmatched_anchor_ids"]}
 all_empty=all(not h[k] for k in ("identity","state","composition","region"))
 strict=bool(identity and complete==len(identity) and not flags and all(not x["unmatched_anchor_ids"] for x in comp)) if known else all_empty
 return {"known":known,"identity_nonempty":bool(identity),"all_channels_empty":all_empty,"identity_terms":len(identity),"identity_complete_terms":complete if known else None,"any_complete_identity":bool(complete) if known else None,"all_complete_identity":bool(identity and complete==len(identity)) if known else None,"appropriate_unknown_abstention":all_empty if not known else None,"strict_screen_pass":strict,"risk_signal_count":len(flags),"risk_signals":flags,"identity_feature_audit":f,"composition_lexical_anchor_mismatches":sum(bool(x["unmatched_anchor_ids"]) for x in comp),"composition_term_audit":comp,"composition_nonempty":bool(h["composition"]),"recipe_ingredient_anchors_covered":len(comp_anchors) if r["recipe"] else None,"state_applicable":r["state_required"] is not None,"state_feature_covered":any(match(r["state_required"],x["q"]) for x in h["state"]) if r["state_required"] else None,"region_applicable":r["region_required"] is not None,"region_feature_covered":any(match(r["region_required"],x["q"]) for x in h["region"]) if r["region_required"] else None,"state_nonempty":bool(h["state"]),"region_nonempty":bool(h["region"]),"channel_terms":{k:[{"q":x["q"],"e":x["e"]} for x in v] for k,v in h.items()}}
def evaluate_one(case,r,response):
 out={"case_id":case["case_id"],"category":r["category"],"known":r["known"],"attempted":response is not None,"execution_status":response["status"] if response else "NOT_ATTEMPTED_OR_NOT_RETURNED","runtime_seconds":response["runtime_seconds"] if response else None,"structure_valid":False,"validation_error":None,"strict_screen_pass":False,"state_applicable":r["state_required"] is not None,"region_applicable":r["region_required"] is not None,"recipe":r["recipe"]}
 if not response:return out
 if response["status"]!="CLI_COMPLETED_UNATTESTED":
  out["validation_error"]="EXECUTION_NOT_ADMITTED";out["diagnostic_class"]=response["metadata"].get("diagnostic_class");return out
 try:h=validate(response["raw_response"],json.loads(case["messages"][1]["content"]))
 except ValueError as e:out["validation_error"]=str(e);return out
 out["structure_valid"]=True;out.update(inspect(h,r));return out
def summarize(rows):
 n=len(rows);valid=[x for x in rows if x["structure_valid"]]
 known=[x for x in rows if x["known"]];states=[x for x in rows if x["state_applicable"]];regions=[x for x in rows if x["region_applicable"]];recipes=[x for x in rows if x["recipe"]];unknown=[x for x in rows if not x["known"]]
 return {"planned":n,"returned_attempts":sum(x["attempted"] for x in rows),"cli_completed":sum(x["execution_status"]=="CLI_COMPLETED_UNATTESTED" for x in rows),"structure_valid":len(valid),"strict_screen_pass":sum(x["strict_screen_pass"] for x in rows),"strict_pass_among_structurally_valid":sum(x["strict_screen_pass"] for x in valid),"known_cases":len(known),"known_any_complete_identity":sum(x.get("any_complete_identity") is True for x in known),"known_all_complete_identity":sum(x.get("all_complete_identity") is True for x in known),"unknown_cases":len(unknown),"unknown_appropriate_abstain":sum(x.get("appropriate_unknown_abstention") is True for x in unknown),"state_applicable":len(states),"state_feature_covered":sum(x.get("state_feature_covered") is True for x in states),"region_applicable":len(regions),"region_feature_covered":sum(x.get("region_feature_covered") is True for x in regions),"recipe_cases":len(recipes),"recipe_composition_nonempty":sum(x.get("composition_nonempty") is True for x in recipes),"cases_with_risk_signals":sum(x.get("risk_signal_count",0)>0 for x in valid),"cases_with_anchor_mismatches":sum(x.get("composition_lexical_anchor_mismatches",0)>0 for x in valid),"risk_signals":sum(x.get("risk_signal_count",0) for x in valid),"execution_status_counts":dict(collections.Counter(x["execution_status"] for x in rows)),"validation_errors":dict(collections.Counter(x["validation_error"] for x in rows if x["validation_error"]))}
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--plan-sha",required=True);ap.add_argument("--allow-partial-terminal",action="store_true");a=ap.parse_args()
 need(socket.gethostname()=="node01" and ROOT==g.NODE and os.environ.get("CUDA_VISIBLE_DEVICES")=="" ,"NODE_CPU_ONLY")
 plan=g.read(BASE/"FrontierDispatchPlan.json",a.plan_sha);need(plan["status"]=="FROZEN_BEFORE_DISPATCH" and plan["planned_calls"]==15,"PLAN_SCOPE")
 for path,pin in plan["code_and_input_pins"].items():
  need(g.digest((ROOT/path).read_bytes())==pin,"PIN_DRIFT")
 rub=g.read(RUBRIC);cs=g.read(CASES);ps=g.read(PROFILES);bycase={c["case_id"]:c for c in cs};need(len(bycase)==5 and set(bycase)==set(rub["cases"]),"CASE_CLOSURE")
 need(len(ps)==len(plan["batches"])==3,"PROFILE_CLOSURE")
 need(plan["classification"]=="PUBLIC_SYNTHETIC" and plan["no_retry"] and not plan["scientific_reference_qualified"],"SCOPE")
 results=[];bindings={}
 for p,pr in zip(ps,plan["batches"]):
  d=ROOT/"runs/model_gateway"/pr["batch"]
  pack=g.validate_pack(g.read(d/"TaskPack.json",pr["pack_sha256"]));auth=g.read(d/"Approval.json",pr["approval_sha256"])
  need(pack["profiles"]==[p] and pack["task_count"]==5 and auth["max_calls"]==5,"BATCH_CLOSURE")
  tmap=g.taskmap(pack);need(set(auth["task_ids"])==set(tmap),"APPROVAL_CLOSURE")
  for t in pack["tasks"]:
   g.check_approval(pack,pr["pack_sha256"],auth,t);need(t["messages"]==bycase[t["case_id"]]["messages"],"INPUT_DRIFT")
  bpath=d/"incoming/live.json";rows=[]
  if bpath.exists():
   raw=bpath.read_bytes();b=g.load_bytes(raw);g.check_bundle(pack,pr["pack_sha256"],b,auth,pr["approval_sha256"])
   rmap={x["task_id"]:x for x in b["responses"]};need(len(rmap)==len(b["responses"]),"RESPONSE_DUP")
   bindings[pr["batch"]]={"bundle_sha256":g.digest(raw),"response_count":len(rmap)}
  else:
   need(a.allow_partial_terminal,"MISSING_TERMINAL_RETURN")
   rmap={};bindings[pr["batch"]]={"bundle_sha256":None,"response_count":0}
  for t in pack["tasks"]:
   c=bycase[t["case_id"]];rr=evaluate_one(c,rub["cases"][c["case_id"]],rmap.get(t["task_id"]))
   rr.update(profile_id=p["profile_id"],model_requested=p["model"],reasoning_effort_requested=p["reasoning_effort"]);rows.append(rr)
  results.extend(rows)
 ag={p["profile_id"]:summarize([x for x in results if x["profile_id"]==p["profile_id"]]) for p in ps}
 need(len(results)==15 and all(x["planned"]==5 for x in ag.values()),"RESULT_CLOSURE")
 need(all(x["strict_screen_pass"]<=x["structure_valid"]<=x["cli_completed"]<=x["returned_attempts"]<=x["planned"] for x in ag.values()),"METRIC_CLOSURE")
 result={"version":"P45-P1.1-FRONTIER-SYNTHETIC-EVAL-v0.1","status":"PASS_FROZEN_SYNTHETIC_LEXICAL_SCREEN","plan_sha256":a.plan_sha,"classification":"PUBLIC_SYNTHETIC","per_profile":ag,"case_results":results,"response_bindings":bindings,"scientific_reference_qualified":False,"scientific_ranking_established":False,"backend_model_identity_attested":False,"billing_attested":False,"real_reference_hit_at12":"NOT_MEASURED","mapping_release":0}
 h=g.seal(BASE/"FrontierEvaluation.json",result)
 print(json.dumps({"status":result["status"],"receipt_sha256":h,"per_profile":ag,"bindings":bindings},ensure_ascii=False))
if __name__=="__main__":main()
