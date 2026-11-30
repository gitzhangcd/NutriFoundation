#!/usr/bin/env python3
"""Restricted-real P45-P1.2 Codex adapter. Separate from public gateway.
Only source-only messages, fresh stdin-only subscription calls. No rank or
reference access, no hidden context/retention/billing attestation. Mac uses
client tool controls and observable event gate, not a proven OS sandbox.
"""
import argparse, hashlib, json, math, os, re, socket, subprocess, sys, time
from pathlib import Path
import gateway_v02 as g
V="P45-P12-RESTRICTED-CODEX-v0.1"
NODE=g.NODE;MAC=g.MAC
BASE=NODE/"runs/model_gateway/P45-P12-EXEC-001"
LOCAL=NODE/"runs/model_gateway/P45-P12-MATCHED-001"
MACBASE=MAC/"restricted_p45p12_001"
CONFIG=NODE/"configs/model_gateway/A28P45P12RestrictedCodex_v0.1.json"
CODE="src/model_gateway/restricted_codex_v01.py"
CLASS="RESTRICTED_REAL_SOURCE";SYN="PUBLIC_SYNTHETIC"
SYS_SHA="5da46678c13a04491e7bfeed955322513d83033913105950b4456eccb3b3b874"
GATEWAY_SHA="9a869dea70225edfe6078d9721a77d1c59d4a8c36fa69605e91b9f6f67b655d8"
CAT_SHA="919291e1ca1370ccdaead6fe971c3a7352832af447c379fa85a2d26d90e6e8c8"
MODEL="gpt-6.1-sol";EFFORT="ultra";PROFILE="codex_61_sol_ultra";CLI_VERSION="codex-cli 0.163.0"
FLAGS=("shell_tool","skill_search","skill_mcp_dependency_install","tool_suggest","sleep_tool")
SMOKE="P45-P12-CODEX-SMOKE-001"
OK="CLI_COMPLETED_UNATTESTED"
STATUSES={OK,"CLI_FAILED","CLI_TIMEOUT","CLI_OUTPUT_UNREADABLE","CLI_TOOL_OR_EVENT_HOLD"}
TOP_EVENTS={"thread.started","turn.started","turn.completed","item.started","item.updated","item.completed"}
ITEMS={"reasoning","agent_message"}
def need(ok,code):g.need(ok,code)
def sha(p):return g.digest(Path(p).read_bytes())
def own_sha():return sha(Path(__file__))
def valid_hash(x):return isinstance(x,str) and re.fullmatch(r"[0-9a-f]{64}",x) is not None
def bname(x):return x==SMOKE or re.fullmatch(r"P45-P12-CODEX-B0[1-7]",x) is not None
def bdir(base,b):
 need(bname(b),"BATCH_SCOPE")
 p=base/"batches"/b
 need(not p.is_symlink() and not p.parent.is_symlink() and not base.is_symlink(),"SYMLINK")
 return p
