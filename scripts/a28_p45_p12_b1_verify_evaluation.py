#!/usr/bin/env python3
"""Independently reconcile B1 sealed case arithmetic; no reference reread."""
from pathlib import Path
import os,sys,json,hashlib,collections,socket
ROOT=Path.cwd().resolve()
D=ROOT/"runs/model_gateway/P45-P12-B1-001/evaluation"
A="09c5f67943bfa472d8c7dc82b36704e21e25359c700c5baea954defae230a667"
C="efeacedada963e8c6523e9b1a6e60aabd4443f80dee84382b6009ebd9113abf0"
R="ae6039340d0e26b33e613598a623d069004e493492fdfb8b00d78d0c0792d648"
def need(x,m):
 if not x:raise ValueError(m)
def digest(b):return hashlib.sha256(b).hexdigest()
def raw(p,h):
 b=p.read_bytes();need(digest(b)==h,"PIN_DRIFT");return b
def ratio(a,b):return a/b if b else None
def aggregate(rs):
 s=lambda k:sum(x[k] for x in rs)
 return {"cases":len(rs),"reference_cases":s("has_reference"),"reference_edges":s("reference_edges"),"hit_cases":s("hit"),"reference_hit_fraction":ratio(s("hit"),s("has_reference")),"all_case_observed_hit_fraction":ratio(s("hit"),len(rs)),"cases_with_candidates":s("has_candidates"),"candidate_edges":s("candidate_edges"),"reference_edges_hit":s("reference_hits"),"negative_overlap":s("negative_overlap"),"unreviewed_edges":s("unreviewed_edges"),"reviewed_neither":s("reviewed_neither"),"reference_edge_hit_fraction":ratio(s("reference_hits"),s("reference_edges"))}
def paired(x,y,d):
 need(x<=d and y<=d,"PAIR_DEN")
 g=len(x-y);l=len(y-x);return {"denominator":len(d),"gain":g,"loss":l,"both":len(x&y),"neither":len(d-(x|y)),"delta_cases":g-l,"delta_pp":100*(g-l)/len(d) if d else None}
def interaction(vals):
 h=collections.Counter(vals);n=sum(h.values());v=sum(k*z for k,z in h.items());return {"denominator":n,"delta_cases":v,"delta_pp":100*v/n if n else None,"case_delta_histogram":{str(k):h[k] for k in range(-2,3)}}
