#!/usr/bin/env python3
"""B1 post-rank-freeze local matched reference evaluation.
Uses exact P44 reference loader, predicates, rank cutoffs and metric functions.
New single-use authorization. No historical scorer invocation, inference, tuning,
or external transfer. Old ranks read only after independent new rank freeze.
"""
from pathlib import Path
import os,sys,json,collections,argparse,socket,datetime
import a28_p4_reference_evaluate as p
ROOT=p.ROOT
OUT=ROOT/"runs/model_gateway/P45-P12-B1-001"
EVAL=OUT/"evaluation"
CFG=ROOT/"configs/udf/u3r2p2a2/A28P45P12B1ReferenceEvaluation_v0.1.json"
OLD=ROOT/"configs/udf/u3r2p2a2/A28P4ReferenceEvaluation_v0.1.json"
SOL=ROOT/"runs/model_gateway/P45-P12-RECOVERY-001/audits/through_recovery_05/PrivateLLMChannelViews51.json"
CF=OUT/"retrieval/CandidateFreezeReceipt.json"
VF=OUT/"retrieval/IndependentRankVerificationReceipt.json"
SR=OUT/"retrieval/SolPrivateRanks.jsonl"
HIST=p.B/"p4_reference_evaluation_001/AggregateEvaluation.json"
MODELS=("QWEN","SOL")
need=p.need
def guard():
 need(socket.gethostname()=="node01" and str(ROOT)=="/data/home/zcd/projects/NutriFoundation" and os.environ.get("CUDA_VISIBLE_DEVICES")=="","HOST_CPU_ONLY")
def fence(c,mode):
 allow={ROOT/x for x in c["pins"]}|{CFG,OLD,Path(__file__).resolve(),EVAL/"PreflightReceipt.json",EVAL/"EvaluationAuthorization.json"}
 protected={ROOT/x for x in c["reference_payload_paths"]}
 state={"denied":0,"reference_phase":False,"opens":collections.Counter()}
 def deny():state["denied"]+=1;raise PermissionError("B1_REFERENCE_IO_DENIED")
 def hook(event,args):
  if event in ("subprocess.Popen","os.system","os.exec","os.posix_spawn","socket.connect","socket.bind","socket.getaddrinfo"):deny()
  if event!="open" or isinstance(args[0],int):return
  z=Path(os.fsdecode(args[0])).resolve();m=args[1] or "";fl=args[2] or 0
  w=any(x in m for x in "wax+") or fl&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND)
  if z.is_relative_to(ROOT):
   if w and z.is_relative_to(EVAL):return
   if not w and (z in allow or z.is_relative_to(EVAL)):
    if z in protected:
     if not state["reference_phase"]:deny()
     state["opens"][p.rpath(z)]+=1
    return
   deny()
  elif w:deny()
  elif not any(z.is_relative_to(Path(x)) for x in ("/usr","/lib","/lib64","/etc","/proc","/sys","/dev")):deny()
 sys.addaudithook(hook);return state
def gate(c,old):
 f=p.jp(c,CF);v=p.jp(c,VF)
 need(f["status"]=="PASS_B1_MATCHED_RANK_FREEZE" and v["status"]=="PASS_INDEPENDENT_FULL_B1_REPLAY" and v["candidate_freeze_sha256"]==c["pins"][p.rpath(CF)],"NEW_RANK_FREEZE")
 need(f["sol_ranks_sha256"]==c["pins"][p.rpath(SR)] and f["sol_groups"]==f["qwen_groups"]==1224 and f["identical_control_groups"]==408 and f["target_universe_count"]==30019 and f["scope_budgets"]==204 and f["reference_payload_reads"]==0 and f["new_llm_calls"]==0,"MATCHED_GATE")
 co,qix,gix,budget,o,e,by,qr=p.load_rank_phase(old)
 s=p.jp(c,SOL);six={x["review_id"]:x for x in s["rows"]}
 need(len(six)==len(s["rows"])==51 and set(six)==set(qix) and sum(x["view_stats"]["identity_abstain"] for x in six.values())==4,"SOL_CASE_CLOSURE")
 need(len(s["budgets"])==204 and {(x["review_id"],x["scope"]):x["pool_budget"] for x in s["budgets"]}==budget,"SOL_BUDGET_CLOSURE")
 for i,x in six.items():
  y=qix[i];need(x["source_ref"]==y["source_ref"] and x["source_artifact_sha256"]==y["artifact_sha256"] and x["cohort"]==y["cohort"] and y["q0"]==[x["views"]["O0"],x["views"]["O1"]],"SOL_SOURCE_BIND")
 sr=p.idx(p.lines(SR,f["sol_ranks_sha256"]),p.ARMS,qix,budget,by)
 need(all(sr[i,s,a]==qr[i,s,a] for i in qix for s in p.SCOPES for a in ("C0","D0")),"CONTROL_DRIFT")
 for (i,s,a),x in sr.items():
  if six[i]["view_stats"]["identity_abstain"]:need(bool(x)==(a not in ("L00","L01")),"SOL_ABSTAIN_RANK")
 return co,qix,gix,six,budget,o,e,by,qr,sr