def check_case(c,classification):
 need(set(c)=={"case_id","classification","task_type","messages"} and c["classification"]==classification and c["task_type"]=="generate","CASE_FIELDS")
 need((classification==CLASS and re.fullmatch(r"rc_[0-9a-f]{32}",c["case_id"])) or (classification==SYN and c["case_id"]=="smoke_oat"),"CASE_CLASS_ID")
 m=c["messages"];need(isinstance(m,list) and len(m)==2 and all(set(x)=={"role","content"} and isinstance(x["content"],str) for x in m),"MESSAGES")
 need(m[0]["role"]=="system" and g.digest(m[0]["content"].encode())==SYS_SHA and m[1]["role"]=="user","PROMPT_SYSTEM")
 e=json.loads(m[1]["content"]);need(set(e)=={"source_role","evidence"} and e["source_role"] in ("food ingredient","reference recipe dish"),"EVIDENCE_FIELDS")
 arr=e["evidence"];need(isinstance(arr,list) and arr and all(set(x)=={"id","kind","text"} and isinstance(x["text"],str) and bool(x["text"].strip()) for x in arr),"EVIDENCE_SHAPE")
 need(arr[0]["id"]=="N" and arr[0]["kind"]=="native_label","NATIVE_NAME")
 aa=[x for x in arr if x["kind"]=="native_alias"];ii=[x for x in arr if x["kind"]=="reference_recipe_ingredient"]
 need(arr==[arr[0]]+aa+ii and len(ii)<=5 and [x["id"] for x in aa]==[f"A{i}" for i in range(1,len(aa)+1)] and [x["id"] for x in ii]==[f"I{i}" for i in range(1,len(ii)+1)],"ANCHORS")
 need(m[1]["content"]==json.dumps(e,ensure_ascii=False,separators=(",",":")) and len(m[1]["content"].encode())<=24000 and c["case_id"] not in m[1]["content"],"EXACT_MINIMIZED_JSON")
 return c
def frame(m):
 return ("Execute the following sealed source-only task as text only. "
         "Do not use tools, files, terminal, network, memory or prior sessions. "
         "Return only the requested model response.\nSYSTEM INSTRUCTIONS:\n"+m[0]["content"]+"\nUSER INPUT:\n"+m[1]["content"]).encode()
def pack(batch,cases,classification,chunk,auth_sha,qual_sha):
 need(bname(batch) and classification in (SYN,CLASS),"PACK_CLASS")
 need((batch==SMOKE and classification==SYN and chunk==0 and len(cases)==1 and auth_sha is None and qual_sha is None) or (classification==CLASS and batch==f"P45-P12-CODEX-B{chunk:02d}" and 1<=chunk<=7 and len(cases)==(3 if chunk==7 else 8) and valid_hash(auth_sha) and valid_hash(qual_sha)),"PACK_BATCH")
 rows=[]
 for c in cases:
  check_case(c,classification);body={**c,"messages_sha256":g.objhash(c["messages"]),"framed_prompt_sha256":g.digest(frame(c["messages"]))}
  rows.append({**body,"task_sha256":g.objhash(body)})
 need(len({x["case_id"] for x in rows})==len(rows),"DUPLICATE_CASE")
 return {"version":V,"batch_id":batch,"classification":classification,"chunk":chunk,"profile_id":PROFILE,"provider":"codex","model_requested":MODEL,"effort_requested":EFFORT,"cli_version":CLI_VERSION,"adapter_sha256":own_sha(),"catalog_sha256":CAT_SHA,"authorization_sha256":auth_sha,"qualification_sha256":qual_sha,"max_calls":len(rows),"no_retry":True,"prompt_in_argv":False,"paid_api_fallback":False,"tasks":rows}
def check_pack(p):
 need(isinstance(p,dict),"PACK_TYPE")
 cases=[{k:x[k] for k in ("case_id","classification","task_type","messages")} for x in p["tasks"]]
 need(p==pack(p["batch_id"],cases,p["classification"],p["chunk"],p["authorization_sha256"],p["qualification_sha256"]),"PACK_BINDING")
 return p
def approval(p,ph):
 return {"version":V,"batch_id":p["batch_id"],"pack_sha256":ph,"classification":p["classification"],"authorization_sha256":p["authorization_sha256"],"qualification_sha256":p["qualification_sha256"],"approved_task_hashes":[t["task_sha256"] for t in p["tasks"]],"max_calls":p["max_calls"],"no_retry":True,"no_paid_api_fallback":True,"stdin_only":True,"no_tools_requested":True}
def check_approval(p,ph,a,ah):
 check_pack(p);need(g.objhash(p)==ph and a==approval(p,ph) and g.objhash(a)==ah,"APPROVAL_BINDING")
def feature_args():
 a=[]
 for f in FLAGS:a+=["--disable",f]
 return a+["-c",'web_search="disabled"','-c',"mcp_servers={}"]
