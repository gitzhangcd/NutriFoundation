#!/usr/bin/env python3
"""Post-freeze evaluator for P2.1-3. P2.0 runs preflight only.
Exact old reference semantics, single-use new local owner authorization,
paired edge tracking and multi-depth dominance; no inference or tuning."""
from pathlib import Path
import argparse,collections,json,os,socket,sys
import a28_p4_reference_evaluate as p
ROOT=p.ROOT;BASE=ROOT/"runs/model_gateway/P45-P2-ABLATION-001";OUT=BASE/"evaluation"
CFG=ROOT/"configs/udf/u3r2p2a2/A28P45P2ReferenceEvaluation_v0.1.json"
OLD=ROOT/"configs/udf/u3r2p2a2/A28P4ReferenceEvaluation_v0.1.json"
PLAN=ROOT/"configs/udf/u3r2p2a2/A28P45P2OrthogonalAblation_v0.1.json"
RANK=BASE/"rank_freeze/PrivateAblationRanks.jsonl"
FREEZE=BASE/"rank_freeze/AblationRankFreezeReceipt.json"
VERIFY=BASE/"rank_freeze/IndependentRankVerificationReceipt.json"
B1=ROOT/"runs/model_gateway/P45-P12-B1-001"
SOL=ROOT/"runs/model_gateway/P45-P12-RECOVERY-001/audits/through_recovery_05/PrivateLLMChannelViews51.json"
need=p.need
def guard():need(socket.gethostname()=="node01" and str(ROOT)=="/data/home/zcd/projects/NutriFoundation" and os.environ.get("CUDA_VISIBLE_DEVICES")=="","NODE_CPU")
def fence(c):
 allow={ROOT/x for x in c["pins"]}|{CFG,OLD,Path(__file__).resolve(),OUT/"PreflightReceipt.json",OUT/"EvaluationAuthorization.json"}
 protected={ROOT/x for x in c["reference_payload_paths"]};st={"phase":False,"denied":0,"opens":collections.Counter()}
 def deny():st["denied"]+=1;raise PermissionError("P2_REFERENCE_IO_DENIED")
 def hook(event,args):
  if event in ("subprocess.Popen","os.system","os.exec","os.posix_spawn","socket.connect","socket.bind","socket.getaddrinfo"):deny()
  if event!="open" or isinstance(args[0],int):return
  z=Path(os.fsdecode(args[0])).resolve();m=args[1] or "";fl=args[2] or 0
  w=any(x in m for x in "wax+") or fl&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND)
  if z.is_relative_to(ROOT):
   if w and z.is_relative_to(OUT):return
   if not w and (z in allow or z.is_relative_to(OUT)):
    if z in protected:
     if not st["phase"]:deny()
     st["opens"][p.rpath(z)]+=1
    return
   deny()
  elif w:deny()
  elif not any(z.is_relative_to(Path(x)) for x in ("/usr","/lib","/lib64","/etc","/proc","/sys","/dev")):deny()
 sys.addaudithook(hook);return st
def negative_pair(x,y):
 """Maps per case to sets of known-negative targets; include no-positive cases."""
 need(set(x)==set(y),"NEGATIVE_PAIR_CASES")
 added=sum(len(x[i]-y[i]) for i in x);removed=sum(len(y[i]-x[i]) for i in x)
 net=sum(len(x[i])-len(y[i]) for i in x);need(net==added-removed,"NEGATIVE_CLOSURE")
 return {"negative_added_edges":added,"negative_removed_edges":removed,"net_negative_delta":net,"negative_count_increase_cases":sum(len(x[i])>len(y[i]) for i in x),"negative_count_decrease_cases":sum(len(x[i])<len(y[i]) for i in x)}
def verdict(rows):
 need({x["k"] for x in rows}=={1,3,12} and len(rows)==3,"DEPTHS")
 h=[x["delta_cases"] for x in rows];n=[x["net_negative_delta"] for x in rows]
 if all(x==0 for x in h+n):return "NO_NET_CHANGE"
 if min(h)>=0 and max(n)<=0:return "STRICT_DOMINANCE"
 if max(h)<=0 and min(n)>=0:return "DOMINATED"
 return "TRADEOFF"
