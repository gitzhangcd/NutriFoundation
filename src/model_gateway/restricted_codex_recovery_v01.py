#!/usr/bin/env python3
"""A1-R1: independently authorized scope already confirmed; recovery only.
A terminal timeout remains one consumed attempt. New batches may include
only never-dispatched cases, with original prompt, model, effort and command.
No old contract/receipt changes, no retry, no rank/reference/target access.
"""
import argparse,collections,json,math,os,re,subprocess,sys,time
from pathlib import Path
import restricted_codex_v01 as m
g=m.g
V="P45-P12-A1-RECOVERY-v0.1"
CP="58b0b54274b1a1bf25f1e25d5e9998c06ffca869f47ce4fc3614a53fa1ac3900"
BASE=m.NODE/"runs/model_gateway/P45-P12-RECOVERY-001"
MACBASE=m.MAC/"restricted_p45p12_recovery_001"
CT=m.NODE/"configs/model_gateway/A28P45P12RecoveryCodex_v0.1.json"
CODE="src/model_gateway/restricted_codex_recovery_v01.py"
SMOKE="P45-P12-R1-SMOKE-001"
SIZES=(6,8,8,8,3)
OLD=(
 ("P45-P12-CODEX-B01","cdf79423d131b7afeca93c212857bbf675703bcf21a3bcd3cccdab93557c6c6c","0f15cb94acefa08a1d38691251b3164f9857961559995600ca4759d20403f0c9","de111b509e2a9888a76ef7d7834aea064abbe6b0d9ce0795c5d4577ac7edeb71",8),
 ("P45-P12-CODEX-B02","134ebfe7ab54e73faf7f30bf976be74e9498b4160115eb3484641193656ba4eb","566723fb74af63c5da0f9df9f407d8fd651b78956d66e45c1ba94fcfe4ad1c51","ee7774a1e03358d5a5d20f0ed5c6d9bb92e088540b435cc9d42399e3d7f3762d",8),
 ("P45-P12-CODEX-B03","b5cb09e014bdfee2ccb438eb5b01850c452c092b81e9de41402bc1dc469b949a","075999839c292c8d0529a736a6753cf1a96619986d329974a368a99ab2b45b72","fd13261f11cdea3da1fd122c26c2a010bab42c053c79968c4861c64bcececbe6",2))
AUDIT="a279dd3e0f5e8114d4f700793fc430bd0f83434e76bf8ee5866deaf25ab3539d"
AUTH="0feed0f38f2d986970ed9ca2d722923f19e4e6af2435b807c72b8d6f1103377e"
PREFLIGHT="0132d01e4401835e325e071b417692ebf477433309b003957ae5bfd2e7b01ee7"
def need(x,c):m.need(x,c)
def own_sha():return m.sha(Path(__file__))
def name_ok(b):return isinstance(b,str) and (b==SMOKE or re.fullmatch(r"P45-P12-R1-B0[1-5]",b) is not None)
def bdir(root,b):
 need(name_ok(b),"BATCH_NAME")
 d=root/"batches"/b;need(not d.is_symlink() and not d.parent.is_symlink() and not root.is_symlink(),"SYMLINK");return d
def complement(chunks,attempted):
 ordered=sum(chunks,[])
 need([len(x) for x in chunks]==[8,8,8,8,8,8,3] and len(ordered)==len(set(ordered))==51,"ORIGINAL_CLOSURE")
 need(len(attempted)==len(set(attempted))==18 and ordered[:18]==attempted,"ORIGINAL_ATTEMPT_PREFIX")
 groups=[chunks[2][2:]]+chunks[3:]
 need([len(x) for x in groups]==list(SIZES) and not set(sum(groups,[]))&set(attempted) and set(sum(groups,[]))|set(attempted)==set(ordered),"DISJOINT_RECOVERY")
 return groups
def contract(pin):
 need(m.valid_hash(pin),"CONTRACT_SHA")
 c=g.read(CT,pin);need(c["version"]==V and c["status"]=="FROZEN_UNATTEMPTED_ONLY_RECOVERY" and c["adapter_sha256"]==own_sha(),"CONTRACT")
 need(m.own_sha()==c["original_adapter_sha256"] and m.sha(Path(g.__file__))==m.GATEWAY_SHA,"ORIGINAL_CODE")
 return c