def command(binary,final):
 return [binary,"--ask-for-approval","never"]+feature_args()+["exec","--model",MODEL,"-c",'model_reasoning_effort="ultra"',"-c",'model_provider="openai"',"--sandbox","read-only","--skip-git-repo-check","--ephemeral","--ignore-user-config","--json","--output-last-message",str(final),"-"]
def check_events(stdout):
 # Never export event text or reasoning. Count only observed types.
 seen={};items={};bad=0;turns=0;finals=0
 if len(stdout)>2_000_000:return {"top_counts":{},"item_counts":{},"unadmitted_events":1,"completed_turns":0,"completed_messages":0}
 for line in stdout.splitlines():
  if not line.strip():continue
  try:e=json.loads(line)
  except (ValueError,UnicodeError):bad+=1;continue
  if not isinstance(e,dict):bad+=1;continue
  k=e.get("type")
  if k not in TOP_EVENTS:bad+=1;continue
  seen[k]=seen.get(k,0)+1
  if k=="turn.completed":turns+=1
  if k.startswith("item."):
   it=e.get("item")
   if not isinstance(it,dict) or it.get("type") not in ITEMS:bad+=1;continue
   t=it["type"];items[t]=items.get(t,0)+1
   if k=="item.completed" and t=="agent_message":finals+=1
 return {"top_counts":seen,"item_counts":items,"unadmitted_events":bad,"completed_turns":turns,"completed_messages":finals}
def admitted(ev):return ev["unadmitted_events"]==0 and ev["completed_turns"]==1 and ev["completed_messages"]>=1
def check_cli(binary,work):
 env=g.env_for_cli()
 x=subprocess.run([binary,"--version"],env=env,cwd=work,capture_output=True,timeout=15)
 need(x.returncode==0 and x.stdout.decode().strip()==CLI_VERSION,"CLI_VERSION_DRIFT")
 x=subprocess.run([binary,"login","status"],env=env,cwd=work,capture_output=True,timeout=15)
 need(x.returncode==0 and b"Logged in using ChatGPT" in x.stdout+x.stderr,"SUBSCRIPTION_LOGIN")
 x=subprocess.run([binary]+feature_args()+["features","list"],env=env,cwd=work,capture_output=True,text=True,timeout=25)
 need(x.returncode==0,"FEATURE_OVERRIDE_FAILED")
 observed={}
 for line in x.stdout.splitlines():
  z=line.strip().split()
  if z and z[0] in FLAGS and z[-1] in ("true","false"):observed[z[0]]=z[-1]
 need(observed=={f:"false" for f in FLAGS},"FEATURE_OVERRIDE_DRIFT")
 return observed