def gate(c,old):
 pl=p.jp(c,PLAN);fr=p.jp(c,FREEZE);vr=p.jp(c,VERIFY)
 need(pl["status"]=="FROZEN_P2_0_ORTHOGONAL_REFERENCE_BLIND" and fr["status"]=="PASS_P2_0_ORTHOGONAL_RANK_FREEZE" and vr["status"]=="PASS_P2_0_INDEPENDENT_ALL_ARM_REPLAY" and vr["rank_freeze_sha256"]==c["pins"][p.rpath(FREEZE)] and fr["contract_sha256"]==c["pins"][p.rpath(PLAN)],"RANK_GATE")
 need(fr["rank_groups"]==3876 and fr["cases"]==51 and fr["scope_budgets"]==204 and fr["target_concepts"]==30019 and fr["new_llm_calls"]==fr["new_embedding_calls"]==fr["reference_payload_reads"]==0,"RANK_SCOPE")
 need(fr["outputs"]["PrivateAblationRanks.jsonl"]==c["pins"][p.rpath(RANK)] and fr["outputs"]==vr["outputs"] and fr["arms"]==pl["arms"],"RANK_PIN")
 co,qix,gix,budget,o,e,by,qr=p.load_rank_phase(old)
 six={x["review_id"]:x for x in p.jp(c,SOL)["rows"]};need(set(six)==set(qix) and sum(x["view_stats"]["identity_abstain"] for x in six.values())==4,"SOL_CASES")
 ranks=p.idx(p.lines(RANK,fr["outputs"]["PrivateAblationRanks.jsonl"]),pl["arms"],qix,budget,by)
 bf=p.jp(c,B1/"retrieval/CandidateFreezeReceipt.json");bp=B1/"retrieval/SolPrivateRanks.jsonl";need(bf["sol_ranks_sha256"]==fr["B1_rank_sha256_reproduced"]==c["pins"][p.rpath(bp)],"B1_GATE")
 base=p.idx(p.lines(bp,bf["sol_ranks_sha256"]),p.ARMS,qix,budget,by)
 for i in qix:
  for s in p.SCOPES:
   need(ranks[i,s,"A_L01_FIXED"]==base[i,s,"L01"] and ranks[i,s,"A_L11_FIXED"]==ranks[i,s,"C_W50_K60"]==base[i,s,"L11"],"BASE_RANK_DRIFT")
   need(ranks[i,s,"B_ISCR"]==ranks[i,s,"A_L01_RECLAIM_I"],"FULL_CONTROL")
   need(all(set(ranks[i,s,a])==set(ranks[i,s,"C_W50_K60"]) for a in pl["arms"] if a.startswith("C_W")),"C_POOL_DRIFT")
 for k,n in (("I",47),("S",30),("C",29),("R",3)):need(sum(x["views"][k] is not None for x in six.values())==n,"CHANNEL_COUNTS")
 return pl,co,qix,budget,o,e,by,ranks,six
