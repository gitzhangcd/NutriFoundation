#!/usr/bin/env python3
"""P45-P1.2 LOCAL readiness only; no transport or provider calls.
The immutable P4 source-only packet stays restricted. This program never
creates an external approval or a gateway TaskPack. No target/reference/rank
payload reads. Actual Qwen records are read only to verify identical evidence
and frozen structural baseline, not to alter the new prompt or select cases.
"""
import argparse, collections, hashlib, json, os, secrets, socket, sys, re
from pathlib import Path
ROOT=Path.cwd().resolve()
B=ROOT/"runs/B2/U3-B/C2/R2/P2/A2"
OUT=ROOT/"runs/model_gateway/P45-P12-MATCHED-001"
CONFIG=ROOT/"configs/model_gateway/A28P45P12MatchedReplay_v0.1.json"
GEN=B/"p4_source_hypotheses_001"
CHANNEL=ROOT/"src/u3r2p2a2/a28_p4_channels.py"
sys.path.insert(0,str(CHANNEL.parent))
from a28_p4_channels import evidence,messages,validate,SYSTEM,CHANNELS
CLASS="RESTRICTED_REAL_SOURCE"
COHORTS={"EXPOSED19":19,"EXPOSED32":32}
SIZES=(8,8,8,8,8,8,3)
def need(ok,code):
 if not ok:raise ValueError(code)
def canon(x):return (json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def safe(p):
 p=Path(p);need(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(ROOT),"PIN_PATH");return p
def read(p,h):
 b=safe(p).read_bytes();need(sha(b)==h,"PIN_DRIFT");return json.loads(b)
def put(p,x):
 raw=canon(x);fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 return sha(raw)
def expected_batch_files():
 out={};i=1
 for k,n in enumerate(SIZES,1):
  out[k]=[f"Case_{j:03d}.json" for j in range(i,i+n)];i+=n
 return out
def check_evidence(e):
 need(set(e)=={"source_role","evidence"} and e["source_role"] in ("food ingredient","reference recipe dish"),"EVIDENCE_FIELDS")
 arr=e["evidence"];need(isinstance(arr,list) and arr and all(set(x)=={"id","kind","text"} and isinstance(x["text"],str) and bool(x["text"].strip()) for x in arr),"EVIDENCE_SHAPE")
 need(arr[0]["id"]=="N" and arr[0]["kind"]=="native_label","NATIVE_NAME")
 aa=[x for x in arr if x["kind"]=="native_alias"];ii=[x for x in arr if x["kind"]=="reference_recipe_ingredient"]
 need(len(arr)==1+len(aa)+len(ii) and arr==[arr[0]]+aa+ii and len(ii)<=5,"SOURCE_SPAN_SCOPE")
 need([x["id"] for x in aa]==[f"A{i}" for i in range(1,len(aa)+1)] and [x["id"] for x in ii]==[f"I{i}" for i in range(1,len(ii)+1)],"ANCHOR_ORDER")
 return e
def project(e,opaque_id):
 need(re.fullmatch(r"rc_[0-9a-f]{32}",opaque_id) is not None,"OPAQUE_ID")
 m=messages(check_evidence(e))
 need(m[0]=={"role":"system","content":SYSTEM} and json.loads(m[1]["content"])==e,"MESSAGE_SCOPE")
 return {"case_id":opaque_id,"classification":CLASS,"task_type":"generate","messages":m}
def check_pack_projection(x):
 need(set(x)=={"case_id","classification","task_type","messages"} and x["classification"]==CLASS and x["task_type"]=="generate","RESTRICTED_PROJECTION")
 m=x["messages"];need(len(m)==2 and m[0]=={"role":"system","content":SYSTEM} and set(m[1])=={"role","content"} and m[1]["role"]=="user","PROMPT_SCOPE")
 need(project(json.loads(m[1]["content"]),x["case_id"])==x,"PROMPT_BYTES")
 return x
def chunks(ids):
 need(len(ids)==len(set(ids))==51,"CASE_CLOSURE")
 out=[];i=0
 for n in SIZES:out.append(ids[i:i+n]);i+=n
 need([len(x) for x in out]==list(SIZES) and sum(out,[])==ids,"CHUNK_CLOSURE")
 return out
def release_gate(*_args,**_kwargs):
 # This version has NO export/execute route. Approval must be recorded and
 # independently verified by a NEW versioned restricted-real transport contract.
 raise PermissionError("HOLD_RESTRICTED_EXTERNAL_PROCESSING_NOT_IMPLEMENTED_OR_AUTHORIZED")
def fence(c):
 # Audit hook is application-layer, not OS sandbox or general declassifier.
 allow={ROOT/p for p in c["pins"]}|{CONFIG,Path(__file__).resolve(),CHANNEL}
 for k,files in expected_batch_files().items():
  d=GEN/f"batch_{k:02d}";allow.add(d/"BatchReceipt.json");allow.update(d/n for n in files)
 state={"denied":0,"project_read_paths":set()}
 def deny():
  state["denied"]+=1;raise PermissionError("P12_LOCAL_ONLY_IO_DENIED")
 def hook(event,args):
  if event in ("subprocess.Popen","os.system","os.exec","os.posix_spawn","socket.connect","socket.bind","socket.getaddrinfo"):deny()
  if event!="open" or isinstance(args[0],int):return
  p=Path(os.fsdecode(args[0])).resolve();mode=args[1] or "";flags=args[2] or 0
  w=any(x in mode for x in "wax+") or flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND)
  if p.is_relative_to(ROOT):
   if w and p.is_relative_to(OUT):return
   if not w and (p in allow or p.is_relative_to(OUT)):
    state["project_read_paths"].add(str(p.relative_to(ROOT)));return
   deny()
  elif w:deny()
  elif not any(p.is_relative_to(Path(x)) for x in ("/usr","/lib","/lib64","/etc","/proc","/sys","/dev")):deny()
 sys.addaudithook(hook);return state
