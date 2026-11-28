#!/usr/bin/env python3
"""Post-freeze local developmental reference evaluation for A2.8-P4.4.
All private references and rank records stay on node01. No model inference,
historical score rerun, parameter search, mapping release or publication.
"""
from pathlib import Path
import sys,os,json,hashlib,collections,ast,argparse,socket,datetime
ROOT=Path.cwd().resolve()
B=ROOT/"runs/B2/U3-B/C2/R2/P2/A2";R2=B.parent.parent
PREF=B/"p4_evaluation_preflight_001";OUT=B/"p4_reference_evaluation_001"
CT=ROOT/"configs/udf/u3r2p2a2/A28P4ReferenceEvaluation_v0.1.json"
ARMS=("C0","D0","L00","L01","L10","L11")
SCOPES=("FoodOn","FDC_SR_Legacy","FNDDS","FOODON_EXTENSION")
KS=(1,3,5,12,"POOL")
PAIRS=(("L00","D0","H1"),("L10","L00","H2a"),("L11","L01","H2b"),("L01","L00","H3a"),("L11","L10","H3b"),("D0","C0","D0_vs_C0_descriptive"),("L10","C0","L10_vs_C0_descriptive"),("L11","C0","L11_vs_C0_descriptive"))
def need(x,msg):
 if not x:raise ValueError(msg)