def equal(row,calc):need(all(row[k]==v for k,v in calc.items()),"ARITHMETIC_DRIFT")
def main():
 need(socket.gethostname()=="node01" and str(ROOT)=="/data/home/zcd/projects/NutriFoundation" and os.environ.get("CUDA_VISIBLE_DEVICES")=="","HOST")
 r=json.loads(raw(D/"EvaluationReceipt.json",R));a=json.loads(raw(D/"AggregateEvaluation.json",A));rs=[json.loads(x) for x in raw(D/"PrivateCaseEvaluation.jsonl",C).splitlines()]
 need(r["aggregate_sha256"]==A and r["private_case_sha256"]==C and len(rs)==16080,"CASE_COUNT")
 idx=collections.defaultdict(list);seen=set();ref={};all_ids=set()
 for x in rs:
  k=tuple(x[t] for t in ("cohort","model","report","domain","arm","k"))
  i=x["review_id"];need((k,i) not in seen,"DUP");seen.add((k,i));all_ids.add(i)
  need(x["candidate_edges"]==x["reference_hits"]+x["negative_overlap"]+x["unreviewed_edges"]+x["reviewed_neither"] and x["hit"]==bool(x["reference_hits"]) and x["has_reference"]==bool(x["reference_edges"]),"ROW_CLOSURE")
  refkey=(i,x["report"],x["domain"]);val=(x["has_reference"],x["reference_edges"])
  need(ref.setdefault(refkey,val)==val,"REFERENCE_ELIGIBILITY_DRIFT")
  idx[k].append(x)
  if x["report"] in ("RAW_PRIMARY","RAW_NONRELATED"):idx[("ALL",)+k[1:]].append(x)
 need(len(all_ids)==51 and len(idx)==840,"GROUP_CLOSURE")
 h={k:{x["review_id"] for x in v if x["hit"]} for k,v in idx.items()}
 d={k:{x["review_id"] for x in v if x["has_reference"]} for k,v in idx.items()}
 for x in a["metrics"]:
  k=tuple(x[t] for t in ("cohort","model","report","domain","arm","k"));equal(x,aggregate(idx[k]))
 need(len(a["metrics"])==840,"METRIC_CLOSURE")
 for k in idx:
  if k[-1]==1:
   seq=[h[k[:-1]+(q,)] for q in (1,3,5,12,"POOL")]
   need(all(x<=y for x,y in zip(seq,seq[1:])),"HIT_MONOTONIC")
 def key(x,m,arm):return (x["cohort"],m,x["report"],x["domain"],arm,x["k"])
 for x in a["model_pairs"]:
  s=key(x,"SOL",x["arm"]);q=key(x,"QWEN",x["arm"]);need(d[s]==d[q],"PAIR_ELIGIBILITY");equal(x,paired(h[s],h[q],d[q]))
 for x in a["within_model_pairs"]:
  s=key(x,x["model"],x["treatment"]);q=key(x,x["model"],x["control"]);need(d[s]==d[q],"PAIR_ELIGIBILITY");equal(x,paired(h[s],h[q],d[q]))
 for x in a["interactions"]:
  m=x["model"];k=key(x,m,"C0");vals=[(int(i in h[key(x,m,"L11")])-int(i in h[key(x,m,"L10")]))-(int(i in h[key(x,m,"L01")])-int(i in h[key(x,m,"L00")])) for i in d[k]];equal(x,interaction(vals))
 for x in a["cross_model_mechanism_differences"]:
  k=key(x,"QWEN","C0");ta=x["treatment"];cb=x["control"];vals=[(int(i in h[key(x,"SOL",ta)])-int(i in h[key(x,"SOL",cb)]))-(int(i in h[key(x,"QWEN",ta)])-int(i in h[key(x,"QWEN",cb)])) for i in d[k]];equal(x,interaction(vals))
 abst={}
 for m in ("QWEN","SOL"):
  for x in idx["ALL",m,"RAW_PRIMARY","ORIGINAL","C0",12]:abst[m,x["review_id"]]=x["generation_abstain"]
 def strat(i):
  q=abst["QWEN",i];s=abst["SOL",i];return "BOTH_ABSTAIN" if q and s else "RESCUED_IDENTITY" if q and not s else "LOST_IDENTITY" if s else "BOTH_IDENTITY"
 for x in a["generation_status_subgroups"]:
  rr=idx[x["cohort"],x["model"],"RAW_PRIMARY","ORIGINAL",x["arm"],12];equal(x,aggregate([z for z in rr if strat(z["review_id"])==x["stratum"]]))
 need(len(a["model_pairs"])==420 and len(a["within_model_pairs"])==448 and len(a["interactions"])==56 and len(a["cross_model_mechanism_differences"])==224 and len(a["generation_status_subgroups"])==144 and len(a["scope_primary_top12"])==96,"COUNT_CLOSURE")
 for x in a["scope_primary_top12"]:
  need(x["candidate_edges"]==x["reference_edges_hit"]+x["negative_overlap"]+x["unreviewed_edges"]+x["reviewed_neither"] and x["hit_cases"]<=x["reference_cases"]<=x["cases"],"SCOPE_AGG_CLOSURE")
 z={"status":"PASS_INDEPENDENT_B1_CASE_ARITHMETIC","evaluation_receipt_sha256":R,"aggregate_sha256":A,"private_case_sha256":C,"case_rows":len(rs),"metric_rows_reconciled":840,"paired_model_rows_reconciled":420,"within_model_pair_rows_reconciled":448,"interaction_rows_reconciled":56,"cross_mechanism_rows_reconciled":224,"subgroup_rows_reconciled":144,"scope_aggregate_closure_rows":96,"scope_membership_rescore_executed":False,"reference_payload_reads":0,"new_llm_calls":0,"new_embedding_calls":0,"historical_scorer_rerun":False}
 b=(json.dumps(z,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n").encode();p=D/"IndependentEvaluationVerificationReceipt.json"
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 with os.fdopen(fd,"wb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 print(json.dumps({**z,"receipt_sha256":digest(b)},ensure_ascii=False))
if __name__=="__main__":main()