def original(c):
 oc=m.contract(CP);a,q=m.load_real_gate(oc,CP);need(a==AUTH,"OWNER_AUTH")
 by,p=m.load_local(oc)
 need({d.name for d in (m.BASE/"batches").iterdir() if d.is_dir()}=={m.SMOKE,*[x[0] for x in OLD]},"ORIGINAL_BATCH_CHANGED")
 attempted=[];statuses=[];pins=[]
 for b,ph,ah,bh,n in OLD:
  d,pack,ap=m.read_batch(m.BASE,b,ph,ah);m.node_gate(oc,CP,pack)
  z=m.check_bundle(pack,ph,ap,ah,g.read(d/"ResponseBundle.json",bh));need(len(z["responses"])==n,"OLD_COUNT")
  for t,r in zip(pack["tasks"],z["responses"]):
   attempted.append(t["case_id"]);statuses.append(r["status"])
  pins.append({"batch":b,"pack_sha256":ph,"approval_sha256":ah,"bundle_sha256":bh,"attempts":n})
 need(statuses==[m.OK]*17+["CLI_TIMEOUT"],"ORIGINAL_TERMINAL_STATES")
 need(z["responses"][-1]["metadata"]["diagnostic_class"]=="CLIENT_TIMEOUT","TIMEOUT_CLASS")
 ar=g.read(m.BASE/"audits/through_03/AuditReceipt.json",AUDIT);audit=g.read(m.BASE/"audits/through_03/PrivateCaseAudit.json",ar["private_case_audit_sha256"])
 need(ar["cases"]==18 and not ar["profile_complete"] and ar["metrics"]["ALL"]["not_attempted_or_not_returned"]==33 and [x["case_id"] for x in audit["rows"]]==attempted,"AUDIT_CLOSURE")
 need(ar["reference_payload_reads"]==ar["target_payload_reads"]==ar["rank_payload_reads"]==0,"OLD_SOURCE_ONLY")
 pf=g.read(m.BASE/"RecoveryPreflightReceipt.json",PREFLIGHT);need(pf["status"]=="PASS_EXISTING_CODEX_PROFILE_AND_LOCAL_CONTROLS" and pf["model_requested"]==m.MODEL and pf["effort_requested"]==m.EFFORT and pf["cli_version"]==m.CLI_VERSION and pf["model_calls"]==0 and pf["feature_overrides"]=={f:"false" for f in m.FLAGS},"RECOVERY_PREFLIGHT")
 groups=complement(p["case_chunks"],attempted)
 return by,p,{"version":V,"status":"FROZEN_RECOVERY_ONLY_NEVER_DISPATCHED","classification":m.CLASS,"original_contract_sha256":CP,"owner_authorization_sha256":a,"original_qualification_sha256":q,"projection_sha256":oc["projection_sha256"],"local_plan_sha256":oc["local_plan_sha256"],"original_audit_sha256":AUDIT,"original_batches":pins,"original_terminal_attempts":18,"original_successes":17,"original_timeout_count":1,"original_attempted_case_ids":attempted,"terminal_timeout_case_id":attempted[-1],"recovery_groups":groups,"recovery_max_calls":33,"total_primary_max_calls":51,"no_retry":True,"prior_failed_case_excluded":True,"model_requested":m.MODEL,"effort_requested":m.EFFORT,"preflight_sha256":PREFLIGHT,"original_job_terminal":"failed_exit_2","failure_cause_beyond_timeout_unknown":True,"paid_api_fallback":False,"no_reference_or_target_or_rank":True}