def main():
 ap=argparse.ArgumentParser();ap.add_argument("mode",choices=("preflight","evaluate"));ap.add_argument("--contract-sha256",required=True);ap.add_argument("--preflight-sha256");ap.add_argument("--authorization-sha256");args=ap.parse_args();guard()
 c=p.read(CFG,args.contract_sha256);need(c["status"]=="FROZEN_P2_REFERENCE_EVALUATION_ONLY" and c["runner_sha256"]==p.sha(Path(__file__).read_bytes()),"CONTRACT")
 old=p.read(OLD,c["old_contract_sha256"]);need(old["runner_sha256"]==p.sha(Path(p.__file__).read_bytes()) and all(c["pins"].get(k)==v for k,v in old["pins"].items()) and c["reference_payload_paths"]==old["reference_payload_paths"],"OLD_CONTRACT")
 st=fence(c)
 for x,h in c["pins"].items():
  if x not in c["reference_payload_paths"]:p.pin(ROOT/x,h)
 pl,co,qix,budget,o,e,by,ranks,six=gate(c,old)
 if args.mode=="preflight":
  need(not OUT.exists(),"PREFLIGHT_EXISTS");OUT.mkdir(mode=0o700)
  rec={"status":"PASS_P2_POST_FREEZE_REFERENCE_PREFLIGHT","contract_sha256":args.contract_sha256,"rank_freeze_sha256":c["pins"][p.rpath(FREEZE)],"independent_rank_verification_sha256":c["pins"][p.rpath(VERIFY)],"cases":51,"rank_groups":3876,"arms":19,"contrasts":21,"required_depths":[1,3,5,12,"POOL"],"reference_payload_reads":0,"new_llm_calls":0,"new_embedding_calls":0,"reference_authorization_created":False,"application_io_denials":st["denied"]}
  print(json.dumps({**rec,"receipt_sha256":p.save(OUT/"PreflightReceipt.json",rec)}));return
 pre=p.read(OUT/"PreflightReceipt.json",args.preflight_sha256);auth=p.read(OUT/"EvaluationAuthorization.json",args.authorization_sha256)
 need(pre["status"]=="PASS_P2_POST_FREEZE_REFERENCE_PREFLIGHT" and pre["contract_sha256"]==args.contract_sha256 and pre["rank_freeze_sha256"]==c["pins"][p.rpath(FREEZE)] and pre["reference_payload_reads"]==0,"PREFLIGHT_GATE")
 need(auth["status"]=="AUTHORIZED_P2_LOCAL_ABLATION_REFERENCE_EVALUATION" and auth["user_authorized"] is True and auth["single_use"] is True and auth["contract_sha256"]==args.contract_sha256 and auth["preflight_sha256"]==args.preflight_sha256 and auth["rank_freeze_sha256"]==pre["rank_freeze_sha256"] and auth["external_transfer_authorized"] is False and auth["publication_authorized"] is False and auth["mapping_release"]==0,"NEW_AUTHORIZATION_GATE")
 consumed=p.save(OUT/"AuthorizationConsumed.json",{"status":"CONSUMED_P2_LOCAL_ONLY","authorization_sha256":args.authorization_sha256,"contract_sha256":args.contract_sha256})
 st["phase"]=True
 refs,unused,supported,nonrelated=p.load_references(old,co,qix,budget,o,e,by)
 hist=p.jp(c,B1/"evaluation/AggregateEvaluation.json")
 hi={(x["cohort"],x["report"],x["domain"],x["arm"],x["k"]):x for x in hist["metrics"] if x["model"]=="SOL"}
 cases={**co,"ALL":sorted(qix)};rows=[];metrics=[];pairs=[];conditional=[];decisions=[];old_checks=0
 for cohort,cs in cases.items():
  modes=["RAW_PRIMARY","RAW_NONRELATED"]+(["CONSERVATIVE_SECONDARY"] if cohort=="EXPOSED32" else [])
  for mode in modes:
   pos,neg,rev=p.selections(refs,cs,mode,supported,nonrelated)
   for domain,u,scopes in (("ORIGINAL",o,p.SCOPES[:3]),("EXTENSION",e,p.SCOPES[3:])):
    eligible={i for i in cs if pos[i]&u};hits={};negsets={}
    for arm in pl["arms"]:
     for k in p.KS:
      rr=[];nn={}
      for i in cs:
       ca=p.rank_candidates(ranks,i,scopes,arm,k);z=p.row_metrics(ca,pos[i]&u,neg[i]&u,rev[i]);nn[i]=ca&neg[i]&u
       x={"cohort":cohort,"report":mode,"domain":domain,"arm":arm,"k":k,"review_id":i,**z};rr.append(x)
       if cohort!="ALL":rows.append(x)
      hits[arm,k]={x["review_id"] for x in rr if x["hit"]};negsets[arm,k]=nn
      agg=p.aggregate(rr);metrics.append({"cohort":cohort,"report":mode,"domain":domain,"arm":arm,"k":k,**agg})
      if arm in ("A_L01_FIXED","A_L11_FIXED","C_W50_K60"):
       baseline="L01" if arm=="A_L01_FIXED" else "L11"
       need(all(hi[cohort,mode,domain,baseline,k][j]==v for j,v in agg.items()),"B1_BASELINE_METRIC_DRIFT");old_checks+=1
     need(all(hits[arm,x]<=hits[arm,y] for x,y in zip(p.KS,p.KS[1:])),"MONOTONIC")
    for ta,cb,label in pl["contrasts"]:
     trip=[]
     for k in p.KS:
      d={"cohort":cohort,"report":mode,"domain":domain,"treatment":ta,"control":cb,"contrast":label,"k":k,"workflow_cases":len(cs),**p.pair(hits[ta,k],hits[cb,k],eligible),**negative_pair(negsets[ta,k],negsets[cb,k])}
      pairs.append(d)
      if k in (1,3,12):trip.append(d)
      ch=label[2] if label in ("B_S_MARGINAL","B_C_MARGINAL","B_R_MARGINAL") else None
      if ch or label=="B_FULL_vs_I":
       ss={i for i in cs if (six[i]["views"][ch] is not None if ch else any(six[i]["views"][q] is not None for q in "SCR"))}
       conditional.append({"cohort":cohort,"report":mode,"domain":domain,"treatment":ta,"control":cb,"contrast":label,"k":k,"channel_present_workflow_cases":len(ss),**p.pair(hits[ta,k]&ss,hits[cb,k]&ss,eligible&ss),**negative_pair({i:negsets[ta,k][i] for i in ss},{i:negsets[cb,k][i] for i in ss})})
     if mode=="RAW_PRIMARY" and domain=="ORIGINAL":decisions.append({"cohort":cohort,"treatment":ta,"control":cb,"contrast":label,"verdict":verdict(trip),"no_parameter_selection":True})
 need(old_checks==210 and len(metrics)==1330 and len(rows)==25460 and len(pairs)==1470 and len(conditional)==910 and len(decisions)==63,"RESULT_CLOSURE")
 need(st["denied"]==0,"IO_DENIED")
 # Reference-negative deltas cover all cases, even if no supported positive.
 z={"status":"PASS_P2_LOCAL_ORTHOGONAL_DEVELOPMENT_EVALUATION","metrics":metrics,"paired":pairs,"B_channel_present_pairs":conditional,"multi_depth_verdicts":decisions,"reference_definition":"P4.4 RAW_PRIMARY ORIGINAL, top k per scope then union; positive-reference denominator; all workflow cases retained","negative_delta_denominator":"all workflow cases","scientific_precision_recall":"NOT_ESTIMABLE","scientific_reference_qualified":False,"no_parameter_selection":True,"mapping_release":0}
 ah=p.save(OUT/"AggregateEvaluation.json",z);ph=p.save(OUT/"PrivateCaseEvaluation.jsonl",b"".join(p.canonical(x) for x in rows))
 rec={"status":z["status"],"contract_sha256":args.contract_sha256,"preflight_sha256":args.preflight_sha256,"authorization_sha256":args.authorization_sha256,"authorization_consumed_sha256":consumed,"rank_freeze_sha256":pre["rank_freeze_sha256"],"aggregate_sha256":ah,"private_case_sha256":ph,"metrics":len(metrics),"pairs":len(pairs),"conditional_pairs":len(conditional),"case_rows":len(rows),"baseline_metrics_reconciled":old_checks,"reference_payload_paths_read":len(st["opens"]),"new_llm_calls":0,"new_embedding_calls":0,"historical_scorer_rerun":False,"scientific_reference_qualified":False,"mapping_release":0}
 print(json.dumps({**rec,"receipt_sha256":p.save(OUT/"EvaluationReceipt.json",rec)}))
if __name__=="__main__":main()