def local(c,ct,state):
 def jp(p):return read(p,c["pins"][str(p.relative_to(ROOT))])
 sr=jp(B/"query_source_projection_001/ProjectionReceipt.json");p=jp(B/"query_source_projection_001/PrivateSourceOnly51.json")
 need(sr["source_only_packet_sha256"]==ct["source_projection_packet_sha256"] and sr["reference_outputs_read"]==sr["target_ids_projected"]==0,"SOURCE_RECEIPT")
 need(p["reference_outputs_included"] is False and p["rank_hints_included"] is False and p["mapping_release"] is False,"SOURCE_SCOPE")
 rows=sorted(p["rows"],key=lambda x:(x["cohort"],x["source"]["review_id"]))
 need(len(rows)==len({x["source"]["review_id"] for x in rows})==51 and collections.Counter(x["cohort"] for x in rows)==COHORTS,"COHORT")
 need(len(p["budgets"])==len({(x["review_id"],x["scope"]) for x in p["budgets"]})==204,"BUDGET_CLOSURE")
 pre=jp(B/"p4_remote_real_preflight_001/PreflightReceipt.json")
 ds=jp(B/"p4_remote_real_preflight_001/PrivatePromptDigests51.json")
 need(pre["prompt_digest_sha256"]==c["pins"][str((B/"p4_remote_real_preflight_001/PrivatePromptDigests51.json").relative_to(ROOT))] and len(ds)==51,"DIGEST_CLOSURE")
 dix={x["review_id"]:x for x in ds}
 need(len(dix)==51 and set(dix)=={r["source"]["review_id"] for r in rows},"DIGEST_BINDING")
 gen=jp(GEN/"GenerationReceipt.json");fr=jp(B/"p4_query_hypothesis_freeze_001/LLMQueryFreezeReceipt.json");vw=jp(B/"p4_query_hypothesis_freeze_001/PrivateLLMChannelViews51.json")
 need(gen["model_generation_calls"]==51 and gen["generation_retries"]==gen["reference_outputs_read"]==gen["target_inputs_read"]==0 and fr["cases"]==51,"GENERATION_RECEIPT")
 need(fr["generation_receipt_sha256"]==c["pins"][str((GEN/"GenerationReceipt.json").relative_to(ROOT))] and fr["batch_receipt_sha256"]==gen["batch_receipt_sha256"] and fr["private_views_sha256"]==c["pins"][str((B/"p4_query_hypothesis_freeze_001/PrivateLLMChannelViews51.json").relative_to(ROOT))],"FREEZE_BINDING")
 need(vw["budgets"]==p["budgets"] and vw["reference_outputs_included"] is False and len(vw["rows"])==51,"VIEWS_SCOPE")
 vix={x["review_id"]:x for x in vw["rows"]};need(len(vix)==51 and set(vix)==set(dix),"VIEWS_CASES")
 orig=[];record_pins={};pos=0
 for k,files in expected_batch_files().items():
  d=GEN/f"batch_{k:02d}";br=read(d/"BatchReceipt.json",gen["batch_receipt_sha256"][str(k)])
  need(br["batch"]==k and br["status"]=="PASS_SOURCE_ONLY_BATCH_FREEZE" and br["reference_outputs_read"]==br["target_inputs_read"]==0 and set(br["case_file_hashes"])==set(files),"BATCH_CLOSURE")
  record_pins[str((d/"BatchReceipt.json").relative_to(ROOT))]=gen["batch_receipt_sha256"][str(k)]
  for fn in files:
   h=br["case_file_hashes"][fn];x=read(d/fn,h);record_pins[str((d/fn).relative_to(ROOT))]=h
   row=rows[pos];s=row["source"];co=row["cohort"];pos+=1
   rid=s["review_id"];ev=check_evidence(evidence(s));z=dix[rid];v=vix[rid]
   need(x["review_id"]==rid and x["cohort"]==co and x["evidence"]==ev and x["source_ref"]==s["source_ref"] and x["source_artifact_sha256"]==s["artifact_sha256"],"HISTORICAL_EVIDENCE_MATCH")
   need(z["ordinal"]==pos and z["cohort"]==co and x["prompt_sha256"]==z["prompt_sha256"] and x["completion_sha256"]==sha(x["raw_completion"].encode()) and v["case_record_sha256"]==h,"HISTORICAL_RECORD_BINDING")
   need(v["source_ref"]==s["source_ref"] and v["source_artifact_sha256"]==s["artifact_sha256"] and v["views"]["O0"]==row["context"]["label_query"] and v["views"]["O1"]==row["context"]["context_query"],"ORIGINAL_VIEW_BINDING")
   try:
    hyp=validate(x["raw_completion"],ev);err=None
   except ValueError as ex:hyp=None;err=str(ex)
   need((err is None)==x["structure_valid"]==v["structure_valid"] and err==x["validation_error"],"BASELINE_VALIDATOR_RECONCILIATION")
   abst=not hyp or not hyp["identity"]
   need(bool(abst)==v["view_stats"]["identity_abstain"],"BASELINE_ABSTENTION")
   orig.append({"rid":rid,"cohort":co,"source_ref":s["source_ref"],"source_artifact_sha256":s["artifact_sha256"],"ordinal":pos,"historical_qwen_prompt_sha256":z["prompt_sha256"],"historical_case_sha256":h,"evidence":ev,"baseline_valid":err is None,"baseline_error":err,"baseline_abstain":bool(abst),"channels":{k:bool(hyp and hyp[k]) for k in CHANNELS}})
 need(len(orig)==51 and len(record_pins)==58,"HISTORICAL_CLOSURE")
 baseline={}
 for co,n in COHORTS.items():
  rr=[x for x in orig if x["cohort"]==co];cnt=collections.Counter(x["baseline_error"] for x in rr if x["baseline_error"])
  d={"cases":n,"valid":sum(x["baseline_valid"] for x in rr),"identity_abstain":sum(x["baseline_abstain"] for x in rr),**{k+"_nonempty":sum(x["channels"][k] for x in rr) for k in CHANNELS}}
  need(all(d[k]==fr["cohorts"][co][k] for k in d),"BASELINE_COHORT_RECONCILIATION");baseline[co]={**d,"validation_errors":dict(cnt)}
 profiles=jp(ROOT/"configs/model_gateway/Profiles_Frontier_v0.1.json")
 cat=jp(ROOT/"runs/model_gateway/P45-P11-FRONTIER-001/CatalogReceipt.json")
 ids={k:set(v["ids"]) if "ids" in v else {m["model"] for m in v["rows"]} for k,v in cat["catalogs"].items()}
 need(len(profiles)==3 and [x["profile_id"] for x in profiles]==["codex_61_sol_ultra","cursor_opus55_max","agy_neon_high"],"PROFILE_CLOSURE")
 for pr in profiles:
  name="cursor-agent" if pr["provider"]=="cursor" else pr["provider"];need(pr["model"] in ids[name],"PROFILE_NOT_CATALOGUED")
  if name=="codex":need(pr["reasoning_effort"] in next(x["supported_efforts"] for x in cat["catalogs"][name]["rows"] if x["model"]==pr["model"]),"EFFORT")
 need(not any("gpt-6.2-sol" in x for ss in ids.values() for x in ss),"CATALOG_CHANGED")
 projected=[];joins=[]
 for x in orig:
  oid="rc_"+secrets.token_hex(16)
  t=check_pack_projection(project(x["evidence"],oid));projected.append(t)
  joins.append({**{k:v for k,v in x.items() if k not in ("evidence","channels")},"opaque_case_id":oid,"messages_sha256":sha(canon(t["messages"]))})
 projected.sort(key=lambda t:t["case_id"]);joins.sort(key=lambda t:t["opaque_case_id"])
 need(len({x["case_id"] for x in projected})==51 and [x["case_id"] for x in projected]==[x["opaque_case_id"] for x in joins],"OPAQUE_JOIN")
 # Local-only projection and separate join are NOT a gateway dispatch pack.
 payload={"version":"P45-P12-LOCAL-MATCHED-MESSAGES-v0.1","classification":CLASS,"external_dispatch_authorized":False,"cases":projected}
 ix={"version":"P45-P12-PRIVATE-JOIN-v0.1","rows":joins,"not_for_provider":True}
 groups=chunks([x["case_id"] for x in projected])
 draft={"status":"LOCAL_PLAN_ONLY_NOT_EXECUTABLE","classification":CLASS,"external_dispatch_authorized":False,"profiles":profiles,"batch_sizes":list(SIZES),"planned_cases_per_profile":51,"max_proposed_calls":153,"batch_count":21,"case_chunks":groups,"primary_profile":"codex_61_sol_ultra","no_retry":True,"no_reference_to_provider":True,"no_rank_to_provider":True}
 need(state["denied"]==0,"IO_DENIAL")
 return payload,ix,draft,baseline,record_pins
