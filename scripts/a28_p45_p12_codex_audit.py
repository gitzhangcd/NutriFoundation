#!/usr/bin/env python3
"""Local source-only Codex replay structural audit and partial query freeze.
No reference, target or rank payload access, no new model/embedding.
"""
import argparse,collections,json,os,re,socket,sys,statistics
from pathlib import Path
ROOT=Path.cwd().resolve()
sys.path.insert(0,str(ROOT/"src/model_gateway"));import restricted_codex_v01 as m
sys.path.insert(0,str(ROOT/"src/u3r2p2a2"));from a28_p4_channels import validate,channel_views,CHANNELS
from tokenizers import Tokenizer
g=m.g
HIST=ROOT/"runs/B2/U3-B/C2/R2/P2/A2"
LOCAL=m.LOCAL;BASE=m.BASE
TOK=ROOT/"runs/B2/U3-B/inputs/e5-small-xenova/tokenizer.json"
TOK_SHA="0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39"
VIEW_PATH=HIST/"p4_query_hypothesis_freeze_001/PrivateLLMChannelViews51.json"
VIEW_SHA="25c6a9f3263c87a801d00ce72007af12cdda4ba721911546a519d3214ad5c435"
JOIN_SHA="62624916ef9f5a23d6f6bec7233c03463e7a50a731552a09075a05aa7e620087"
COHORTS={"EXPOSED19":19,"EXPOSED32":32}
def need(x,c):m.need(x,c)
def classify(r,e,q0,count):
 if r["status"]!=m.OK:h=None;err="EXECUTION_NOT_ADMITTED"
 else:
  try:h=validate(r["raw_response"],e);err=None
  except ValueError as ex:
   h=None;err=str(ex);need(re.fullmatch(r"[A-Z_]+",err) is not None,"ERROR_SANITIZATION")
 v,st=channel_views(h,e,q0,count)
 need(v["O0"]==q0[0] and v["O1"]==q0[1] and all(v[k] is None or count(v[k])<=64 for k in ("I","S","C","R")),"CHANNEL_INVARIANTS")
 return h,err,v,st
def paired(rows,key):
 a=[(bool(x["baseline"][key]),bool(x["new"][key])) for x in rows]
 return {"matched":len(a),"baseline_positive":sum(x for x,y in a),"new_positive":sum(y for x,y in a),"gained":sum(not x and y for x,y in a),"lost":sum(x and not y for x,y in a),"both":sum(x and y for x,y in a),"neither":sum(not x and not y for x,y in a)}
def summary(rows,planned):
 n=len(rows);new=[x["new"] for x in rows]
 s={"planned_cases":planned,"attempted_with_receipts":n,"not_attempted_or_not_returned":planned-n,"cli_completed":sum(x["execution_status"]==m.OK for x in rows),"structure_valid":sum(x["structure_valid"] for x in new),"identity_nonempty":sum(x["identity_nonempty"] for x in new),"identity_abstain_among_attempted":sum(x["identity_abstain"] for x in new),"state_nonempty":sum(x["state_nonempty"] for x in new),"composition_nonempty":sum(x["composition_nonempty"] for x in new),"region_nonempty":sum(x["region_nonempty"] for x in new),"monolithic_truncated_views":sum(x["view_stats"]["monolithic_truncated_views"] for x in new),"omitted_segment_terms":sum(x["view_stats"]["omitted_segment_terms"] for x in new),"validation_errors":dict(collections.Counter(x["validation_error"] for x in new if x["validation_error"])),"cli_seconds_sum":round(sum(x["runtime_seconds"] for x in rows),3),"cli_seconds_median":round(statistics.median(x["runtime_seconds"] for x in rows),3) if n else None,"paired_structure_valid":paired(rows,"structure_valid"),"paired_identity_nonempty":paired(rows,"identity_nonempty")}
 need(s["not_attempted_or_not_returned"]>=0 and s["structure_valid"]<=s["cli_completed"]<=n and s["identity_nonempty"]+s["identity_abstain_among_attempted"]==n,"METRIC_CLOSURE")
 return s