def canonical(x):return (json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def safe(p):
 p=Path(p);need(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(ROOT),"PIN_PATH");return p
def pin(p,h):
 b=safe(p).read_bytes();need(sha(b)==h,"PIN_DRIFT");return b
def read(p,h):return json.loads(pin(p,h))
def lines(p,h):return [json.loads(x) for x in pin(p,h).splitlines() if x.strip()]
def save(p,x):
 b=x if isinstance(x,bytes) else canonical(x);fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 with os.fdopen(fd,"wb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 return sha(b)
def rpath(p):return str(Path(p).relative_to(ROOT))
def pinned(c,p):return pin(p,c["pins"][rpath(p)])
def jp(c,p):return json.loads(pinned(c,p))
def fence(c,mode):
 protected={ROOT/p for p in c["reference_payload_paths"]}
 allow={ROOT/p for p in c["pins"]}|{CT,Path(__file__).resolve(),PREF/"PreflightReceipt.json",PREF/"EvaluationAuthorization.json"}
 if mode=="preflight":allow-=protected
 out=PREF if mode=="preflight" else OUT
 state={"denied":0,"reference_phase":False,"reference_payload_opens":collections.Counter()}
 def deny():state["denied"]+=1;raise PermissionError("P44_LOCAL_EVALUATION_IO_DENIED")
 def hook(event,args):
  if event in ("subprocess.Popen","os.system","os.exec","os.posix_spawn","socket.connect","socket.bind","socket.getaddrinfo"):deny()
  if event!="open" or isinstance(args[0],int):return
  p=Path(os.fsdecode(args[0])).resolve();m=args[1] or "";fl=args[2] or 0
  writing=any(x in m for x in "wax+") or fl&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND)
  if p.is_relative_to(ROOT):
   if writing:
    if p.is_relative_to(out):return
   elif p in allow or p.is_relative_to(out):
    if p in protected:
     if not state["reference_phase"]:deny()
     state["reference_payload_opens"][rpath(p)]+=1
    return
   deny()
  elif writing:deny()
  elif not any(p.is_relative_to(Path(x)) for x in ("/usr","/lib","/lib64","/etc","/proc","/sys","/dev")):deny()
 sys.addaudithook(hook);return state
def predicates(c):
 p=ROOT/"src/u3r2p2a2/a28_evaluate.py"
 source=pinned(c,p).decode();tree=ast.parse(source)
 defs=[x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name in ("supported","nonrelated")]
 need({x.name for x in defs}=={"supported","nonrelated"},"HISTORICAL_REFERENCE_PREDICATES")
 ns={};exec(compile(ast.Module(body=defs,type_ignores=[]),str(p),"exec"),ns)
 return ns["supported"],ns["nonrelated"]
def idx(rows,arms,cases,budget,by):
 d={}
 for r in rows:
  i,s,a=r["review_id"],r["scope"],r["arm"]
  need((i,s,a) not in d and i in cases and s in SCOPES and a in arms,"RANK_KEY")
  t=list(map(tuple,r["targets"]));need(r["pool_budget"]==budget[i,s] and len(t)==len(set(t))<=budget[i,s] and set(t)<=by[s],"RANK_SCOPE_CAP")
  d[i,s,a]=t
 need(set(d)=={(i,s,a) for i in cases for s in SCOPES for a in arms},"RANK_CLOSURE")
 return d
def load_rank_phase(c):
 pc=jp(c,ROOT/"configs/udf/u3r2p2a2/A28P4LLMExperiment_v0.1.json")
 need(pc["arms"]==list(ARMS) and pc["contrasts"]==["L00-D0","L10-L00","L11-L01","L01-L00","L11-L10","(L11-L10)-(L01-L00)"] and pc["cohorts"]=={"EXPOSED19":19,"EXPOSED32":32},"P4_SCIENTIFIC_CONTRACT")
 f=jp(c,B/"p4_retrieval_runtime_001/A28P43FinalVerificationReceipt.json")
 r=jp(c,B/"p4_candidate_retrieval_001/freeze/CandidateFreezeReceipt.json")
 need(f["status"]=="PASS_COMPLETE_SIX_ARM_CANDIDATE_RETRIEVAL_AND_IMMUTABLE_RANK_FREEZE" and f["rank_groups"]==1224 and f["p4_4_scoring_executed"] is False,"FINAL_RETRIEVAL_GATE")
 need(r["status"]=="PASS_SIX_ARM_IMMUTABLE_RANK_FREEZE" and r["reference_outputs_read"]==r["historical_rank_outputs_read"]==r["mapping_release"]==r["application_io_denials"]==0 and r["p4_4_scoring_executed"] is False,"RANK_GATE")
 rp=B/"p4_candidate_retrieval_001/freeze/PrivateRanks.jsonl"
 need(r["rank_sha256"]==c["pins"][rpath(rp)] and f["bindings"]["rank_file"]["sha256"]==r["rank_sha256"] and f["bindings"]["candidate_freeze_receipt"]["sha256"]==c["pins"][rpath(B/"p4_candidate_retrieval_001/freeze/CandidateFreezeReceipt.json")],"RANK_BINDING")
 p42=jp(c,B/"p4_remote_real_preflight_001/A28P42FinalVerificationReceipt.json")
 need(p42["status"]=="PASS_COMPLETE_SOURCE_ONLY_GENERATION_AND_HYPOTHESIS_FREEZE" and p42["model_generation_calls"]==51 and p42["reference_outputs_read"]==p42["target_inputs_read"]==0,"P42_GATE")
 q=jp(c,B/"query_reconstruction_001/PrivateQueryViews51.json")
 g=jp(c,B/"p4_query_hypothesis_freeze_001/PrivateLLMChannelViews51.json")
 qix={x["review_id"]:x for x in q["queries"]};gix={x["review_id"]:x for x in g["rows"]}
 need(len(qix)==len(gix)==len(q["queries"])==len(g["rows"])==51 and set(qix)==set(gix),"CASE_SET")
 co={k:sorted(i for i,x in qix.items() if x["cohort"]==k) for k in pc["cohorts"]}
 need({k:len(v) for k,v in co.items()}==pc["cohorts"],"CASE_COHORT")
 budget={(x["review_id"],x["scope"]):x["pool_budget"] for x in q["budgets"]}
 need(len(budget)==204 and budget=={(x["review_id"],x["scope"]):x["pool_budget"] for x in g["budgets"]},"BUDGET_BINDING")
 for i in qix:
  a=qix[i];b=gix[i]
  need(a["source_ref"]==b["source_ref"] and a["artifact_sha256"]==b["source_artifact_sha256"] and a["cohort"]==b["cohort"] and a["q0"]==[b["views"]["O0"],b["views"]["O1"]],"SOURCE_QUERY_BINDING")
 u=jp(c,R2/"real_001/controller_private/FrozenTargetUniverse.json")
 o=set(map(tuple,u["original"]));e=set(map(tuple,u["extension"]));need(len(o)==28845 and len(e)==1174 and not o&e,"UNIVERSE")
 by={s:{x for x in o if x[0]==s} for s in SCOPES[:3]};by[SCOPES[3]]=e
 ranks=idx(lines(rp,r["rank_sha256"]),ARMS,qix,budget,by)
 need(len(ranks)==1224 and sum(len(x) for x in ranks.values())==23702,"RANK_COUNT")
 need(sum(x["view_stats"]["identity_abstain"] for x in gix.values())==20,"ABSTENTION_COUNT")
 for (i,s,a),v in ranks.items():
  if gix[i]["view_stats"]["identity_abstain"]:
   need(bool(v)==(a not in ("L00","L01")),"ABSTENTION_RANK_CONTRACT")
 return co,qix,gix,budget,o,e,by,ranks
def load_references(c,co,qix,budget,o,e,by):
 ir=jp(c,B/"comparison_import_001/ImportReceipt.json")
 need(ir["owner_managed_use_attestation"] and not ir["independent_documentary_verification"] and ir["cases"]==32 and ir["mapping_release"]==0,"OWNER_REFERENCE_SCOPE")
 historical_score=jp(c,B/"comparison_score_001/ScoringReceipt.json")
 need(historical_score["status"]=="PASS_LOCAL_DEVELOPMENT_COMPARISON" and not historical_score["external_transfer_authorized"] and not historical_score["publication_authorized"] and not historical_score["scientific_reference_qualified"],"HISTORICAL_SCOPE")
 bp=B/"comparison_import_001/PrivateComparisonInputBundle.json"
 need(ir["private_bundle_sha256"]==c["pins"][rpath(bp)],"BUNDLE_BINDING")
 bundle=jp(c,bp);need(set(bundle["expected_ids"])==set(co["EXPOSED32"]) and not bundle["comparison_executed"] and not bundle["mapping_release"],"BUNDLE_SCOPE")
 need(set(map(tuple,bundle["original"]))==o and set(map(tuple,bundle["extension"]))==e,"BUNDLE_UNIVERSE")
 need({(x["review_id"],x["scope"]):x["pool_budget"] for x in bundle["trusted_budgets"]}=={k:v for k,v in budget.items() if k[0] in set(co["EXPOSED32"])},"BUNDLE_BUDGET")
 p1=R2/"P1/real_001";f=jp(c,p1/"P1FreezeReceipt.json")
 ref=R2/"Reference44_Gemini_001";cr=jp(c,ref/"CriticFreezeReceipt.json")
 need(f["critic_receipt_sha256"]==c["pins"][rpath(ref/"CriticFreezeReceipt.json")] and cr["status"]=="REVIEW_FROZEN" and cr["completed_cases"]==44 and not cr["scientific_reference_qualified"],"REF19_GATE")
 p=ref/"ReviewRecords.jsonl";need(cr["output_file_hashes"]["ReviewRecords.jsonl"]==c["pins"][rpath(p)],"REF19_HASH")
 rr=lines(p,c["pins"][rpath(p)]);need(len(rr)==44 and len({x["review_id"] for x in rr})==44,"REF44_CLOSURE")
 r19={x["review_id"]:x for x in rr if x["review_id"] in set(co["EXPOSED19"])}
 r32={x["review_id"]:x for x in bundle["references"]};need(set(r19)==set(co["EXPOSED19"]) and set(r32)==set(co["EXPOSED32"]) and len(bundle["references"])==32,"REF_CLOSURE")
 refs={**r19,**r32}
 for i,r in refs.items():need(r["source_ref"]==qix[i]["source_ref"] and r["scientific_reference_qualified"] is False,"REFERENCE_SOURCE_BINDING")
 gp=p1/"private/ReferenceGapAttribution.jsonl";need(f["output_file_hashes"]["private/ReferenceGapAttribution.jsonl"]==c["pins"][rpath(gp)],"GAP_HASH")
 gap=lines(gp,c["pins"][rpath(gp)])
 supported,nonrelated=predicates(c)
 gset={(x["review_id"],tuple(x["target_key"])) for x in gap if x["review_id"] in set(co["EXPOSED19"]) and x["domain"]=="ORIGINAL"}
 pset={(i,tuple(x["target_key"])) for i in r19 for x in refs[i]["independent_candidates"] if supported(x) and tuple(x["target_key"]) in o}
 need(gset==pset and len(pset)==43,"DEV19_POSITIVE_EDGE_RECONCILIATION")
 # Historical H0 is a descriptive rank bridge ONLY, never a new treatment arm.
 hr=jp(c,R2/"P2/A1/retrieval_replay_001/RetrievalReplayReceipt.json")
 hp=R2/"P2/A1/retrieval_replay_001/Ranks.jsonl"
 need(hr["output_sha256"]["Ranks.jsonl"]==c["pins"][rpath(hp)],"H0_HASH")
 hist=lines(hp,c["pins"][rpath(hp)])
 h0=idx([{**x,"arm":"H0"} for x in hist+bundle["ranks"] if x["arm"]=="BASELINE_FUSION"],("H0",),qix,budget,by)
 bridge={}
 for k,cs in co.items():
  inter=union=ident=sets=0
  # P4 C0 vs historical H0 will be filled by caller.
  bridge[k]={"groups":len(cs)*4}
 return refs,h0,supported,nonrelated
def selections(refs,cs,mode,supported,nonrelated):
 pos={};neg={};reviewed={}
 for i in cs:
  r=refs[i];p0={tuple(x["target_key"]) for x in r["independent_candidates"]};n0={tuple(x["target_key"]) for x in r["hard_negatives"]}
  need(len(p0)==len(r["independent_candidates"]) and len(n0)==len(r["hard_negatives"]) and not p0&n0,"REFERENCE_SET")
  pos[i]={tuple(x["target_key"]) for x in r["independent_candidates"] if (supported(x) if mode=="RAW_PRIMARY" else nonrelated(x))}
  neg[i]={tuple(x["target_key"]) for x in r["hard_negatives"] if not(mode=="CONSERVATIVE_SECONDARY" and x["conflict_type"] in ("TARGET_SPECIFIC_CONDITION","UNRESOLVED_OTHER"))}
  reviewed[i]=p0|n0
 return pos,neg,reviewed
def rank_candidates(ranks,i,scopes,a,k):
 return {t for s in scopes for t in (ranks[i,s,a] if k=="POOL" else ranks[i,s,a][:k])}
def row_metrics(cand,p,n,rev):
 need(not p&n and (p|n)<=rev,"REF_PARTITION")
 z={"has_reference":bool(p),"hit":bool(cand&p),"reference_edges":len(p),"reference_hits":len(cand&p),"negative_overlap":len(cand&n),"candidate_edges":len(cand),"unreviewed_edges":len(cand-rev),"reviewed_neither":len((cand&rev)-p-n),"has_candidates":bool(cand)}
 need(z["candidate_edges"]==sum(z[t] for t in ("reference_hits","negative_overlap","unreviewed_edges","reviewed_neither")),"METRIC_CLOSURE")
 return z
def ratio(a,b):return a/b if b else None
def aggregate(rs):
 return {"cases":len(rs),"reference_cases":sum(x["has_reference"] for x in rs),"reference_edges":sum(x["reference_edges"] for x in rs),"hit_cases":sum(x["hit"] for x in rs),"reference_hit_fraction":ratio(sum(x["hit"] for x in rs),sum(x["has_reference"] for x in rs)),"all_case_observed_hit_fraction":ratio(sum(x["hit"] for x in rs),len(rs)),"cases_with_candidates":sum(x["has_candidates"] for x in rs),"candidate_edges":sum(x["candidate_edges"] for x in rs),"reference_edges_hit":sum(x["reference_hits"] for x in rs),"negative_overlap":sum(x["negative_overlap"] for x in rs),"unreviewed_edges":sum(x["unreviewed_edges"] for x in rs),"reviewed_neither":sum(x["reviewed_neither"] for x in rs),"reference_edge_hit_fraction":ratio(sum(x["reference_hits"] for x in rs),sum(x["reference_edges"] for x in rs))}
def pair(x,y,den):
 need(x<=den and y<=den,"PAIR_DEN")
 n=len(den);g=len(x-y);l=len(y-x)
 return {"denominator":n,"both":len(x&y),"gain":g,"loss":l,"neither":len(den-(x|y)),"delta_cases":g-l,"delta_pp":100*(g-l)/n if n else None}
def interaction(h,den):
 vals=collections.Counter((int(i in h["L11"])-int(i in h["L10"]))-(int(i in h["L01"])-int(i in h["L00"])) for i in den)
 v=sum(k*n for k,n in vals.items());return {"denominator":len(den),"delta_cases":v,"delta_pp":100*v/len(den) if den else None,"case_delta_histogram":{str(k):vals[k] for k in range(-2,3)}}
def main():
 ap=argparse.ArgumentParser();ap.add_argument("mode",choices=["preflight","evaluate"]);ap.add_argument("--contract-sha256",required=True);ap.add_argument("--preflight-sha256");ap.add_argument("--authorization-sha256");args=ap.parse_args()
 need(socket.gethostname()=="node01" and str(ROOT)=="/data/home/zcd/projects/NutriFoundation" and os.environ.get("CUDA_VISIBLE_DEVICES")=="","HOST_CPU_ONLY")
 c=read(CT,args.contract_sha256);need(c["runner_sha256"]==sha(Path(__file__).read_bytes()) and c["status"]=="FROZEN_P44_POST_RANK_EVALUATION_ONLY","RUNNER_CONTRACT")
 state=fence(c,args.mode)
 # Read frozen rank/queries/targets first. Reference files cannot be read
 # during preflight or before the new evaluation authorization is consumed.
 co,qix,gix,budget,o,e,by,ranks=load_rank_phase(c)
 for p,h in c["pins"].items():
  if p not in c["reference_payload_paths"]:pin(ROOT/p,h)
 if args.mode=="preflight":
  need(not PREF.exists() and not OUT.exists(),"OUTPUT_EXISTS")
  need(not state["reference_payload_opens"] and state["denied"]==0,"REFERENCE_BEFORE_GATE")
  PREF.mkdir(mode=0o700)
  r={"status":"PASS_P44_FROZEN_RANK_AND_EVALUATION_PLAN_PREFLIGHT","contract_sha256":args.contract_sha256,"rank_groups":1224,"cases":51,"cohorts":{k:len(v) for k,v in co.items()},"candidate_edges":23702,"reference_payload_opens":0,"application_io_denials":0,"model_inference_calls":0,"historical_scoring_rerun":False,"mapping_release":0}
  print(json.dumps({**r,"receipt_sha256":save(PREF/"PreflightReceipt.json",r)}),flush=True);return
 need(not OUT.exists(),"EVALUATION_ALREADY_STARTED")
 pr=read(PREF/"PreflightReceipt.json",args.preflight_sha256)
 auth=read(PREF/"EvaluationAuthorization.json",args.authorization_sha256)
 need(pr["status"]=="PASS_P44_FROZEN_RANK_AND_EVALUATION_PLAN_PREFLIGHT" and pr["contract_sha256"]==args.contract_sha256 and pr["reference_payload_opens"]==0,"PREFLIGHT_GATE")
 need(auth["status"]=="PI_AUTHORIZED_NEW_P44_LOCAL_DEVELOPMENT_EVALUATION" and auth["contract_sha256"]==args.contract_sha256 and auth["preflight_sha256"]==args.preflight_sha256 and auth["scope"]=="P4.4_ONLY" and auth["new_reference_evaluation"] and not auth["historical_authorization_reused"] and not auth["external_transfer_authorized"] and not auth["publication_authorized"] and not auth["mapping_release_authorized"],"AUTHORIZATION_GATE")
 OUT.mkdir(mode=0o700)
 ah=save(OUT/"AuthorizationConsumed.json",{"authorization_sha256":args.authorization_sha256,"contract_sha256":args.contract_sha256,"preflight_sha256":args.preflight_sha256,"scope":"P4.4_ONLY","historical_grants_reused":False,"recorded_utc":datetime.datetime.now(datetime.timezone.utc).isoformat()})
 state["reference_phase"]=True
 refs,h0,supported,nonrelated=load_references(c,co,qix,budget,o,e,by)
 # All new-arm outcomes are computed from frozen new ranks. H0/P3 bridge
 # is descriptive and no historical evaluator or historical score is rerun.
 rows=[];metrics=[];pairs=[];interactions=[];subgroups=[];scope_metrics=[];bridge={}
 allarms=ARMS+("H0",)
 bothr={**ranks,**h0}
 for cohort,cs in co.items():
  z=collections.Counter()
  for i in cs:
   for s in SCOPES:
    a=h0[i,s,"H0"];b=ranks[i,s,"C0"]
    z["groups"]+=1;z["identical_sequences"]+=a==b;z["identical_candidate_sets"]+=set(a)==set(b);z["intersections"]+=len(set(a)&set(b));z["unions"]+=len(set(a)|set(b))
  bridge[cohort]={**dict(z),"micro_candidate_jaccard":ratio(z["intersections"],z["unions"])}
  modes=["RAW_PRIMARY","RAW_NONRELATED"]+(["CONSERVATIVE_SECONDARY"] if cohort=="EXPOSED32" else [])
  for mode in modes:
   pos,neg,rev=selections(refs,cs,mode,supported,nonrelated)
   for domain,univ,scopes in (("ORIGINAL",o,SCOPES[:3]),("EXTENSION",e,SCOPES[3:])):
    den={i for i in cs if pos[i]&univ};hits={}
    for a in allarms:
     for k in KS:
      subset=[]
      for i in cs:
       z=row_metrics(rank_candidates(bothr,i,scopes,a,k),pos[i]&univ,neg[i]&univ,rev[i])
       x={"cohort":cohort,"report":mode,"domain":domain,"arm":a,"k":k,"review_id":i,"generation_abstain":gix[i]["view_stats"]["identity_abstain"],**z}
       subset.append(x);rows.append(x)
      hits[a,k]={x["review_id"] for x in subset if x["hit"]}
      metrics.append({"cohort":cohort,"report":mode,"domain":domain,"arm":a,"k":k,**aggregate(subset)})
     need(all(hits[a,x]<=hits[a,y] for x,y in zip(KS,KS[1:])),"MONOTONIC")
    for k in (12,"POOL"):
     hh={a:hits[a,k] for a in ARMS}
     for a,b,name in PAIRS:
      pairs.append({"cohort":cohort,"report":mode,"domain":domain,"k":k,"contrast":name,"treatment":a,"control":b,**pair(hh[a],hh[b],den)})
     interactions.append({"cohort":cohort,"report":mode,"domain":domain,"k":k,"contrast":"(L11-L10)-(L01-L00)",**interaction(hh,den)})
   # Separate scope-specific primary top12 counts are descriptive.
   if mode=="RAW_PRIMARY":
    for scope in SCOPES:
     for a in allarms:
      rs=[row_metrics(set(bothr[i,scope,a][:12]),pos[i]&by[scope],neg[i]&by[scope],rev[i]) for i in cs]
      scope_metrics.append({"cohort":cohort,"scope":scope,"arm":a,"k":12,**aggregate(rs)})
 # Prespecified intention-to-treat is the main result, including abstentions;
 # condition on generation status only as an explicitly descriptive diagnostic.
 for cohort,cs in co.items():
  for abstain in (False,True):
   for a in ARMS:
    rr=[x for x in rows if x["cohort"]==cohort and x["report"]=="RAW_PRIMARY" and x["domain"]=="ORIGINAL" and x["k"]==12 and x["arm"]==a and x["generation_abstain"]==abstain]
    subgroups.append({"cohort":cohort,"generation_abstain":abstain,"arm":a,**aggregate(rr)})
 # Exact denominator and H0 reconciliation to the already sealed P3 aggregate.
 old=jp(c,B/"candidate_recovery_evaluation_001/AggregateComparison.json")
 oldix={(x["cohort"],x["report"],x["domain"],x["arm"],x["k"]):x for x in old["metrics"]}
 need(len(oldix)==250,"P3_AGGREGATE_CLOSURE")
 for x in metrics:
  if x["arm"]=="H0":
   prior=oldix[x["cohort"],x["report"],x["domain"],"H0",x["k"]]
   for k in ("cases","reference_cases","reference_edges","hit_cases","reference_hit_fraction","candidate_edges","reference_edges_hit","negative_overlap","unreviewed_edges","reviewed_neither","cases_with_candidates"):need(x[k]==prior[k],"H0_HISTORICAL_RECONCILIATION")
 historical=[]
 for cohort in co:
  for a in ("H0","G0","G1","G2","G3"):
   v=oldix[cohort,"RAW_PRIMARY","ORIGINAL",a,12]
   historical.append({k:v[k] for k in ("cohort","arm","cases","reference_cases","hit_cases","reference_edges_hit","negative_overlap","candidate_edges")})
 need(len(metrics)==350 and len(rows)==9380 and len(pairs)==160 and len(interactions)==20 and len(subgroups)==24 and len(scope_metrics)==56,"EVALUATION_OUTPUT_CLOSURE")
 need(state["denied"]==0 and set(state["reference_payload_opens"])==set(c["reference_payload_paths"]),"EVALUATION_SCOPE_CLOSURE")
 # Rehash sealed inputs after use, without reading any new unapproved file.
 for p,h in c["pins"].items():pin(ROOT/p,h)
 result={"version":"A2.8-P4.4-REFERENCE-EVALUATION-v0.1","status":"PASS_BOUNDED_P44_SIX_ARM_DEVELOPMENT_EVALUATION","primary_definition":"RAW_PRIMARY ORIGINAL Reference-Hit@12; top 12 within each original scope, union across three scopes; reference-positive case denominator, retain all cases in coverage","metrics":metrics,"paired":pairs,"interactions":interactions,"generation_status_subgroups":subgroups,"scope_primary_top12":scope_metrics,"historical_rank_bridge":bridge,"historical_p3_primary":historical,"scientific_precision_recall":"NOT_ESTIMABLE","scientific_reference_qualified":False,"new_confirmation_set":False,"mapping_release":0}
 rh=save(OUT/"AggregateEvaluation.json",result);ph=save(OUT/"PrivateCaseEvaluation.jsonl",b"".join(canonical(x) for x in rows))
 rc={"status":result["status"],"contract_sha256":args.contract_sha256,"authorization_sha256":args.authorization_sha256,"authorization_consumed_sha256":ah,"preflight_sha256":args.preflight_sha256,"candidate_freeze_sha256":c["pins"][rpath(B/"p4_candidate_retrieval_001/freeze/CandidateFreezeReceipt.json")],"aggregate_sha256":rh,"private_case_sha256":ph,"metric_rows":len(metrics),"case_rows":len(rows),"paired_rows":len(pairs),"interaction_rows":len(interactions),"subgroup_rows":len(subgroups),"scope_rows":len(scope_metrics),"h0_metric_rows_reconciled":50,"input_pins_verified":len(c["pins"]),"reference_payload_paths_read":len(state["reference_payload_opens"]),"application_io_denials":state["denied"],"new_embedding_calls":0,"new_llm_calls":0,"historical_scorer_rerun":False,"external_transfer_authorized":False,"publication_authorized":False,"scientific_reference_qualified":False,"mapping_release":0}
 h=save(OUT/"EvaluationReceipt.json",rc)
 print(json.dumps({**rc,"receipt_sha256":h,"primary":[x for x in metrics if x["report"]=="RAW_PRIMARY" and x["domain"]=="ORIGINAL" and x["k"]==12],"primary_pairs":[x for x in pairs if x["report"]=="RAW_PRIMARY" and x["domain"]=="ORIGINAL" and x["k"]==12],"primary_interactions":[x for x in interactions if x["report"]=="RAW_PRIMARY" and x["domain"]=="ORIGINAL" and x["k"]==12]},ensure_ascii=False),flush=True)
if __name__=="__main__":main()