def cross_interaction(h,den,a,b):
 vals=collections.Counter((int(i in h["SOL",a])-int(i in h["SOL",b]))-(int(i in h["QWEN",a])-int(i in h["QWEN",b])) for i in den)
 z=sum(k*n for k,n in vals.items());return {"denominator":len(den),"delta_cases":z,"delta_pp":100*z/len(den) if den else None,"case_delta_histogram":{str(k):vals[k] for k in range(-2,3)}}
def closure_metrics(rows):
 need(all(x["candidate_edges"]==x["reference_hits"]+x["negative_overlap"]+x["unreviewed_edges"]+x["reviewed_neither"] for x in rows),"EDGE_PARTITION")
 return p.aggregate(rows)
def main():
 ap=argparse.ArgumentParser();ap.add_argument("mode",choices=["preflight","evaluate"]);ap.add_argument("--contract-sha256",required=True);ap.add_argument("--preflight-sha256");ap.add_argument("--authorization-sha256");a=ap.parse_args();guard()
 c=p.read(CFG,a.contract_sha256);need(c["runner_sha256"]==p.sha(Path(__file__).read_bytes()) and c["status"]=="FROZEN_B1_LOCAL_REFERENCE_EVALUATION","CONTRACT")
 old=p.read(OLD,c["old_evaluation_contract_sha256"]);need(old["runner_sha256"]==p.sha(Path(p.__file__).read_bytes()),"OLD_EVALUATOR")
 need(all(c["pins"].get(k)==v for k,v in old["pins"].items()) and c["reference_payload_paths"]==old["reference_payload_paths"],"OLD_REFERENCE_PINS")
 state=fence(c,a.mode)
 # Revalidate every non-reference pin before accessing any reference payload.
 for x,h in c["pins"].items():
  if x not in c["reference_payload_paths"]:p.pin(ROOT/x,h)
 co,qix,gix,six,budget,o,e,by,qr,sr=gate(c,old)
 if a.mode=="preflight":
  need(not EVAL.exists(),"PREFLIGHT_EXISTS");EVAL.mkdir(mode=0o700)
  r={"status":"PASS_B1_POST_FREEZE_PREFLIGHT","contract_sha256":a.contract_sha256,"candidate_freeze_sha256":c["pins"][p.rpath(CF)],"independent_rank_verification_sha256":c["pins"][p.rpath(VF)],"cases":51,"qwen_rank_groups":1224,"sol_rank_groups":1224,"identical_control_groups":408,"reference_payload_reads":0,"application_io_denials":state["denied"],"new_llm_calls":0,"new_embedding_calls":0}
  print(json.dumps({**r,"receipt_sha256":p.save(EVAL/"PreflightReceipt.json",r)}),flush=True);return
 pre=p.read(EVAL/"PreflightReceipt.json",a.preflight_sha256);auth=p.read(EVAL/"EvaluationAuthorization.json",a.authorization_sha256)
 need(pre["status"]=="PASS_B1_POST_FREEZE_PREFLIGHT" and pre["contract_sha256"]==a.contract_sha256 and pre["candidate_freeze_sha256"]==c["pins"][p.rpath(CF)] and pre["reference_payload_reads"]==0,"PREFLIGHT_GATE")
 need(auth["status"]=="AUTHORIZED_B1_LOCAL_MATCHED_REFERENCE_EVALUATION" and auth["contract_sha256"]==a.contract_sha256 and auth["preflight_sha256"]==a.preflight_sha256 and auth["candidate_freeze_sha256"]==pre["candidate_freeze_sha256"] and auth["single_use"] and auth["user_authorized"] and auth["external_transfer_authorized"] is False and auth["publication_authorized"] is False and auth["mapping_release"]==0,"AUTHORIZATION_GATE")
 consumed=p.save(EVAL/"AuthorizationConsumed.json",{"status":"CONSUMED_B1_LOCAL_ONLY","authorization_sha256":a.authorization_sha256,"contract_sha256":a.contract_sha256,"preflight_sha256":a.preflight_sha256})
 state["reference_phase"]=True
 refs,unused_h0,supported,nonrelated=p.load_references(old,co,qix,budget,o,e,by)
 history=p.jp(c,HIST);histix={(x["cohort"],x["report"],x["domain"],x["arm"],x["k"]):x for x in history["metrics"]}
 ranks={"QWEN":qr,"SOL":sr};gi={"QWEN":gix,"SOL":six}
 rows=[];metrics=[];model_pairs=[];within=[];interactions=[];cross=[];scope_metrics=[];subgroups=[];old_reconciled=0
 modes={k:["RAW_PRIMARY","RAW_NONRELATED"]+(["CONSERVATIVE_SECONDARY"] if k=="EXPOSED32" else []) for k in co}
 for cohort,cs in co.items():
  for mode in modes[cohort]:
   pos,neg,rev=p.selections(refs,cs,mode,supported,nonrelated)
   for domain,univ,scopes in (("ORIGINAL",o,p.SCOPES[:3]),("EXTENSION",e,p.SCOPES[3:])):
    den={i for i in cs if pos[i]&univ}
    hits={}
    for model in MODELS:
     for arm in p.ARMS:
      for k in p.KS:
       rr=[]
       for i in cs:
        z=p.row_metrics(p.rank_candidates(ranks[model],i,scopes,arm,k),pos[i]&univ,neg[i]&univ,rev[i])
        row={"cohort":cohort,"model":model,"report":mode,"domain":domain,"arm":arm,"k":k,"review_id":i,"generation_abstain":gi[model][i]["view_stats"]["identity_abstain"],**z};rr.append(row);rows.append(row)
       hits[model,arm,k]={x["review_id"] for x in rr if x["hit"]}
       ag=closure_metrics(rr);metrics.append({"cohort":cohort,"model":model,"report":mode,"domain":domain,"arm":arm,"k":k,**ag})
       if model=="QWEN":
        oldag=histix[cohort,mode,domain,arm,k]
        need(all(oldag[key]==value for key,value in ag.items()),"OLD_P44_METRIC_DRIFT");old_reconciled+=1
      need(all(hits[model,arm,x]<=hits[model,arm,y] for x,y in zip(p.KS,p.KS[1:])),"MONOTONIC")
    for arm in p.ARMS:
     for k in p.KS:
      model_pairs.append({"cohort":cohort,"report":mode,"domain":domain,"arm":arm,"k":k,**p.pair(hits["SOL",arm,k],hits["QWEN",arm,k],den)})
    for k in (12,"POOL"):
     hh={(m,a):hits[m,a,k] for m in MODELS for a in p.ARMS}
     for model in MODELS:
      for ta,cb,name in p.PAIRS:within.append({"cohort":cohort,"model":model,"report":mode,"domain":domain,"k":k,"contrast":name,"treatment":ta,"control":cb,**p.pair(hh[model,ta],hh[model,cb],den)})
      interactions.append({"cohort":cohort,"model":model,"report":mode,"domain":domain,"k":k,"contrast":"(L11-L10)-(L01-L00)",**p.interaction({a:hh[model,a] for a in p.ARMS},den)})
     for ta,cb,name in p.PAIRS:cross.append({"cohort":cohort,"report":mode,"domain":domain,"k":k,"contrast":name,"treatment":ta,"control":cb,**cross_interaction(hh,den,ta,cb)})
   if mode=="RAW_PRIMARY":
    for scope in p.SCOPES:
     for model in MODELS:
      for arm in p.ARMS:
       rr=[p.row_metrics(set(ranks[model][i,scope,arm][:12]),pos[i]&by[scope],neg[i]&by[scope],rev[i]) for i in cs]
       scope_metrics.append({"cohort":cohort,"model":model,"scope":scope,"arm":arm,"k":12,**closure_metrics(rr)})
 # Pooled descriptive RAW_PRIMARY uses union of the two cohort denominators;
 # no pooling of incompatible conservative modes.
 ri=collections.defaultdict(list)
 for x in rows:ri[x["model"],x["report"],x["domain"],x["arm"],x["k"]].append(x)
 for mode in ("RAW_PRIMARY","RAW_NONRELATED"):
  for domain in ("ORIGINAL","EXTENSION"):
   hh={}
   for model in MODELS:
    for arm in p.ARMS:
     for k in p.KS:
      rr=ri[model,mode,domain,arm,k];need(len(rr)==51,"POOLED_CASES")
      metrics.append({"cohort":"ALL","model":model,"report":mode,"domain":domain,"arm":arm,"k":k,**closure_metrics(rr)})
      hh[model,arm,k]={x["review_id"] for x in rr if x["hit"]}
   den={x["review_id"] for x in ri["QWEN",mode,domain,"C0",12] if x["has_reference"]}
   for arm in p.ARMS:
    for k in p.KS:model_pairs.append({"cohort":"ALL","report":mode,"domain":domain,"arm":arm,"k":k,**p.pair(hh["SOL",arm,k],hh["QWEN",arm,k],den)})
   for k in (12,"POOL"):
    h={(m,a):hh[m,a,k] for m in MODELS for a in p.ARMS}
    for model in MODELS:
     for ta,cb,name in p.PAIRS:within.append({"cohort":"ALL","model":model,"report":mode,"domain":domain,"k":k,"contrast":name,"treatment":ta,"control":cb,**p.pair(h[model,ta],h[model,cb],den)})
     interactions.append({"cohort":"ALL","model":model,"report":mode,"domain":domain,"k":k,"contrast":"(L11-L10)-(L01-L00)",**p.interaction({a:h[model,a] for a in p.ARMS},den)})
    for ta,cb,name in p.PAIRS:cross.append({"cohort":"ALL","report":mode,"domain":domain,"k":k,"contrast":name,"treatment":ta,"control":cb,**cross_interaction(h,den,ta,cb)})
 # Prespecified descriptive strata; not independent tests or causal attribution.
 strata={}
 for i in qix:
  qa=gix[i]["view_stats"]["identity_abstain"];sa=six[i]["view_stats"]["identity_abstain"]
  strata[i]="BOTH_ABSTAIN" if qa and sa else "RESCUED_IDENTITY" if qa and not sa else "LOST_IDENTITY" if not qa and sa else "BOTH_IDENTITY"
 for cohort in ("EXPOSED19","EXPOSED32","ALL"):
  for label in ("BOTH_ABSTAIN","RESCUED_IDENTITY","LOST_IDENTITY","BOTH_IDENTITY"):
   cs={i for i in qix if strata[i]==label and (cohort=="ALL" or qix[i]["cohort"]==cohort)}
   for model in MODELS:
    for arm in p.ARMS:
     rr=[x for x in ri[model,"RAW_PRIMARY","ORIGINAL",arm,12] if x["review_id"] in cs]
     subgroups.append({"cohort":cohort,"stratum":label,"model":model,"arm":arm,**closure_metrics(rr)})
 need(old_reconciled==300,"HISTORICAL_QWEN_CLOSURE")
 primary=[x for x in metrics if x["report"]=="RAW_PRIMARY" and x["domain"]=="ORIGINAL" and x["k"]==12]
 need({(x["cohort"],x["reference_cases"]) for x in primary}=={("EXPOSED19",18),("EXPOSED32",22),("ALL",40)},"PRIMARY_DENOMINATORS")
 need(all(x["gain"]==x["loss"]==0 for x in model_pairs if x["arm"] in ("C0","D0")),"CONTROL_METRIC_DRIFT")
 need(state["denied"]==0,"IO_DENIED")
 agg={"version":"A28-P45-P12-B1-MATCHED-REFERENCE-v0.1","status":"PASS_B1_MATCHED_LOCAL_DEVELOPMENT_EVALUATION","primary_definition":"RAW_PRIMARY ORIGINAL Reference-Hit@12: top 12 within original scopes, union; eligible reference-positive case denominator; all 51 retained in workflow coverage; ALL pooled descriptive","metrics":metrics,"model_pairs":model_pairs,"within_model_pairs":within,"interactions":interactions,"cross_model_mechanism_differences":cross,"scope_primary_top12":scope_metrics,"generation_status_subgroups":subgroups,"scientific_precision_recall":"NOT_ESTIMABLE","scientific_reference_qualified":False,"backend_model_identity_attested":False,"publication_authorized":False,"mapping_release":0}
 ah=p.save(EVAL/"AggregateEvaluation.json",agg);ph=p.save(EVAL/"PrivateCaseEvaluation.jsonl",b"".join(p.canonical(x) for x in rows))
 rc={"status":agg["status"],"contract_sha256":a.contract_sha256,"preflight_sha256":a.preflight_sha256,"authorization_sha256":a.authorization_sha256,"authorization_consumed_sha256":consumed,"candidate_freeze_sha256":c["pins"][p.rpath(CF)],"independent_rank_verification_sha256":c["pins"][p.rpath(VF)],"aggregate_sha256":ah,"private_case_sha256":ph,"cases":51,"old_qwen_metric_rows_reconciled":old_reconciled,"metric_rows":len(metrics),"case_rows":len(rows),"paired_model_rows":len(model_pairs),"within_model_pair_rows":len(within),"cross_mechanism_rows":len(cross),"reference_payload_paths_read":len(state["opens"]),"application_io_denials":state["denied"],"new_llm_calls":0,"new_embedding_calls":0,"historical_scorer_rerun":False,"external_transfer_authorized":False,"publication_authorized":False,"scientific_reference_qualified":False,"mapping_release":0}
 h=p.save(EVAL/"EvaluationReceipt.json",rc)
 # Keep stdout aggregate-only and short; detailed report is read separately.
 print(json.dumps({**rc,"receipt_sha256":h,"primary_counts":[{k:x[k] for k in ("cohort","model","arm","reference_cases","hit_cases","reference_edges_hit","negative_overlap","candidate_edges","unreviewed_edges","cases_with_candidates")} for x in primary]},ensure_ascii=False),flush=True)
if __name__=="__main__":main()