def run_one(t,ph,ah,runroot,binary):
 work=runroot/t["case_id"];need(not work.exists(),"ALREADY_RESERVED_NO_RETRY");work.mkdir(mode=0o700)
 w=work/"workspace";w.mkdir(mode=0o700);final=work/"LastMessage.txt";argv=command(binary,final)
 inp=frame(t["messages"]);need(g.digest(inp)==t["framed_prompt_sha256"] and argv[-1]=="-" and all(inp.decode()!=x for x in argv),"STDIN_BINDING")
 g.seal(work/"DispatchIntent.json",{"version":V,"case_id":t["case_id"],"task_sha256":t["task_sha256"],"pack_sha256":ph,"approval_sha256":ah,"prompt_transport":"STDIN","no_retry":True})
 start=time.monotonic();raw="";rc=None;status="CLI_FAILED";meta={"stdout_sha256":None,"stderr_sha256":None,"diagnostic_class":None,"event_summary":None,"final_file_sha256":None}
 try:
  proc=subprocess.run(argv,input=inp,cwd=w,env=g.env_for_cli(),capture_output=True,timeout=300,check=False);rc=proc.returncode
  meta.update(stdout_sha256=g.digest(proc.stdout),stderr_sha256=g.digest(proc.stderr),diagnostic_class=g.diagnostic_class(proc.stdout,proc.stderr,rc),event_summary=check_events(proc.stdout))
  if final.is_file() and not final.is_symlink() and final.stat().st_size<=64000:meta["final_file_sha256"]=sha(final)
  if rc==0:
   if not admitted(meta["event_summary"]):status="CLI_TOOL_OR_EVENT_HOLD"
   else:
    need(meta["final_file_sha256"] is not None,"FINAL_MISSING")
    raw=final.read_bytes().decode();need(bool(raw.strip()) and len(raw.encode())<=64000,"FINAL_EMPTY")
    status=OK
 except subprocess.TimeoutExpired:status="CLI_TIMEOUT";meta["diagnostic_class"]="CLIENT_TIMEOUT"
 except (OSError,UnicodeError,ValueError,TypeError):status="CLI_OUTPUT_UNREADABLE";raw="";meta["diagnostic_class"]="RESPONSE_OR_ADMISSION_ERROR"
 if status!=OK:raw=""
 r={"version":V,"case_id":t["case_id"],"task_sha256":t["task_sha256"],"messages_sha256":t["messages_sha256"],"framed_prompt_sha256":t["framed_prompt_sha256"],"pack_sha256":ph,"approval_sha256":ah,"model_requested":MODEL,"effort_requested":EFFORT,"model_reported":None,"actual_backend_identity_verified":False,"effective_decoding":None,"billing_amount":None,"billing_visibility":"UNAVAILABLE","runtime_seconds":round(time.monotonic()-start,3),"process_returncode":rc,"status":status,"raw_response":raw,"raw_response_sha256":g.digest(raw.encode()),"metadata":meta}
 g.seal(work/"ResponseEnvelope.json",r);return r
def check_bundle(p,ph,a,ah,b):
 check_approval(p,ph,a,ah)
 need(set(b)=={"version","batch_id","pack_sha256","approval_sha256","responses","response_count","feature_overrides"} and b["version"]==V and b["batch_id"]==p["batch_id"] and b["pack_sha256"]==ph and b["approval_sha256"]==ah and b["feature_overrides"]=={f:"false" for f in FLAGS},"BUNDLE_HEADER")
 rr=b["responses"];need(isinstance(rr,list) and 1<=len(rr)==b["response_count"]<=len(p["tasks"]),"BUNDLE_LENGTH")
 for i,(r,t) in enumerate(zip(rr,p["tasks"])):
  need(set(r)=={"version","case_id","task_sha256","messages_sha256","framed_prompt_sha256","pack_sha256","approval_sha256","model_requested","effort_requested","model_reported","actual_backend_identity_verified","effective_decoding","billing_amount","billing_visibility","runtime_seconds","process_returncode","status","raw_response","raw_response_sha256","metadata"},"RESPONSE_FIELDS")
  need(all(r[k]==t[k] for k in ("case_id","task_sha256","messages_sha256","framed_prompt_sha256")) and r["version"]==V and r["pack_sha256"]==ph and r["approval_sha256"]==ah and r["model_requested"]==MODEL and r["effort_requested"]==EFFORT,"RESPONSE_BIND")
  need(r["model_reported"] is None and r["actual_backend_identity_verified"] is False and r["effective_decoding"] is None and r["billing_amount"] is None and r["billing_visibility"]=="UNAVAILABLE","FALSE_ATTESTATION")
  need(isinstance(r["runtime_seconds"],(int,float)) and math.isfinite(r["runtime_seconds"]) and r["runtime_seconds"]>=0 and r["status"] in STATUSES and isinstance(r["raw_response"],str) and len(r["raw_response"].encode())<=64000 and r["raw_response_sha256"]==g.digest(r["raw_response"].encode()),"RESPONSE_STATUS")
  if r["status"]==OK:
   need(r["process_returncode"]==0 and bool(r["raw_response"].strip()) and admitted(r["metadata"]["event_summary"]) and r["metadata"]["final_file_sha256"]==r["raw_response_sha256"],"SUCCESS_GATE")
  else:need(i==len(rr)-1 and r["raw_response"]=="","FAILED_TERMINAL")
 if len(rr)<len(p["tasks"]):need(rr[-1]["status"]!=OK,"SILENT_MISSING_CASES")
 return b