def main():
 a=argparse.ArgumentParser();a.add_argument("--contract-sha",required=True);args=a.parse_args()
 need(socket.gethostname()=="node01" and ROOT==Path("/data/home/zcd/projects/NutriFoundation") and os.environ.get("CUDA_VISIBLE_DEVICES")=="","NODE_CPU_ONLY")
 c=read(CONFIG,args.contract_sha);need(c["status"]=="FROZEN_LOCAL_PREFLIGHT_ONLY" and c["runner_sha256"]==sha(Path(__file__).read_bytes()) and c["external_dispatch_authorized"] is False,"LOCAL_CONTRACT")
 ct=read(ROOT/"configs/udf/u3r2p2a2/A28P4LLMExperiment_v0.1.json",c["pins"]["configs/udf/u3r2p2a2/A28P4LLMExperiment_v0.1.json"])
 need(ct["no_external_dispatch"] and ct["cohorts"]==COHORTS and sha(SYSTEM.encode())==ct["prompt_sha256"],"UPSTREAM_CONTRACT")
 need(not OUT.exists(),"OUTPUT_EXISTS")
 state=fence(c)
 for p,h in c["pins"].items():need(sha(safe(ROOT/p).read_bytes())==h,"INPUT_PIN")
 payload,ix,draft,baseline,rpins=local(c,ct,state)
 need(state["denied"]==0,"IO_DENIAL")
 OUT.mkdir(mode=0o700)
 ph=put(OUT/"PrivateMatchedMessages51.json",payload);jh=put(OUT/"PrivateJoinIndex51.json",ix);dh=put(OUT/"PrivateProposedReplayPlan.json",draft)
 rec={"version":"P45-P12-LOCAL-PREFLIGHT-v0.1","status":"PASS_LOCAL_MATCHED_REPLAY_PREFLIGHT / HOLD_RESTRICTED_EXTERNAL_AUTHORIZATION_AND_TRANSPORT","contract_sha256":args.contract_sha,"private_messages_sha256":ph,"private_join_sha256":jh,"private_proposed_plan_sha256":dh,"cohorts":COHORTS,"cases":51,"historical_case_records_verified":51,"historical_batch_receipts_verified":7,"exact_original_evidence_message_matches":51,"historical_prompt_digest_binding_matches":51,"qwen_rendered_prompt_recomputed":False,"historical_qwen_structural_baseline":baseline,"fixed_scope_budgets":204,"proposed_profiles":3,"proposed_max_calls":153,"proposed_batch_count":21,"reference_payload_reads":0,"target_payload_reads":0,"historical_rank_payload_reads":0,"new_generation_calls":0,"new_embedding_calls":0,"application_io_denials":0,"private_source_rows_dispatched":0,"external_authorization_created":False,"gateway_taskpacks_created":0,"external_dispatch_authorized":False,"scientific_reference_qualified":False,"mapping_release":0,"pinned_inputs":len(c["pins"]),"historical_record_pins":rpins}
 h=put(OUT/"LocalPreflightReceipt.json",rec)
 print(json.dumps({k:v for k,v in rec.items() if k!="historical_record_pins"}|{"receipt_sha256":h},ensure_ascii=False))
if __name__=="__main__":main()