def taskpack(batch,cases,cls,chunk,plan_sha,qual_sha,cpin):
 need(name_ok(batch) and m.valid_hash(cpin) and m.valid_hash(plan_sha),"PACK_HASH")
 if cls==m.SYN:need(batch==SMOKE and chunk==0 and len(cases)==1 and qual_sha is None,"SMOKE_SCOPE")
 else:need(cls==m.CLASS and 1<=chunk<=5 and batch==f"P45-P12-R1-B{chunk:02d}" and len(cases)==SIZES[chunk-1] and m.valid_hash(qual_sha),"REAL_SCOPE")
 rows=[]
 for c in cases:
  m.check_case(c,cls);x={**c,"messages_sha256":g.objhash(c["messages"]),"framed_prompt_sha256":g.digest(m.frame(c["messages"]))};rows.append({**x,"task_sha256":g.objhash(x)})
 need(len({x["case_id"] for x in rows})==len(rows),"DUP_CASE")
 return {"version":V,"batch_id":batch,"classification":cls,"chunk":chunk,"profile_id":m.PROFILE,"provider":"codex","model_requested":m.MODEL,"effort_requested":m.EFFORT,"cli_version":m.CLI_VERSION,"adapter_sha256":own_sha(),"original_adapter_sha256":m.own_sha(),"contract_sha256":cpin,"plan_sha256":plan_sha,"owner_authorization_sha256":AUTH,"qualification_sha256":qual_sha,"max_calls":len(rows),"no_retry":True,"prompt_in_argv":False,"paid_api_fallback":False,"tasks":rows}
def checkpack(p):
 cs=[{k:t[k] for k in ("case_id","classification","task_type","messages")} for t in p["tasks"]]
 need(p==taskpack(p["batch_id"],cs,p["classification"],p["chunk"],p["plan_sha256"],p["qualification_sha256"],p["contract_sha256"]),"PACK_BIND")
 return p
def approval(p,ph):
 return {"version":V,"batch_id":p["batch_id"],"pack_sha256":ph,"plan_sha256":p["plan_sha256"],"owner_authorization_sha256":AUTH,"max_calls":p["max_calls"],"approved_task_hashes":[t["task_sha256"] for t in p["tasks"]],"stdin_only":True,"no_retry":True,"no_paid_api_fallback":True}
def checkapproval(p,ph,a,ah):
 checkpack(p);need(g.objhash(p)==ph and a==approval(p,ph) and g.objhash(a)==ah,"APPROVAL_BIND")
def checkbundle(p,ph,a,ah,b):
 checkapproval(p,ph,a,ah)
 need(set(b)=={"version","batch_id","pack_sha256","approval_sha256","responses","response_count","feature_overrides"} and b["version"]==V and b["batch_id"]==p["batch_id"] and b["pack_sha256"]==ph and b["approval_sha256"]==ah and b["feature_overrides"]=={f:"false" for f in m.FLAGS},"BUNDLE_HEADER")
 rr=b["responses"];need(isinstance(rr,list) and 1<=len(rr)==b["response_count"]<=len(p["tasks"]),"BUNDLE_COUNT")
 for i,(r,t) in enumerate(zip(rr,p["tasks"])):
  need(set(r)=={"version","case_id","task_sha256","messages_sha256","framed_prompt_sha256","pack_sha256","approval_sha256","model_requested","effort_requested","model_reported","actual_backend_identity_verified","effective_decoding","billing_amount","billing_visibility","runtime_seconds","process_returncode","status","raw_response","raw_response_sha256","metadata"},"RESPONSE_FIELDS")
  need(r["version"]==m.V and all(r[k]==t[k] for k in ("case_id","task_sha256","messages_sha256","framed_prompt_sha256")) and r["pack_sha256"]==ph and r["approval_sha256"]==ah and r["model_requested"]==m.MODEL and r["effort_requested"]==m.EFFORT,"RESPONSE_BIND")
  need(r["model_reported"] is None and r["actual_backend_identity_verified"] is False and r["effective_decoding"] is None and r["billing_amount"] is None and r["billing_visibility"]=="UNAVAILABLE","ATTESTATION")
  need(isinstance(r["runtime_seconds"],(float,int)) and math.isfinite(r["runtime_seconds"]) and r["runtime_seconds"]>=0 and r["status"] in m.STATUSES and isinstance(r["raw_response"],str) and len(r["raw_response"].encode())<=64000 and r["raw_response_sha256"]==g.digest(r["raw_response"].encode()),"RESPONSE_STATUS")
  if r["status"]==m.OK:need(r["process_returncode"]==0 and bool(r["raw_response"].strip()) and m.admitted(r["metadata"]["event_summary"]) and r["metadata"]["final_file_sha256"]==r["raw_response_sha256"],"EVENT_GATE")
  else:need(i==len(rr)-1 and r["raw_response"]=="","FAILED_TERMINAL")
 if len(rr)<len(p["tasks"]):need(rr[-1]["status"]!=m.OK,"MISSING_CASES")
 return b
