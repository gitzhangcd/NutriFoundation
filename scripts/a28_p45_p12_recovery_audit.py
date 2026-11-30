#!/usr/bin/env python3
"""A1-R1 merged source-only replay audit, with terminal failure retained.
No inference, target, reference, rank or embedding payload access. New frozen
query views only after all 51 original case IDs have exactly one terminal receipt.
"""
import argparse,collections,json,os,re,socket,statistics,sys
from pathlib import Path
ROOT=Path.cwd().resolve()
sys.path.insert(0,str(ROOT/"scripts"));import a28_p45_p12_codex_audit as a
sys.path.insert(0,str(ROOT/"src/model_gateway"));import restricted_codex_recovery_v01 as r
m=r.m;g=r.g
from a28_p4_channels import validate,channel_views,CHANNELS
from tokenizers import Tokenizer
CP="9c87bf5bef1223c89133cd6266785a112da184249e251474716202357947cdd0"
PINS={
 "scripts/a28_p45_p12_codex_audit.py":"5f3a9e24a344f9977a15b2e09552793463d4230d3def4ca7b1f629c1b4935fb2",
 str(a.TOK.relative_to(ROOT)):a.TOK_SHA,
 str(a.VIEW_PATH.relative_to(ROOT)):a.VIEW_SHA,
 str((m.LOCAL/"PrivateJoinIndex51.json").relative_to(ROOT)):a.JOIN_SHA,
 str((a.HIST/"query_reconstruction_001/PrivateQueryViews51.json").relative_to(ROOT)):"70e09d0d3170fc7c58884202aac15b1e2340e485fc7eaf84646026d58f896274",
 str((a.HIST/"p4_remote_real_preflight_001/A28P42FinalVerificationReceipt.json").relative_to(ROOT)):"0890e6d25b9d890fc74271ac4238a726d00f26e63bdacef6d6acdbf7cfecb4c5",
 str((a.HIST/"p4_retrieval_runtime_001/A28P43FinalVerificationReceipt.json").relative_to(ROOT)):"3e83dbdd3b152ffca0832a45156b96bda3707713d42351127788ccc5b5c04995",
 str((a.HIST/"p4_reference_evaluation_001/A28P44FinalVerificationReceipt.json").relative_to(ROOT)):"35500fd3d38d3bbd1ab8b9ca6f3adbbcf19625c836fc3e617687f1e365d349f8",
 str((r.BASE/"RecoveryStateReceipt.json").relative_to(ROOT)):"0890d9c6d6a60f35d167d9695c956b9f079f0e6699368c394633e5a9f37a7a7d",
}
def need(x,c):m.need(x,c)
def pair(old,new):
 need(len(old)==len(new),"PAIR_LENGTH")
 c=collections.Counter(zip(map(bool,old),map(bool,new)))
 return {"matched":len(old),"baseline_positive":c[True,True]+c[True,False],"new_positive":c[True,True]+c[False,True],"gained":c[False,True],"lost":c[True,False],"both":c[True,True],"neither":c[False,False]}
def check_rows(rows,expected,complete):
 ids=[x["case_id"] for x in rows]
 need(len(ids)==len(set(ids))<=51 and ids==expected[:len(ids)],"CASE_PREFIX")
 need(len({x["review_id"] for x in rows})==len(ids),"JOIN_DUP")
 if complete:need(len(ids)==len(expected)==51 and collections.Counter(x["cohort"] for x in rows)==a.COHORTS,"FULL_CLOSURE")