def fence(paths,out):
 allow={Path(p).resolve() for p in paths};state={"denied":0}
 def deny():
  state["denied"]+=1;raise PermissionError("P12_AUDIT_IO_DENIED")
 def hook(event,args):
  if event in ("subprocess.Popen","os.system","os.exec","os.posix_spawn","socket.connect","socket.bind","socket.getaddrinfo"):deny()
  if event!="open" or isinstance(args[0],int):return
  p=Path(os.fsdecode(args[0])).resolve();mode=args[1] or "";flags=args[2] or 0
  write=any(x in mode for x in "wax+") or flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND)
  if p.is_relative_to(ROOT):
   if write and p.is_relative_to(out):return
   if not write and (p in allow or p.is_relative_to(out)):return
   deny()
  elif write:deny()
  elif not any(p.is_relative_to(Path(x)) for x in ("/usr","/lib","/lib64","/etc","/proc","/sys","/dev")):deny()
 sys.addaudithook(hook);return state
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--contract-sha",required=True);ap.add_argument("--through-chunk",type=int,required=True);a=ap.parse_args()
 need(socket.gethostname()=="node01" and ROOT==m.NODE and os.environ.get("CUDA_VISIBLE_DEVICES")=="" and 1<=a.through_chunk<=7,"NODE_SCOPE")
 # Read only contract header to configure exact audit allowlist. Its hash is caller-bound.
 c=g.read(m.CONFIG,a.contract_sha);out=BASE/"audits"/f"through_{a.through_chunk:02d}"
 need(not out.exists(),"AUDIT_EXISTS")
 paths=[m.CONFIG,Path(m.__file__),Path(g.__file__),Path(__file__),TOK,VIEW_PATH,LOCAL/"PrivateJoinIndex51.json",BASE/"TransportQualificationReceipt.json",BASE/"OwnerAuthorization.json"]
 paths += [ROOT/p for p in c["pins"]]
 for i in range(1,a.through_chunk+1):
  d=m.bdir(BASE,f"P45-P12-CODEX-B{i:02d}")
  paths.extend(d/n for n in ("TaskPack.json","Approval.json","ExportIntent.json","ResponseBundle.json"))
 state=fence(paths,out)
 c=m.contract(a.contract_sha);auth,qual=m.load_real_gate(c,a.contract_sha)
 by,plan=m.load_local(c)
 join=g.read(LOCAL/"PrivateJoinIndex51.json",JOIN_SHA);j={x["opaque_case_id"]:x for x in join["rows"]}
 q=g.read(VIEW_PATH,VIEW_SHA);v={x["review_id"]:x for x in q["rows"]}
 need(set(by)==set(j) and len(by)==len(j)==len(v)==51 and len(q["budgets"])==204,"BASELINE_JOIN")
 need(m.sha(TOK)==TOK_SHA,"TOKENIZER_PIN")
 tok=Tokenizer.from_file(str(TOK));tok.no_padding();tok.no_truncation()
 count=lambda s:len(tok.encode(s).ids)
 allrows=[];bindings={};seen=set()
 for i in range(1,a.through_chunk+1):
  b=f"P45-P12-CODEX-B{i:02d}";d=m.bdir(BASE,b);ph=m.sha(d/"TaskPack.json");ah=m.sha(d/"Approval.json");_,p,ap=m.read_batch(BASE,b,ph,ah);m.node_gate(c,a.contract_sha,p)
  need((d/"ExportIntent.json").is_file(),"EXPORT_INTENT")
  bh=m.sha(d/"ResponseBundle.json");z=m.check_bundle(p,ph,ap,ah,g.read(d/"ResponseBundle.json",bh))
  bindings[b]={"pack_sha256":ph,"approval_sha256":ah,"bundle_sha256":bh,"planned":p["max_calls"],"returned":z["response_count"]}
  for t,r in zip(p["tasks"],z["responses"]):
   oid=t["case_id"];need(oid not in seen,"CASE_DUP");seen.add(oid)
   x=j[oid];q0=v[x["rid"]];need(x["cohort"]==q0["cohort"] and t["messages_sha256"]==x["messages_sha256"] and x["baseline_valid"]==q0["structure_valid"] and x["baseline_abstain"]==q0["view_stats"]["identity_abstain"],"BASELINE_BINDING")
   e=json.loads(t["messages"][1]["content"]);h,err,views,st=classify(r,e,[q0["views"]["O0"],q0["views"]["O1"]],count)
   rec={"case_id":oid,"review_id":x["rid"],"cohort":x["cohort"],"source_ref":x["source_ref"],"source_artifact_sha256":x["source_artifact_sha256"],"response_sha256":r["raw_response_sha256"],"task_sha256":t["task_sha256"],"execution_status":r["status"],"runtime_seconds":r["runtime_seconds"],"baseline":{"structure_valid":x["baseline_valid"],"identity_nonempty":not x["baseline_abstain"],"validation_error":x["baseline_error"]},"new":{"structure_valid":err is None,"validation_error":err,"identity_abstain":bool(st["identity_abstain"]),**{ch+"_nonempty":bool(h and h[ch]) for ch in CHANNELS},"hypotheses":h,"views":views,"view_stats":st},"mapping_release":False}
   allrows.append(rec)
  if i<a.through_chunk:need(len(z["responses"])==p["max_calls"] and all(r["status"]==m.OK for r in z["responses"]),"PRIOR_CHUNK_INCOMPLETE")
 need(len(allrows)==len(seen) and len(seen)<=51 and state["denied"]==0,"AUDIT_CLOSURE")
 agg={"ALL":summary(allrows,51),**{k:summary([x for x in allrows if x["cohort"]==k],n) for k,n in COHORTS.items()}}
 out.parent.mkdir(mode=0o700,exist_ok=True);out.mkdir(mode=0o700)
 h=g.seal(out/"PrivateCaseAudit.json",{"version":"P45-P12-CODEX-PARTIAL-QUERY-AUDIT-v0.1","rows":allrows,"source_only":True,"complete_profile":len(seen)==51,"mapping_release":False})
 rc={"status":"PASS_SOURCE_ONLY_MATCHED_GENERATION_AUDIT","contract_sha256":a.contract_sha,"through_chunk":a.through_chunk,"model_requested":m.MODEL,"effort_requested":m.EFFORT,"owner_authorization_sha256":auth,"qualification_sha256":qual,"tokenizer_sha256":TOK_SHA,"historical_views_sha256":VIEW_SHA,"private_case_audit_sha256":h,"bindings":bindings,"metrics":agg,"cases":len(seen),"profile_complete":len(seen)==51,"reference_payload_reads":0,"target_payload_reads":0,"rank_payload_reads":0,"new_model_calls_by_audit":0,"new_embedding_calls":0,"application_io_denials":state["denied"],"scientific_reference_qualified":False,"mapping_release":0}
 rh=g.seal(out/"AuditReceipt.json",rc)
 print(json.dumps({**rc,"receipt_sha256":rh},ensure_ascii=False))
if __name__=="__main__":main()