def contract(pin):
 need(valid_hash(pin),"CONTRACT_SHA")
 c=g.read(CONFIG,pin);need(c["version"]==V and c["adapter_sha256"]==own_sha() and c["status"]=="FROZEN_RESTRICTED_CODEX_ONLY","CONTRACT_BINDING")
 for f,h in c["pins"].items():need(sha(NODE/f)==h,"INPUT_PIN")
 return c
def owner_auth(c,cpin,qual_sha):
 return {"version":V,"status":"OWNER_AUTHORIZED_MINIMIZED_REAL_FOOD_SOURCE_PROCESSING","scope":"P1.2 only: 51 existing food labels, aliases, first five reference recipe ingredients and role/evidence anchors via Mac existing Codex/AGY/Cursor subscriptions; at most153; no reference answers, historical ranks, expert Gold or other research data; no extra paid API fallback","owner_confirmation":"可以的，我确认授权","data_rights_owner_affirmed":True,"authorization_source":"Current conversation confirmation of immediately preceding specific P1.2 authorization request","contract_sha256":cpin,"projection_sha256":c["projection_sha256"],"local_plan_sha256":c["local_plan_sha256"],"local_preflight_sha256":c["local_preflight_sha256"],"allowed_profiles":c["proposed_profiles"],"overall_call_ceiling":153,"this_adapter_qualified_profile":PROFILE,"this_adapter_call_ceiling":51,"qualification_sha256":qual_sha,"other_profiles_transport_hold":True,"paid_api_fallback":False,"no_reference_rank_gold_transfer":True,"provider_retention_and_billing_independently_verified":False,"external_transfer_scope":"approved minimum source evidence only"}
def load_real_gate(c,cpin):
 q=BASE/"TransportQualificationReceipt.json";qh=sha(q);qr=g.read(q,qh)
 need(qr["status"]=="PASS_SYNTHETIC_CODEX_STDIN_ROUNDTRIP_AND_EVENT_GATE" and qr["contract_sha256"]==cpin and qr["adapter_sha256"]==own_sha(),"QUALIFICATION_GATE")
 ap=BASE/"OwnerAuthorization.json";ah=sha(ap);a=g.read(ap,ah)
 need(a==owner_auth(c,cpin,qh),"OWNER_AUTHORIZATION")
 return ah,qh
def load_local(c):
 x=g.read(LOCAL/"PrivateMatchedMessages51.json",c["projection_sha256"]);p=g.read(LOCAL/"PrivateProposedReplayPlan.json",c["local_plan_sha256"])
 need(x["classification"]==CLASS and x["external_dispatch_authorized"] is False and p["external_dispatch_authorized"] is False and p["max_proposed_calls"]==153 and p["batch_sizes"]==[8,8,8,8,8,8,3],"LOCAL_PROJECTION_SCOPE")
 by={z["case_id"]:check_case(z,CLASS) for z in x["cases"]}
 need(len(by)==51 and sum(p["case_chunks"],[])==[z["case_id"] for z in x["cases"]] and len(set(sum(p["case_chunks"],[])))==51,"LOCAL_CASE_CLOSURE")
 return by,p
def read_batch(base,b,ph,ah):
 p=bdir(base,b);pack_=g.read(p/"TaskPack.json",ph);a=g.read(p/"Approval.json",ah);check_approval(pack_,ph,a,ah);need(pack_["batch_id"]==b,"BATCH_NAME");return p,pack_,a
