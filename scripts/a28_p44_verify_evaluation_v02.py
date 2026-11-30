#!/usr/bin/env python3
"""Independent arithmetic and membership verification of sealed P4.4 outputs.
No new model calls, no historical scorer replay, no raw records in stdout.
Owner-local audit only. Existing outputs must never be overwritten.
"""
import os,sys,json,hashlib,collections,itertools,math,socket,datetime
from pathlib import Path
ROOT=Path.cwd().resolve(); B=ROOT/"runs/B2/U3-B/C2/R2/P2/A2"; R2=B.parent.parent; OUT=B/"p4_reference_evaluation_001"; PREF=B/"p4_evaluation_preflight_001"
ARMS=("C0","D0","L00","L01","L10","L11","H0"); S=("FoodOn","FDC_SR_Legacy","FNDDS","FOODON_EXTENSION"); KS=(1,3,5,12,"POOL")
CT=ROOT/"configs/udf/u3r2p2a2/A28P4ReferenceEvaluation_v0.1.json"
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def need(ok,name):
 if not ok:raise ValueError(name)
def read(p,h):
 p=Path(p);need(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(ROOT),"PATH")
 raw=p.read_bytes();need(hashlib.sha256(raw).hexdigest()==h,"HASH");return raw
def j(p,h):return json.loads(read(p,h))
def lines(p,h):return [json.loads(x) for x in read(p,h).splitlines() if x.strip()]
def put(p,x):
 raw=(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 return hashlib.sha256(raw).hexdigest()
def eqfrac(num,den,value):
 need(value is None if den==0 else value is not None and math.isclose(value,num/den,rel_tol=1e-13,abs_tol=1e-13),"FRACTION")
def main():
 need(socket.gethostname()=="node01" and str(ROOT)=="/data/home/zcd/projects/NutriFoundation" and os.environ.get("CUDA_VISIBLE_DEVICES")=="","NODE_CPU_ONLY")
 p=OUT/"EvaluationReceipt.json";r=j(p,"366f14aff487dca82598972c365aa1d437c8a2c2a6920abd6dfe1f50204abfa7")
 need(r["status"]=="PASS_BOUNDED_P44_SIX_ARM_DEVELOPMENT_EVALUATION" and r["contract_sha256"]=="79aafbd4b153b328142d4f2d982317b4991bffaa0abc60b97e90760743bd7739","EVAL_RECEIPT")
 c=j(CT,r["contract_sha256"])
 auth=j(PREF/"EvaluationAuthorization.json",r["authorization_sha256"]);consumed=j(OUT/"AuthorizationConsumed.json",r["authorization_consumed_sha256"])
 need(auth["scope"]=="P4.4_ONLY" and not auth["external_transfer_authorized"] and not auth["publication_authorized"] and consumed["authorization_sha256"]==r["authorization_sha256"],"AUTH_SCOPE")
 allowed={ROOT/x for x in c["pins"]}|{CT,p,OUT/"AggregateEvaluation.json",OUT/"PrivateCaseEvaluation.jsonl",OUT/"AuthorizationConsumed.json",PREF/"EvaluationAuthorization.json",PREF/"PreflightReceipt.json",Path(__file__).resolve()}
 state={"denied":0}
 dest=OUT/"IndependentVerificationReceipt.json"
 need(not dest.exists(),"RECEIPT_EXISTS")
 def deny():state["denied"]+=1;raise PermissionError("VERIFY_IO_DENIED")
 def hook(event,args):
  if event in ("subprocess.Popen","os.system","os.exec","os.posix_spawn","socket.connect","socket.bind","socket.getaddrinfo"):deny()
  if event!="open" or isinstance(args[0],int):return
  q=Path(os.fsdecode(args[0])).resolve();mode=args[1] or "";flags=args[2] or 0
  w=any(x in mode for x in "wax+") or flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND)
  if q.is_relative_to(ROOT):
   if w and q==dest:return
   if not w and q in allowed:return
   deny()
  elif w:deny()
  elif not any(q.is_relative_to(Path(x)) for x in ("/usr","/lib","/lib64","/etc","/proc","/sys","/dev")):deny()
 sys.addaudithook(hook)
 for x,h in c["pins"].items():read(ROOT/x,h)
 def jp(q):return j(q,c["pins"][str(q.relative_to(ROOT))])
 def lp(q):return lines(q,c["pins"][str(q.relative_to(ROOT))])
 a=j(OUT/"AggregateEvaluation.json",r["aggregate_sha256"])
 cr=lines(OUT/"PrivateCaseEvaluation.jsonl",r["private_case_sha256"])
 need(len(cr)==9380 and len(a["metrics"])==350 and len(a["paired"])==160 and len(a["interactions"])==20 and len(a["generation_status_subgroups"])==24 and len(a["scope_primary_top12"])==56,"ROW_COUNTS")
 q=jp(B/"query_reconstruction_001/PrivateQueryViews51.json"); g=jp(B/"p4_query_hypothesis_freeze_001/PrivateLLMChannelViews51.json")
 qix={x["review_id"]:x for x in q["queries"]};co={k:{i for i,x in qix.items() if x["cohort"]==k} for k in ("EXPOSED19","EXPOSED32")}; gix={x["review_id"]:x["view_stats"]["identity_abstain"] for x in g["rows"]}
 need(set(qix)==set(gix) and len(qix)==51 and len(co["EXPOSED19"])==19 and len(co["EXPOSED32"])==32,"COHORT")
 u=jp(R2/"real_001/controller_private/FrozenTargetUniverse.json")
 o={tuple(x) for x in u["original"]};e={tuple(x) for x in u["extension"]}
 rank=lp(B/"p4_candidate_retrieval_001/freeze/PrivateRanks.jsonl")
 bu=jp(B/"comparison_import_001/PrivateComparisonInputBundle.json")
 hr=lp(R2/"P2/A1/retrieval_replay_001/Ranks.jsonl")
 rank += [{**x,"arm":"H0"} for x in hr+bu["ranks"] if x["arm"]=="BASELINE_FUSION"]
 ri={(x["review_id"],x["scope"],x["arm"]):tuple(tuple(t) for t in x["targets"]) for x in rank}
 need(len(ri)==len(rank)==51*4*7,"RANKS")
 old=lp(R2/"Reference44_Gemini_001/ReviewRecords.jsonl")
 refs={x["review_id"]:x for x in old if x["review_id"] in co["EXPOSED19"]};refs.update({x["review_id"]:x for x in bu["references"]})
 need(set(refs)==set(qix),"REFERENCE_CASE_SET")
 # Separately implement the frozen predicate, rather than importing evaluator.
 rel={"EXACT","CLOSE","BROADER_TARGET","NARROWER_TARGET","RELATED","CONDITIONAL"}
 rp={}
 for i in qix:
  rr=refs[i];need(rr["source_ref"]==qix[i]["source_ref"] and not rr["scientific_reference_qualified"],"SOURCE_BIND")
  for mode in ("RAW_PRIMARY","RAW_NONRELATED","CONSERVATIVE_SECONDARY"):
   p=set();n=set();reviewed=set()
   for x in rr["independent_candidates"]:
    t=tuple(x["target_key"]);reviewed.add(t)
    if x["relation"] not in rel or x["applicability"]=="UNRESOLVED":continue
    if mode!="RAW_PRIMARY" and (x["relation"]=="RELATED" or x["applicability"]=="RELATED_ONLY"):continue
    p.add(t)
   for x in rr["hard_negatives"]:
    t=tuple(x["target_key"]);reviewed.add(t)
    if mode=="CONSERVATIVE_SECONDARY" and x["conflict_type"] in ("TARGET_SPECIFIC_CONDITION","UNRESOLVED_OTHER"):continue
    n.add(t)
   need(not p&n,"REF_OVERLAP");rp[i,mode]=(p,n,reviewed)
 def expected(i,mode,domain,arm,k,scope=None):
  universe=(o if domain=="ORIGINAL" else e)
  if scope is not None:
   sc=(scope,);universe=e if scope==S[-1] else {t for t in o if t[0]==scope}
  else:sc=S[:3] if domain=="ORIGINAL" else S[3:]
  cand=set(itertools.chain.from_iterable(ri[i,s,arm] if k=="POOL" else ri[i,s,arm][:k] for s in sc))
  p,n,rv=rp[i,mode];p=p&universe;n=n&universe
  h=cand&p
  return {"has_reference":bool(p),"hit":bool(h),"reference_edges":len(p),"reference_hits":len(h),"negative_overlap":len(cand&n),"candidate_edges":len(cand),"unreviewed_edges":len(cand-rv),"reviewed_neither":len(cand&rv)-len(h)-len(cand&n),"has_candidates":bool(cand)}
 def groupkey(x):return (x["cohort"],x["report"],x["domain"],x["arm"],x["k"])
 grp=collections.defaultdict(list);seen=set()
 for x in cr:
  k=groupkey(x);i=x["review_id"];need(i in co[x["cohort"]] and x["generation_abstain"]==gix[i],"ROW_CASE")
  need((*k,i) not in seen,"DUP_ROW");seen.add((*k,i))
  exp=expected(i,x["report"],x["domain"],x["arm"],x["k"])
  need(all(x[k]==v for k,v in exp.items()),"INDEPENDENT_CASE_MEMBERSHIP")
  grp[k].append(x)
 need(len(grp)==350,"GROUP_CLOSURE")
 metric_fields={"cases":None,"reference_cases":"has_reference","reference_edges":"reference_edges","hit_cases":"hit","cases_with_candidates":"has_candidates","candidate_edges":"candidate_edges","reference_edges_hit":"reference_hits","negative_overlap":"negative_overlap","unreviewed_edges":"unreviewed_edges","reviewed_neither":"reviewed_neither"}
 def check_aggregate(x,rows):
  for a1,b1 in metric_fields.items():need(x[a1]==(len(rows) if b1 is None else sum(y[b1] for y in rows)),"AGGREGATE")
  eqfrac(x["hit_cases"],x["reference_cases"],x["reference_hit_fraction"]);eqfrac(x["hit_cases"],x["cases"],x["all_case_observed_hit_fraction"]);eqfrac(x["reference_edges_hit"],x["reference_edges"],x["reference_edge_hit_fraction"])
  need(x["candidate_edges"]==x["reference_edges_hit"]+x["negative_overlap"]+x["unreviewed_edges"]+x["reviewed_neither"],"PARTITION")
 mi={groupkey(x):x for x in a["metrics"]};need(len(mi)==350 and set(mi)==set(grp),"METRIC_KEYS")
 for k,v in mi.items():
  rows=grp[k];need({x["review_id"] for x in rows}==co[v["cohort"]],"METRIC_CASE_CLOSURE")
  check_aggregate(v,rows)
 for x in a["paired"]:
  k=(x["cohort"],x["report"],x["domain"]);t={y["review_id"]:y for y in grp[(*k,x["treatment"],x["k"])]};ct={y["review_id"]:y for y in grp[(*k,x["control"],x["k"])]}
  eligible=[i for i in t if t[i]["has_reference"]];need(all(t[i]["has_reference"]==ct[i]["has_reference"] for i in t),"PAIR_ELIGIBILITY")
  cnt=collections.Counter((int(t[i]["hit"]),int(ct[i]["hit"])) for i in eligible)
  need((x["denominator"],x["both"],x["gain"],x["loss"],x["neither"],x["delta_cases"])==(len(eligible),cnt[1,1],cnt[1,0],cnt[0,1],cnt[0,0],cnt[1,0]-cnt[0,1]),"PAIR_TABLE")
  eqfrac(100*x["delta_cases"],x["denominator"],x["delta_pp"])
 for x in a["interactions"]:
  k=(x["cohort"],x["report"],x["domain"]);ar={arm:{v["review_id"]:v for v in grp[(*k,arm,x["k"])]} for arm in ("L00","L01","L10","L11")}
  values=[]
  for i,v in ar["L00"].items():
   if not v["has_reference"]:continue
   values.append(sum(w*int(ar[arm][i]["hit"]) for arm,w in (("L11",1),("L10",-1),("L01",-1),("L00",1))))
  h=collections.Counter(values);need(x["denominator"]==len(values) and x["delta_cases"]==sum(values) and x["case_delta_histogram"]=={str(i):h[i] for i in range(-2,3)},"INTERACTION")
  eqfrac(100*sum(values),len(values),x["delta_pp"])
 for x in a["generation_status_subgroups"]:
  k=(x["cohort"],"RAW_PRIMARY","ORIGINAL",x["arm"],12);z=[v for v in grp[k] if v["generation_abstain"]==x["generation_abstain"]];check_aggregate(x,z)
 for x in a["scope_primary_top12"]:
  z=[expected(i,"RAW_PRIMARY","ORIGINAL",x["arm"],12,x["scope"]) for i in co[x["cohort"]]];check_aggregate(x,z)
 # Check actual monotonicity at the individual case and arm level.
 for k in {(x["cohort"],x["report"],x["domain"],x["arm"]) for x in cr}:
  series=[{v["review_id"] for v in grp[(*k,k1)] if v["hit"]} for k1 in KS]
  need(all(x<=y for x,y in zip(series,series[1:])),"MONOTONICITY")
 old=jp(B/"candidate_recovery_evaluation_001/AggregateComparison.json")
 oldix={(x["cohort"],x["report"],x["domain"],x["arm"],x["k"]):x for x in old["metrics"]}
 for k,x in mi.items():
  if x["arm"]=="H0":
   y=oldix[k];need(all(x[f]==y[f] for f in ("cases","reference_cases","reference_edges","hit_cases","candidate_edges","reference_edges_hit","negative_overlap","unreviewed_edges","reviewed_neither","cases_with_candidates","reference_hit_fraction")),"H0_RECONCILE")
 need(state["denied"]==0,"IO_DENIALS")
 rec={"version":"A2.8-P4.4-INDEPENDENT-VERIFICATION-v0.1","status":"PASS_INDEPENDENT_REFERENCE_MEMBERSHIP_AND_ARITHMETIC_VERIFICATION","evaluation_receipt_sha256":sha(OUT/"EvaluationReceipt.json"),"aggregate_sha256":r["aggregate_sha256"],"case_sha256":r["private_case_sha256"],"input_pins":len(c["pins"]),"case_rows_verified":len(cr),"metric_rows_verified":len(mi),"pair_rows_verified":len(a["paired"]),"interaction_rows_verified":len(a["interactions"]),"subgroups_verified":len(a["generation_status_subgroups"]),"scope_rows_verified":len(a["scope_primary_top12"]),"h0_metric_rows_verified":sum(k[3]=="H0" for k in mi),"monotone_series_verified":len({k[:4] for k in mi}),"application_io_denials":0,"new_llm_calls":0,"new_embedding_calls":0,"historical_scorer_rerun":False,"mapping_release":0,"recorded_utc":datetime.datetime.now(datetime.timezone.utc).isoformat()}
 h=put(dest,rec);print(json.dumps({**rec,"receipt_sha256":h},ensure_ascii=False),flush=True)
if __name__=="__main__":main()