def recount(rows,n):
 s=a.summary(rows,n)
 for key in ("structure_valid","identity_nonempty"):
  need(s["paired_"+key]==pair([x["baseline"][key] for x in rows],[x["new"][key] for x in rows]),"PAIR_RECOUNT")
 s["execution_status_counts"]=dict(collections.Counter(x["execution_status"] for x in rows))
 s["valid_identity_empty"]=sum(x["new"]["structure_valid"] and not x["new"]["identity_nonempty"] for x in rows)
 s["invalid_normal_returns"]=sum(x["execution_status"]==m.OK and not x["new"]["structure_valid"] for x in rows)
 return s
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--contract-sha",required=True);ap.add_argument("--through-recovery",type=int,required=True);ap.add_argument("--bundle-pin",action="append",required=True);args=ap.parse_args()
 n=args.through_recovery
 need(socket.gethostname()=="node01" and ROOT==m.NODE and os.environ.get("CUDA_VISIBLE_DEVICES")=="" and args.contract_sha==CP and 1<=n<=5 and len(args.bundle_pin)==n and all(m.valid_hash(x) for x in args.bundle_pin),"HOST_CONTRACT")
 out=r.BASE/"audits"/f"through_recovery_{n:02d}";need(not out.exists(),"AUDIT_EXISTS")
 c=g.read(r.CT,CP);oc=g.read(m.CONFIG,r.CP)
 paths=[r.CT,m.CONFIG,Path(__file__),Path(r.__file__),Path(a.__file__),Path(m.__file__),Path(g.__file__),m.BASE/"OwnerAuthorization.json",m.BASE/"TransportQualificationReceipt.json",m.BASE/"RecoveryPreflightReceipt.json",r.BASE/"RecoveryPlan.json",r.BASE/"QualificationReceipt.json",m.BASE/"audits/through_03/AuditReceipt.json",m.BASE/"audits/through_03/PrivateCaseAudit.json"]
 paths += [ROOT/p for p in set(oc["pins"])|set(PINS)]
 for b,*_ in r.OLD:
  d=m.bdir(m.BASE,b);paths.extend(d/f for f in ("TaskPack.json","Approval.json","ExportIntent.json","ResponseBundle.json"))
 for i in range(1,n+1):
  d=r.bdir(r.BASE,f"P45-P12-R1-B{i:02d}");paths.extend(d/f for f in ("TaskPack.json","Approval.json","ExportIntent.json","ResponseBundle.json"))
 fence=a.fence(paths,out)
 c=r.contract(CP);by,pl,ps=r.loadplan(c);qh=r.qualification(c,CP,ps)
 need(ps=="2beaaa8cab440075d9007769442d50d0065e49323a324647991a4d95cf58b92e" and qh=="f05cefe9a4d0d5ef8497eff7571a57c14640786a3f4aa77cf5db69928c980743","RECOVERY_BIND")
 for p,h in PINS.items():need(m.sha(ROOT/p)==h,"PIN_DRIFT")
 j={x["opaque_case_id"]:x for x in g.read(m.LOCAL/"PrivateJoinIndex51.json",a.JOIN_SHA)["rows"]}
 q=g.read(a.VIEW_PATH,a.VIEW_SHA);old={x["review_id"]:x for x in q["rows"]}
 dpath=a.HIST/"query_reconstruction_001/PrivateQueryViews51.json"
 dq=g.read(dpath,PINS[str(dpath.relative_to(ROOT))]);det={x["review_id"]:x for x in dq["queries"]}
 need(set(by)==set(j) and len(by)==len(j)==len(old)==len(det)==51 and set(old)==set(det),"JOIN_SCOPE")
 need(q["budgets"]==dq["budgets"] and len(q["budgets"])==204 and sum(x["pool_budget"] for x in q["budgets"])==6302,"BUDGET_SCOPE")
 oldar=g.read(m.BASE/"audits/through_03/AuditReceipt.json",r.AUDIT)
 oldrows=g.read(m.BASE/"audits/through_03/PrivateCaseAudit.json",oldar["private_case_audit_sha256"])["rows"]
 tok=Tokenizer.from_file(str(a.TOK));tok.no_padding();tok.no_truncation();count=lambda s:len(tok.encode(s).ids)
 rows=[];bindings={};expected=pl["original_attempted_case_ids"]+sum(pl["recovery_groups"],[])
 def append_batch(p,z,ph,ah,bh):
  need(len(z["responses"])==z["response_count"] and len(z["responses"])<=p["max_calls"],"BUNDLE_COUNT")
  for t,x in zip(p["tasks"],z["responses"]):
   oid=t["case_id"];v=j[oid];hist=old[v["rid"]];ctrl=det[v["rid"]]
   need(t["messages"]==by[oid]["messages"] and t["messages_sha256"]==v["messages_sha256"] and x["case_id"]==oid and v["cohort"]==hist["cohort"]==ctrl["cohort"] and v["source_ref"]==hist["source_ref"]==ctrl["source_ref"] and v["source_artifact_sha256"]==hist["source_artifact_sha256"]==ctrl["artifact_sha256"],"SOURCE_BIND")
   need(v["baseline_valid"]==hist["structure_valid"] and v["baseline_abstain"]==hist["view_stats"]["identity_abstain"],"BASELINE_BIND")
   e=json.loads(t["messages"][1]["content"]);q0=[hist["views"]["O0"],hist["views"]["O1"]];need(q0==ctrl["q0"],"CONTROL_DRIFT")
   h,err,views,vs=a.classify(x,e,q0,count)
   # Independent invocation of the original validator and channel-packing path.
   if x["status"]==m.OK:
    try:re_h=validate(x["raw_response"],e);re_err=None
    except ValueError as exc:re_h=None;re_err=str(exc)
   else:re_h=None;re_err="EXECUTION_NOT_ADMITTED"
   re_v,re_s=channel_views(re_h,e,q0,count)
   need((h,err,views,vs)==(re_h,re_err,re_v,re_s),"RECOMPUTE")
   rows.append({"case_id":oid,"review_id":v["rid"],"cohort":v["cohort"],"source_ref":v["source_ref"],"source_artifact_sha256":v["source_artifact_sha256"],"response_sha256":x["raw_response_sha256"],"task_sha256":t["task_sha256"],"execution_status":x["status"],"runtime_seconds":x["runtime_seconds"],"baseline":{"structure_valid":v["baseline_valid"],"identity_nonempty":not v["baseline_abstain"],"validation_error":v["baseline_error"]},"new":{"structure_valid":err is None,"validation_error":err,"identity_abstain":bool(vs["identity_abstain"]),**{ch+"_nonempty":bool(h and h[ch]) for ch in CHANNELS},"hypotheses":h,"views":views,"view_stats":vs},"mapping_release":False})
  bindings[p["batch_id"]]={"pack_sha256":ph,"approval_sha256":ah,"bundle_sha256":bh,"planned":p["max_calls"],"returned":z["response_count"]}
 for b,ph,ah,bh,k in r.OLD:
  d,p,ap=m.read_batch(m.BASE,b,ph,ah);z=m.check_bundle(p,ph,ap,ah,g.read(d/"ResponseBundle.json",bh))
  need(z["response_count"]==k,"OLD_COUNT");append_batch(p,z,ph,ah,bh)
 need(rows==oldrows and len(rows)==18 and rows[-1]["execution_status"]=="CLI_TIMEOUT","OLD_AUDIT_DRIFT")
 for i,bh in enumerate(args.bundle_pin,1):
  b=f"P45-P12-R1-B{i:02d}";d=r.bdir(r.BASE,b);ph=m.sha(d/"TaskPack.json");ah=m.sha(d/"Approval.json");_,p,ap=r.readbatch(r.BASE,b,ph,ah);r.nodegate(c,CP,p)
  ex=g.read(d/"ExportIntent.json");need(ex["pack_sha256"]==ph and ex["approval_sha256"]==ah and ex["contract_sha256"]==CP,"EXPORT_BIND")
  z=r.checkbundle(p,ph,ap,ah,g.read(d/"ResponseBundle.json",bh))
  if i<n:need(z["response_count"]==p["max_calls"] and all(x["status"]==m.OK for x in z["responses"]),"PRIOR_RECOVERY_INCOMPLETE")
  append_batch(p,z,ph,ah,bh)
 complete=len(rows)==51
 check_rows(rows,expected,complete)
 need(fence["denied"]==0,"IO_DENIED")
 agg={"ALL":recount(rows,51),**{k:recount([x for x in rows if x["cohort"]==k],N) for k,N in a.COHORTS.items()}}
 if complete:need(agg["ALL"]["paired_structure_valid"]["baseline_positive"]==31,"BASELINE_COUNT")
 out.parent.mkdir(mode=0o700,exist_ok=True);out.mkdir(mode=0o700)
 h=g.seal(out/"PrivateCaseAudit.json",{"version":"P45-P12-R1-MERGED-CASE-AUDIT-v0.1","rows":rows,"source_only":True,"complete_profile":complete,"mapping_release":False})
 vh=None
 if complete:
  ordered=sorted(rows,key=lambda x:(x["cohort"],x["review_id"]))
  vv=[{"review_id":x["review_id"],"cohort":x["cohort"],"source_ref":x["source_ref"],"source_artifact_sha256":x["source_artifact_sha256"],"case_record_sha256":g.objhash(x),"structure_valid":x["new"]["structure_valid"],"views":x["new"]["views"],"view_stats":x["new"]["view_stats"]} for x in ordered]
  vh=g.seal(out/"PrivateLLMChannelViews51.json",{"version":"A2.8-P4-CHANNEL-VIEWS-v0.1","rows":vv,"budgets":q["budgets"],"reference_outputs_included":False,"mapping_release":False})
 rec={"version":"P45-P12-R1-MERGED-FREEZE-v0.1","status":"PASS_COMPLETE_MATCHED_CODEX_QUERY_FREEZE_WITH_TERMINAL_FAILURE_RETAINED" if complete else "PASS_PARTIAL_MATCHED_CODEX_AUDIT","contract_sha256":CP,"recovery_plan_sha256":ps,"qualification_sha256":qh,"owner_authorization_sha256":r.AUTH,"model_requested":m.MODEL,"effort_requested":m.EFFORT,"model_identity_attested":False,"billing_attested":False,"original_attempts":18,"new_attempts":len(rows)-18,"cases":len(rows),"profile_complete":complete,"unattempted_cases":51-len(rows),"scope_budgets":204,"private_case_audit_sha256":h,"private_views_sha256":vh,"metrics":agg,"bindings":bindings,"generation_retries":0,"reference_outputs_read":0,"target_inputs_read":0,"rank_payload_reads":0,"new_model_calls_by_audit":0,"new_embedding_calls":0,"application_io_denials":0,"scientific_reference_qualified":False,"mapping_release":0,"retrieval_executed":False,"reference_evaluation_executed":False}
 rh=g.seal(out/"AuditReceipt.json",rec)
 print(json.dumps({"status":rec["status"],"receipt_sha256":rh,"cases":len(rows),"profile_complete":complete,"private_views_sha256":vh,"metrics":agg,"binding_count":len(bindings)},ensure_ascii=False))
if __name__=="__main__":main()