def node_gate(c,cpin,p):
 if p["classification"]==SYN:
  cases=g.read(NODE/"configs/model_gateway/P4SyntheticCases_v0.1.json",c["pins"]["configs/model_gateway/P4SyntheticCases_v0.1.json"])
  one=[x for x in cases if x["case_id"]=="oat_drink"];need(len(one)==1,"SMOKE_FIXTURE")
  expected=pack(SMOKE,[{**one[0],"case_id":"smoke_oat"}],SYN,0,None,None)
 else:
  ah,qh=load_real_gate(c,cpin);by,plan=load_local(c);i=p["chunk"]
  expected=pack(p["batch_id"],[by[z] for z in plan["case_chunks"][i-1]],CLASS,i,ah,qh)
 need(expected==p,"SOURCE_PROJECTION_BINDING")
def seal_batch(p):
 d=bdir(BASE,p["batch_id"]);need(not d.exists(),"BATCH_EXISTS");d.parent.mkdir(mode=0o700,parents=True,exist_ok=True);d.mkdir(mode=0o700)
 ph=g.seal(d/"TaskPack.json",p);a=approval(p,ph);ah=g.seal(d/"Approval.json",a)
 return {"batch":p["batch_id"],"pack_sha256":ph,"approval_sha256":ah,"calls":p["max_calls"]}
def ssh_cmd(op,b,ph,ah,cpin,extra=""):
 need(bname(b) and all(valid_hash(x) for x in (ph,ah,cpin)),"REMOTE_ARGS")
 return g.SSH+[g.GUARD+"umask 077; export PYTHONDONTWRITEBYTECODE=1 CUDA_VISIBLE_DEVICES=''; /usr/bin/python3 -B "+CODE+" "+op+" --batch "+b+" --pack-sha "+ph+" --approval-sha "+ah+" --contract-sha "+cpin+extra]