def readbatch(root,b,ph,ah):
 d=bdir(root,b);p=g.read(d/"TaskPack.json",ph);a=g.read(d/"Approval.json",ah);checkapproval(p,ph,a,ah);need(p["batch_id"]==b,"BATCH_BIND");return d,p,a
def freeze(p):
 d=bdir(BASE,p["batch_id"]);need(not d.exists(),"BATCH_EXISTS");d.parent.mkdir(mode=0o700,parents=True,exist_ok=True);d.mkdir(mode=0o700)
 ph=g.seal(d/"TaskPack.json",p);ah=g.seal(d/"Approval.json",approval(p,ph))
 return {"batch":p["batch_id"],"pack_sha256":ph,"approval_sha256":ah,"calls":p["max_calls"]}
def loadplan(c):
 by,p,expect=original(c);f=BASE/"RecoveryPlan.json";h=m.sha(f);need(g.read(f,h)==expect,"PLAN_DRIFT");return by,expect,h
def smoke_cases(c):
 oc=m.contract(CP);rows=g.read(m.NODE/"configs/model_gateway/P4SyntheticCases_v0.1.json",oc["pins"]["configs/model_gateway/P4SyntheticCases_v0.1.json"]);x=[t for t in rows if t["case_id"]=="oat_drink"];need(len(x)==1,"SMOKE_FIXTURE");return [{**x[0],"case_id":"smoke_oat"}]
def qualification(c,cpin,plan_sha):
 f=BASE/"QualificationReceipt.json";qh=m.sha(f);q=g.read(f,qh)
 need(q["status"]=="PASS_RECOVERY_SYNTHETIC_STDIN_EVENT_ROUNDTRIP" and q["contract_sha256"]==cpin and q["plan_sha256"]==plan_sha and q["adapter_sha256"]==own_sha(),"QUALIFICATION")
 return qh
def nodegate(c,cpin,p):
 by,pl,ps=loadplan(c);need(p["contract_sha256"]==cpin,"CONTRACT_BIND")
 if p["classification"]==m.SYN:expect=taskpack(SMOKE,smoke_cases(c),m.SYN,0,ps,None,cpin)
 else:
  qh=qualification(c,cpin,ps);i=p["chunk"];expect=taskpack(p["batch_id"],[by[z] for z in pl["recovery_groups"][i-1]],m.CLASS,i,ps,qh,cpin)
 need(p==expect,"EXACT_RECOVERY_PROJECTION")
def sshcmd(op,b,ph,ah,cpin,extra=""):
 need(name_ok(b) and all(m.valid_hash(x) for x in (ph,ah,cpin)),"REMOTE_ARGS")
 return g.SSH+[g.GUARD+"umask 077; export PYTHONDONTWRITEBYTECODE=1 CUDA_VISIBLE_DEVICES=''; /usr/bin/python3 -B "+CODE+" "+op+" --batch "+b+" --pack-sha "+ph+" --approval-sha "+ah+" --contract-sha "+cpin+extra]
def main():
 ap=argparse.ArgumentParser();ss=ap.add_subparsers(dest="op",required=True)
 for name in ("prepare-smoke","qualify","prepare-real","export","pull","live","push","receive"):
  a=ss.add_parser(name);a.add_argument("--contract-sha",required=True)
  if name in ("export","pull","live","push","receive"):
   a.add_argument("--batch",required=True);a.add_argument("--pack-sha",required=True);a.add_argument("--approval-sha",required=True)
  if name=="receive":a.add_argument("--bundle-sha",required=True)
  if name=="prepare-real":a.add_argument("--chunk",type=int,required=True)
 args=ap.parse_args();os.umask(0o077);cpin=args.contract_sha;need(m.valid_hash(cpin),"CONTRACT_SHA")
 mac=args.op in ("pull","live","push");g.root_check("mac" if mac else "node")
 need(m.own_sha()=="c2bf1b93ead5ce1e323e889e2184f85e532ee59bbf8702ac052d6b83fa05aaac" and m.sha(Path(g.__file__))==m.GATEWAY_SHA,"ORIGINAL_CODE")
 c=None if mac else contract(cpin)
 if args.op=="prepare-smoke":
  need(not BASE.exists(),"RECOVERY_EXISTS");_,_,pl=original(c);BASE.mkdir(mode=0o700)
  ps=g.seal(BASE/"RecoveryPlan.json",pl);p=taskpack(SMOKE,smoke_cases(c),m.SYN,0,ps,None,cpin)
  print(json.dumps({"status":"RECOVERY_SMOKE_PREPARED","plan_sha256":ps,"remaining_real_cases":33,**freeze(p)}));return
 if args.op=="qualify":
  _,_,ps=loadplan(c);d=bdir(BASE,SMOKE);ph=m.sha(d/"TaskPack.json");ah=m.sha(d/"Approval.json");_,p,a=readbatch(BASE,SMOKE,ph,ah);nodegate(c,cpin,p)
  bh=m.sha(d/"ResponseBundle.json");b=checkbundle(p,ph,a,ah,g.read(d/"ResponseBundle.json",bh));r=b["responses"][0];need(r["status"]==m.OK,"SMOKE_FAILED")
  sys.path.insert(0,str(m.NODE/"src/u3r2p2a2"));from a28_p4_channels import validate
  h=validate(r["raw_response"],json.loads(p["tasks"][0]["messages"][1]["content"]));need(bool(h["identity"]),"SMOKE_STRUCTURE")
  z={"version":V,"status":"PASS_RECOVERY_SYNTHETIC_STDIN_EVENT_ROUNDTRIP","contract_sha256":cpin,"plan_sha256":ps,"adapter_sha256":own_sha(),"smoke_bundle_sha256":bh,"runtime_seconds":r["runtime_seconds"],"event_summary":r["metadata"]["event_summary"],"new_real_calls":0,"provider_timeout_root_cause_verified":False}
  print(json.dumps({**z,"qualification_sha256":g.seal(BASE/"QualificationReceipt.json",z)}));return
 if args.op=="prepare-real":
  i=args.chunk;need(1<=i<=5,"CHUNK");by,pl,ps=loadplan(c);qh=qualification(c,cpin,ps)
  for j in range(1,i):
   b=f"P45-P12-R1-B{j:02d}";d=bdir(BASE,b);ph=m.sha(d/"TaskPack.json");ah=m.sha(d/"Approval.json");_,p,a=readbatch(BASE,b,ph,ah);nodegate(c,cpin,p)
   z=checkbundle(p,ph,a,ah,g.read(d/"ResponseBundle.json"));need(len(z["responses"])==p["max_calls"] and all(r["status"]==m.OK for r in z["responses"]),"PRIOR_RECOVERY_CHUNK_HOLD")
  p=taskpack(f"P45-P12-R1-B{i:02d}",[by[z] for z in pl["recovery_groups"][i-1]],m.CLASS,i,ps,qh,cpin)
  print(json.dumps({"status":"RECOVERY_CHUNK_PREPARED",**freeze(p)}));return
 b=args.batch;ph=args.pack_sha;ah=args.approval_sha;need(name_ok(b) and all(m.valid_hash(x) for x in (ph,ah)),"BATCH_ARGS")
 if args.op=="export":
  d,p,a=readbatch(BASE,b,ph,ah);nodegate(c,cpin,p);z={"version":V,"batch":b,"pack_sha256":ph,"approval_sha256":ah,"contract_sha256":cpin,"same_sealed_bytes_retransfer_only":True}
  f=d/"ExportIntent.json"
  if f.exists():need(g.read(f)==z,"EXPORT_CONFLICT")
  else:g.seal(f,z)
  sys.stdout.buffer.write(g.canon({"pack":p,"approval":a}));return
 if args.op=="pull":
  d=bdir(MACBASE,b);need(not d.exists(),"MAC_BATCH_EXISTS");r=subprocess.run(sshcmd("export",b,ph,ah,cpin),capture_output=True,timeout=35,check=True)
  x=g.load_bytes(r.stdout);need(set(x)=={"pack","approval"},"EXPORT_FIELDS");p=x["pack"];a=x["approval"];checkapproval(p,ph,a,ah);need(p["contract_sha256"]==cpin,"CONTRACT_BIND")
  d.parent.mkdir(mode=0o700,parents=True,exist_ok=True);d.mkdir(mode=0o700);need(g.seal(d/"TaskPack.json",p)==ph and g.seal(d/"Approval.json",a)==ah,"PULL_HASH")
  print(json.dumps({"status":"PASS_RECOVERY_SSH_PULL","batch":b,"cases":p["max_calls"]}));return
 if args.op=="live":
  d,p,a=readbatch(MACBASE,b,ph,ah);need(p["contract_sha256"]==cpin and not (d/"live").exists() and not (d/"ResponseBundle.json").exists(),"LIVE_ALREADY_RESERVED")
  w=d/"preflight_workspace";need(not w.exists(),"PREFLIGHT_RESERVED");w.mkdir(mode=0o700);binary=g.safe_binary("codex");flags=m.check_cli(binary,w)
  live=d/"live";live.mkdir(mode=0o700);rr=[]
  for t in p["tasks"]:
   r=m.run_one(t,ph,ah,live,binary);rr.append(r);print(json.dumps({"batch":b,"attempts":len(rr),"status":r["status"],"seconds":r["runtime_seconds"]}),flush=True)
   if r["status"]!=m.OK:break
  z={"version":V,"batch_id":b,"pack_sha256":ph,"approval_sha256":ah,"responses":rr,"response_count":len(rr),"feature_overrides":flags};checkbundle(p,ph,a,ah,z)
  print(json.dumps({"status":"RECOVERY_BUNDLE_SEALED","batch":b,"count":len(rr),"bundle_sha256":g.seal(d/"ResponseBundle.json",z)}));return
 if args.op=="push":
  d,p,a=readbatch(MACBASE,b,ph,ah);raw=(d/"ResponseBundle.json").read_bytes();bh=g.digest(raw);checkbundle(p,ph,a,ah,g.load_bytes(raw))
  r=subprocess.run(sshcmd("receive",b,ph,ah,cpin," --bundle-sha "+bh),input=raw,capture_output=True,timeout=35,check=True);z=g.load_bytes(r.stdout);need(z["bundle_sha256"]==bh,"RETURN_ACK");print(json.dumps(z));return
 if args.op=="receive":
  d,p,a=readbatch(BASE,b,ph,ah);nodegate(c,cpin,p);need((d/"ExportIntent.json").is_file(),"EXPORT_INTENT")
  raw=sys.stdin.buffer.read(g.MAX_PAYLOAD+1);bh=g.digest(raw);need(m.valid_hash(args.bundle_sha) and bh==args.bundle_sha,"RETURN_HASH");z=checkbundle(p,ph,a,ah,g.load_bytes(raw));f=d/"ResponseBundle.json"
  if f.exists():need(m.sha(f)==bh and not f.is_symlink(),"RETURN_CONFLICT")
  else:g.seal(f,raw)
  print(json.dumps({"status":"PASS_RECOVERY_SSH_RETURN","batch":b,"bundle_sha256":bh,"responses":z["response_count"]}));return
if __name__=="__main__":
 try:main()
 except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError,AttributeError) as e:
  msg=str(e) if isinstance(e,ValueError) and re.fullmatch(r"[A-Z0-9_]+",str(e)) else type(e).__name__
  print("HOLD_"+msg,file=sys.stderr);raise SystemExit(2)