def main():
 ap=argparse.ArgumentParser();sub=ap.add_subparsers(dest="op",required=True)
 for name in ("prepare-smoke","qualify","authorize","prepare-real","export","pull","live","push","receive"):
  a=sub.add_parser(name);a.add_argument("--contract-sha",required=True)
  if name in ("export","pull","live","push","receive"):
   a.add_argument("--batch",required=True);a.add_argument("--pack-sha",required=True);a.add_argument("--approval-sha",required=True)
  if name=="receive":a.add_argument("--bundle-sha",required=True)
  if name=="prepare-real":a.add_argument("--chunk",required=True,type=int)
  if name=="authorize":a.add_argument("--owner-confirmation-observed",action="store_true")
 args=ap.parse_args();os.umask(0o077)
 mac=args.op in ("pull","live","push");g.root_check("mac" if mac else "node")
 need(sha(Path(g.__file__))==GATEWAY_SHA,"GATEWAY_PIN")
 need(valid_hash(args.contract_sha),"CONTRACT_SHA")
 c=None if mac else contract(args.contract_sha)
 if args.op=="prepare-smoke":
  need(not BASE.exists(),"EXEC_ROOT_EXISTS");BASE.mkdir(mode=0o700)
  cases=g.read(NODE/"configs/model_gateway/P4SyntheticCases_v0.1.json",c["pins"]["configs/model_gateway/P4SyntheticCases_v0.1.json"]);one=[x for x in cases if x["case_id"]=="oat_drink"];need(len(one)==1,"SMOKE_FIXTURE")
  p=pack(SMOKE,[{**one[0],"case_id":"smoke_oat"}],SYN,0,None,None)
  print(json.dumps({"status":"SMOKE_PREPARED",**seal_batch(p)}));return
 if args.op=="qualify":
  d=bdir(BASE,SMOKE);ph=sha(d/"TaskPack.json");ah=sha(d/"Approval.json");_,p,a=read_batch(BASE,SMOKE,ph,ah);node_gate(c,args.contract_sha,p)
  bp=d/"ResponseBundle.json";bh=sha(bp);b=check_bundle(p,ph,a,ah,g.read(bp,bh));r=b["responses"][0];need(r["status"]==OK,"SMOKE_FAILED")
  sys.path.insert(0,str(NODE/"src/u3r2p2a2"));from a28_p4_channels import validate
  h=validate(r["raw_response"],json.loads(p["tasks"][0]["messages"][1]["content"]));need(bool(h["identity"]),"SMOKE_STRUCTURE")
  z={"version":V,"status":"PASS_SYNTHETIC_CODEX_STDIN_ROUNDTRIP_AND_EVENT_GATE","contract_sha256":args.contract_sha,"adapter_sha256":own_sha(),"catalog_sha256":CAT_SHA,"smoke_pack_sha256":ph,"smoke_bundle_sha256":bh,"structure_valid":True,"event_summary":r["metadata"]["event_summary"],"feature_overrides":b["feature_overrides"],"runtime_seconds":r["runtime_seconds"],"provider_retention_independently_verified":False}
  print(json.dumps({**z,"qualification_sha256":g.seal(BASE/"TransportQualificationReceipt.json",z)}));return
 if args.op=="authorize":
  need(args.owner_confirmation_observed,"EXPLICIT_OWNER_CONFIRMATION_REQUIRED");qh=sha(BASE/"TransportQualificationReceipt.json")
  qr=g.read(BASE/"TransportQualificationReceipt.json",qh);need(qr["status"]=="PASS_SYNTHETIC_CODEX_STDIN_ROUNDTRIP_AND_EVENT_GATE" and qr["contract_sha256"]==args.contract_sha and qr["adapter_sha256"]==own_sha(),"QUALIFICATION_GATE")
  auth=owner_auth(c,args.contract_sha,qh);h=g.seal(BASE/"OwnerAuthorization.json",auth)
  print(json.dumps({"status":auth["status"],"authorization_sha256":h,"overall_ceiling":153,"qualified_codex_ceiling":51,"other_profiles_hold":True}));return
 if args.op=="prepare-real":
  i=args.chunk;need(1<=i<=7,"CHUNK");auth,qual=load_real_gate(c,args.contract_sha);by,plan=load_local(c)
  for j in range(1,i):
   n=f"P45-P12-CODEX-B{j:02d}";d=bdir(BASE,n);ph=sha(d/"TaskPack.json");ah=sha(d/"Approval.json");_,pp,aa=read_batch(BASE,n,ph,ah);node_gate(c,args.contract_sha,pp)
   z=check_bundle(pp,ph,aa,ah,g.read(d/"ResponseBundle.json"))
   need(len(z["responses"])==pp["max_calls"] and all(r["status"]==OK for r in z["responses"]),"PRIOR_CHUNK_NOT_COMPLETE")
  p=pack(f"P45-P12-CODEX-B{i:02d}",[by[z] for z in plan["case_chunks"][i-1]],CLASS,i,auth,qual)
  print(json.dumps({"status":"AUTHORIZED_CHUNK_PREPARED",**seal_batch(p)}));return
 b=args.batch;ph=args.pack_sha;ah=args.approval_sha
 need(bname(b) and valid_hash(ph) and valid_hash(ah),"BATCH_ARGS")
 if args.op=="export":
  d,p,a=read_batch(BASE,b,ph,ah);node_gate(c,args.contract_sha,p)
  z={"version":V,"batch_id":b,"pack_sha256":ph,"approval_sha256":ah,"contract_sha256":args.contract_sha,"same_sealed_bytes_retransfer_only":True}
  f=d/"ExportIntent.json"
  if f.exists():need(g.read(f)==z,"EXPORT_CONFLICT")
  else:g.seal(f,z)
  sys.stdout.buffer.write(g.canon({"pack":p,"approval":a}));return
 if args.op=="pull":
  d=bdir(MACBASE,b);need(not d.exists(),"MAC_BATCH_EXISTS")
  q=subprocess.run(ssh_cmd("export",b,ph,ah,args.contract_sha),capture_output=True,timeout=35,check=True)
  x=g.load_bytes(q.stdout);need(set(x)=={"pack","approval"},"EXPORT_SHAPE");p=x["pack"];a=x["approval"];check_approval(p,ph,a,ah)
  d.parent.mkdir(mode=0o700,parents=True,exist_ok=True);d.mkdir(mode=0o700);need(g.seal(d/"TaskPack.json",p)==ph and g.seal(d/"Approval.json",a)==ah,"MAC_HASH")
  print(json.dumps({"status":"PASS_RESTRICTED_ADMITTED_SSH_PULL","batch":b,"cases":p["max_calls"],"pack_sha256":ph}));return
 if args.op=="live":
  d,p,a=read_batch(MACBASE,b,ph,ah);need(not (d/"live").exists() and not (d/"ResponseBundle.json").exists(),"LIVE_RESERVED_NO_RETRY")
  binary=g.safe_binary("codex");pre=d/"preflight_workspace";need(not pre.exists(),"PREFLIGHT_RESERVED");pre.mkdir(mode=0o700);flags=check_cli(binary,pre)
  runroot=d/"live";runroot.mkdir(mode=0o700);rr=[]
  for t in p["tasks"]:
   r=run_one(t,ph,ah,runroot,binary);rr.append(r);print(json.dumps({"batch":b,"attempts":len(rr),"status":r["status"],"seconds":r["runtime_seconds"]}),flush=True)
   if r["status"]!=OK:break
  x={"version":V,"batch_id":b,"pack_sha256":ph,"approval_sha256":ah,"responses":rr,"response_count":len(rr),"feature_overrides":flags}
  check_bundle(p,ph,a,ah,x)
  print(json.dumps({"status":"RESPONSE_BUNDLE_SEALED","batch":b,"count":len(rr),"bundle_sha256":g.seal(d/"ResponseBundle.json",x)}));return
 if args.op=="push":
  d,p,a=read_batch(MACBASE,b,ph,ah);f=d/"ResponseBundle.json";raw=f.read_bytes();bh=g.digest(raw);check_bundle(p,ph,a,ah,g.load_bytes(raw))
  r=subprocess.run(ssh_cmd("receive",b,ph,ah,args.contract_sha," --bundle-sha "+bh),input=raw,capture_output=True,timeout=35,check=True);z=g.load_bytes(r.stdout);need(z["bundle_sha256"]==bh,"RETURN_ACK");print(json.dumps(z));return
 if args.op=="receive":
  d,p,a=read_batch(BASE,b,ph,ah);node_gate(c,args.contract_sha,p);need((d/"ExportIntent.json").is_file(),"EXPORT_INTENT_REQUIRED")
  raw=sys.stdin.buffer.read(g.MAX_PAYLOAD+1);bh=g.digest(raw);need(bh==args.bundle_sha and valid_hash(args.bundle_sha),"RETURN_HASH")
  x=check_bundle(p,ph,a,ah,g.load_bytes(raw));f=d/"ResponseBundle.json"
  if f.exists():need(sha(f)==bh and not f.is_symlink(),"RETURN_CONFLICT")
  else:g.seal(f,raw)
  print(json.dumps({"status":"PASS_RESTRICTED_SSH_RETURN","batch":b,"bundle_sha256":bh,"responses":x["response_count"]}));return
if __name__=="__main__":
 try:main()
 except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError,AttributeError) as e:
  # Never print payload or provider error messages.
  msg=str(e) if isinstance(e,ValueError) and re.fullmatch(r"[A-Z0-9_]+",str(e)) else type(e).__name__
  print("HOLD_"+msg,file=sys.stderr);raise SystemExit(2)
