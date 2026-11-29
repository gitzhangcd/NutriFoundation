#!/usr/bin/env python3
"""Provider-neutral bounded model gateway, stdlib only (Python 3.9+).
Native subscription CLI adapters; offline prepare/mock/import by default.
Real source/clinical/reference payload dispatch is intentionally unsupported v0.1.
A native client run is NOT evidence of the actual backend model or billing.
"""
import argparse, hashlib, json, os, re, shutil, socket, subprocess, sys, time
from pathlib import Path

V="NUTRI-MODEL-GATEWAY-v0.2"
NODE=Path("/data/home/zcd/projects/NutriFoundation")
MAC=Path("/Users/zhangcd/Codes/NutriModelGateway")
SSH=["/usr/bin/ssh","-T","-o","BatchMode=yes","-o","StrictHostKeyChecking=yes","-o","ConnectTimeout=10","-o","ForwardAgent=no","-o","ClearAllForwardings=yes","hn"]
BATCH_RE=r"[A-Z][A-Z0-9_-]{2,63}"
KEY_RE=r"[a-z][a-z0-9_-]{1,47}"
MODEL_RE=r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,119}"
MAX_TASKS=30; MAX_CALLS=30; MAX_PAYLOAD=2_000_000
CLIENTS={"agy":"agy","codex":"codex","cursor":"cursor-agent"}
NATIVE={"agy","codex","cursor"}
RESERVED={"qwen_local","openai_compatible","jev"}
GUARD='h=$(hostname) || exit 91; [ "$h" = node01 ] && [ "$(id -un)" = zcd ] || exit 92; cd /data/home/zcd/projects/NutriFoundation && [ "$(pwd -P)" = /data/home/zcd/projects/NutriFoundation ] || exit 93; '
def need(ok,code):
    if not ok:raise ValueError(code)
def ident(x,regex):return isinstance(x,str) and re.fullmatch(regex,x) is not None
def digest(b):return hashlib.sha256(b).hexdigest()
def canon(x):return (json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode("utf-8")
def objhash(x):return digest(canon(x))
def seal(p,x):
    p=Path(p);raw=x if isinstance(x,bytes) else canon(x);need(len(raw)<=MAX_PAYLOAD,"FILE_TOO_BIG")
    need(not p.is_symlink(),"SYMLINK")
    with p.open("xb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    return digest(raw)
def read(p,expected=None):
    p=Path(p);need(p.is_file() and not p.is_symlink() and p.stat().st_size<=MAX_PAYLOAD,"FILE_SCOPE")
    raw=p.read_bytes();need(expected is None or digest(raw)==expected,"FILE_HASH")
    return json.loads(raw)
def load_bytes(raw):
    need(len(raw)<=MAX_PAYLOAD,"FILE_TOO_BIG")
    return json.loads(raw)
def batchdir(root,batch):
    need(ident(batch,BATCH_RE),"BATCH_ID")
    base=root/"runs/model_gateway" if root==NODE else root/"batches"
    p=base/batch
    need(not base.is_symlink() and not p.is_symlink(),"SYMLINK")
    return p
def root_check(mode):
    root=Path.cwd().resolve();host=socket.gethostname()
    need((mode=="node" and host=="node01" and root==NODE) or (mode=="mac" and host=="GoSteadyMac.local" and root==MAC),"HOST_OR_ROOT")
    return root
def profile(p):
    need(set(p)=={"profile_id","provider","model","reasoning_effort","task_type","enabled"},"PROFILE_FIELDS")
    need(ident(p["profile_id"],KEY_RE) and p["provider"] in NATIVE|RESERVED and ident(p["model"],MODEL_RE),"PROFILE_SCOPE")
    need(p["model"].lower() not in {"auto","default","latest","jev-latest"},"MODEL_MUST_BE_EXPLICIT")
    need(p["task_type"] in ("generate","decide") and type(p["enabled"]) is bool,"PROFILE_TYPE")
    need((p["task_type"]=="decide")== (p["provider"]=="jev"),"DECIDE_CONTRACT_SEPARATE")
    need((p["reasoning_effort"] in ("low","medium","high","xhigh","max","ultra")) if p["provider"]=="codex" else p["reasoning_effort"] is None,"EXPLICIT_REASONING_EFFORT")
    if p["provider"] in RESERVED:need(p["enabled"] is False,"RESERVED_PROVIDER_NOT_EXECUTABLE")
    else:need(p["enabled"] and p["task_type"]=="generate","NATIVE_PROFILE")
    return p
def case(c):
    need(set(c)=={"case_id","classification","task_type","messages"},"CASE_FIELDS")
    need(ident(c["case_id"],KEY_RE) and c["classification"]=="PUBLIC_SYNTHETIC" and c["task_type"]=="generate","SYNTHETIC_ONLY")
    m=c["messages"];need(isinstance(m,list) and len(m)==2 and [x.get("role") for x in m]==["system","user"],"MESSAGE_ROLES")
    need(all(set(x)=={"role","content"} and isinstance(x["content"],str) and 0<len(x["content"].encode())<=24000 for x in m),"MESSAGE_SCHEMA")
    return c
def frame(messages):
    # These are native CLI agent user prompts, not an assertion of identical
    # provider-level role serialization or hidden system context.
    return ("Execute the following sealed synthetic task as text only. "
            "Do not use tools, files, terminal, network, memory or prior sessions. "
            "Return only the requested model response.\n"
            "SYSTEM INSTRUCTIONS:\n"+messages[0]["content"]+"\n"
            "USER INPUT:\n"+messages[1]["content"])
def prepare(batch,cases,profiles):
    need(ident(batch,BATCH_RE),"BATCH_ID")
    cs=[case(c) for c in cases];ps=[profile(p) for p in profiles]
    need(1<=len(cs)<=10 and 1<=len(ps)<=10 and len({c["case_id"] for c in cs})==len(cs) and len({p["profile_id"] for p in ps})==len(ps),"BATCH_LIMIT")
    tasks=[]
    for p in ps:
        if not p["enabled"]:continue
        for c in cs:
            need(c["task_type"]==p["task_type"],"TASK_TYPE")
            body={"task_id":p["profile_id"]+"--"+c["case_id"],"case_id":c["case_id"],"classification":c["classification"],"task_type":c["task_type"],"profile_id":p["profile_id"],"provider":p["provider"],"model_requested":p["model"],"reasoning_effort_requested":p["reasoning_effort"],"messages":c["messages"],"messages_sha256":objhash(c["messages"]),"role_serialization":"native-cli-framed-text-v1","framed_prompt_sha256":digest(frame(c["messages"]).encode()),"retries":0}
            tasks.append({**body,"task_sha256":objhash(body)})
    need(1<=len(tasks)<=MAX_TASKS,"MAX_TASKS")
    return {"version":V,"batch_id":batch,"classification":"PUBLIC_SYNTHETIC","task_count":len(tasks),"max_live_calls":min(len(tasks),MAX_CALLS),"live_default":"HOLD_EXPLICIT_OWNER_SUBSCRIPTION_AND_NO_OVERAGE_ATTESTATION","profiles":ps,"tasks":tasks}
def validate_pack(p):
    need(set(p)=={"version","batch_id","classification","task_count","max_live_calls","live_default","profiles","tasks"} and p["version"]==V and p["classification"]=="PUBLIC_SYNTHETIC" and ident(p["batch_id"],BATCH_RE),"PACK_HEADER")
    need(type(p["task_count"]) is int and 1<=p["task_count"]<=MAX_TASKS and p["task_count"]==len(p["tasks"]) and type(p["max_live_calls"]) is int and 1<=p["max_live_calls"]<=min(MAX_CALLS,p["task_count"]),"PACK_LIMIT")
    ps={x["profile_id"]:profile(x) for x in p["profiles"]};need(len(ps)==len(p["profiles"]),"PROFILE_DUP")
    cases={};ids=set()
    for t in p["tasks"]:
        required={"task_id","case_id","classification","task_type","profile_id","provider","model_requested","reasoning_effort_requested","messages","messages_sha256","role_serialization","framed_prompt_sha256","retries","task_sha256"}
        need(set(t)==required and t["task_sha256"]==objhash({k:v for k,v in t.items() if k!="task_sha256"}),"TASK_BINDING")
        pr=ps[t["profile_id"]];need(pr["enabled"] and t["provider"]==pr["provider"] and t["model_requested"]==pr["model"] and t["reasoning_effort_requested"]==pr["reasoning_effort"] and t["task_type"]==pr["task_type"] and t["task_id"]==t["profile_id"]+"--"+t["case_id"] and t["task_id"] not in ids,"TASK_PROFILE_BINDING")
        ids.add(t["task_id"]);c=case({k:t[k] for k in ("case_id","classification","task_type","messages")})
        need(t["messages_sha256"]==objhash(c["messages"]) and t["framed_prompt_sha256"]==digest(frame(c["messages"]).encode()) and t["role_serialization"]=="native-cli-framed-text-v1" and t["retries"]==0,"TASK_PROMPT_BINDING")
        if c["case_id"] in cases:need(c==cases[c["case_id"]],"CROSS_PROFILE_INPUT_DRIFT")
        cases[c["case_id"]]=c
    need(len(ids)==len(cases)*sum(x["enabled"] for x in ps.values()),"CROSS_PRODUCT")
    return p
def taskmap(p):return {t["task_id"]:t for t in validate_pack(p)["tasks"]}
def approval(p,pack_sha,task_ids,confirmed):
    ts=taskmap(p);ids=list(task_ids)
    need(confirmed and ids and len(ids)==len(set(ids))<=p["max_live_calls"] and set(ids)<=set(ts),"APPROVAL_SCOPE")
    return {"version":V,"batch_id":p["batch_id"],"pack_sha256":pack_sha,"task_ids":ids,"max_calls":len(ids),"public_synthetic_only":True,"owner_subscription_login_attested":True,"owner_no_paid_overages_attested":True,"owner_external_processing_approved":True,"owner_synthetic_argv_visibility_approved":True,"automatic_paid_api_fallback":False,"no_retry":True}
def check_approval(p,pack_sha,a,task):
    need(a==approval(p,pack_sha,a["task_ids"],all(a.get(k) is True for k in ("public_synthetic_only","owner_subscription_login_attested","owner_no_paid_overages_attested","owner_external_processing_approved","owner_synthetic_argv_visibility_approved"))),"APPROVAL_BINDING")
    need(task["task_id"] in a["task_ids"],"TASK_NOT_AUTHORIZED")
def cli_argv(t,binary,work,final):
    # No model fallback, no resume, no user-supplied shell/command flags.
    p=frame(t["messages"]);m=t["model_requested"];kind=t["provider"]
    need(kind in NATIVE and ident(m,MODEL_RE),"NATIVE_ONLY")
    if kind=="agy":
        return ([binary,"--model",m,"--mode","plan","--sandbox","--disable-slash-commands","--settings",'{"useG1Credits":false}',"--output-format","text","--print-timeout","180s","--print",p],None,"CLI_TEXT")
    if kind=="codex":
        return ([binary,"--ask-for-approval","never","exec","--model",m,"-c","model_reasoning_effort="+json.dumps(t["reasoning_effort_requested"]),"-c",'model_provider="openai"',"--sandbox","read-only","--skip-git-repo-check","--ephemeral","--ignore-user-config","--json","--output-last-message",str(final),"-"],p.encode(),"CODEX_LAST_MESSAGE")
    return ([binary,"--print","--mode","ask","--sandbox","enabled","--workspace",str(work),"--model",m,"--output-format","json",p],None,"CURSOR_JSON_RESULT")
def env_for_cli():
    # Existing native subscription login may be used by client. Do not read or
    # forward API-key variables, custom endpoints, secrets, or cloud creds.
    keys=("HOME","PATH","USER","LOGNAME","LANG","LC_ALL","LC_CTYPE","TMPDIR","TERM","SHELL","__CF_USER_TEXT_ENCODING")
    return {k:os.environ[k] for k in keys if k in os.environ}
def safe_binary(kind):
    name=CLIENTS[kind];p=Path.home()/".local/bin"/name
    need(p.is_file() and os.access(p,os.X_OK),"CLIENT_NOT_FOUND")
    return str(p)
def response(t,pack_sha,mode,status,raw,elapsed=None,rc=None,metadata=None,approval_sha=None):
    need(mode in ("OFFLINE_MOCK","NATIVE_CLI","MANUAL_IMPORT"),"MODE")
    need(isinstance(raw,str) and len(raw.encode())<=64000,"RESPONSE_SIZE")
    return {"version":V,"task_id":t["task_id"],"case_id":t["case_id"],"profile_id":t["profile_id"],"provider":t["provider"],"model_requested":t["model_requested"],"reasoning_effort_requested":t["reasoning_effort_requested"],"model_reported":None,"model_identity_attested":False,"pack_sha256":pack_sha,"task_sha256":t["task_sha256"],"messages_sha256":t["messages_sha256"],"framed_prompt_sha256":t["framed_prompt_sha256"],"mode":mode,"status":status,"raw_response":raw,"raw_response_sha256":digest(raw.encode()),"runtime_seconds":elapsed,"process_returncode":rc,"effective_decoding":None,"cost":{"billed_amount":None,"visibility":"UNAVAILABLE","no_paid_api_fallback_requested":True},"approval_sha256":approval_sha,"metadata":metadata or {},"scientific_qualification":False}
def validate_response(t,pin,x,mode):
    need(x.get("version")==V and x.get("mode")==mode and x.get("pack_sha256")==pin,"RESPONSE_SCOPE")
    for k in ("task_id","case_id","profile_id","provider","model_requested","reasoning_effort_requested","task_sha256","messages_sha256","framed_prompt_sha256"):need(x.get(k)==t[k],"RESPONSE_TASK_BINDING")
    need(isinstance(x.get("raw_response"),str) and len(x["raw_response"].encode())<=64000 and x["raw_response_sha256"]==digest(x["raw_response"].encode()),"RESPONSE_HASH")
    need(x["scientific_qualification"] is False and x["model_identity_attested"] is False and x["model_reported"] is None and x["cost"]["billed_amount"] is None,"FALSE_ATTESTATION")
    if mode=="OFFLINE_MOCK":need(x["status"]=="MOCK_ONLY" and x["runtime_seconds"] is None and x["approval_sha256"] is None and x["process_returncode"] is None,"MOCK_AS_LIVE")
    if mode=="NATIVE_CLI":need(x["status"] in ("CLI_COMPLETED_UNATTESTED","CLI_FAILED","CLI_TIMEOUT","CLI_OUTPUT_UNREADABLE","CLI_TOOL_ACTIVITY_HOLD") and isinstance(x["approval_sha256"],str),"LIVE_STATUS")
    return x
def mock(t,psha):
    # Identical deterministic fixture responses for all client profiles.
    ev=json.loads(t["messages"][1]["content"])
    label=next(x["text"] for x in ev["evidence"] if x["id"]=="N")
    table={"无糖燕麦饮":("unsweetened oat drink",[]),"香菇蒸鸡蛋":("steamed egg with shiitake mushrooms",[{"q":"shiitake mushrooms","e":["I1"]},{"q":"egg","e":["I2"]}]),"合成未知代号食品ZXQ":(None,[])}
    term,co=table[label];out={"identity":[{"q":term,"e":["N"]}] if term else [],"state":[],"composition":co,"region":[]}
    return response(t,psha,"OFFLINE_MOCK","MOCK_ONLY",json.dumps(out,ensure_ascii=False,separators=(",",":")),metadata={"fixture_only":True,"provider_calls":0,"tool_events_observed":None})
def diagnostic_class(stdout,stderr,rc):
    # Never return raw provider messages or account details. Only classify errors.
    if rc==0:return "NONE"
    errors=[]
    for line in stdout[:2_000_000].splitlines():
        try:
            x=json.loads(line)
            if isinstance(x,dict) and (x.get("type") in ("error","turn.failed","turn.error") or "error" in x):
                errors.append(json.dumps(x,ensure_ascii=True).lower())
        except (ValueError,UnicodeError):pass
    z=" ".join(errors)+" "+stderr[:200000].decode("utf-8","replace").lower()
    rules=(
      ("MODEL_NOT_AVAILABLE",r"model.{0,150}(?:not supported|not available|does not exist|not found|unsupported|not enabled|not permitted)|(?:unsupported|unknown|invalid|unavailable).{0,60}model"),
      ("QUOTA_OR_RATE_LIMIT",r"rate.limit|quota|usage limit|too many requests|insufficient.credits|429"),
      ("SUBSCRIPTION_OR_AUTH",r"unauthori[sz]ed|not logged in|authentication|login required|subscription required|401|403"),
      ("INVALID_ARGUMENT",r"unexpected argument|unknown option|invalid value|invalid argument|unrecognized option|invalid reasoning"),
      ("NETWORK_OR_TRANSPORT",r"connection refused|network error|failed to connect|timed out|stream disconnected|transport error|dns|tls"),
      ("SANDBOX_OR_PERMISSION",r"sandbox|permission denied|operation not permitted"),
    )
    for name,pattern in rules:
        if re.search(pattern,z):return name
    return "UNCLASSIFIED_CLI_FAILURE"
def live_run(t,psha,a,asha,runroot):
    # Caller checks the whole pack and approval before entering.
    work=runroot/t["task_id"];need(not work.exists(),"ALREADY_RESERVED_NO_RETRY");work.mkdir(mode=0o700)
    seal(work/"DispatchIntent.json",{"task_id":t["task_id"],"task_sha256":t["task_sha256"],"approval_sha256":asha,"no_retry":True})
    empty=work/"workspace";empty.mkdir(mode=0o700);final=work/"LastMessage.txt"
    binary=safe_binary(t["provider"]);argv,stdin,parser=cli_argv(t,binary,empty,final)
    env=env_for_cli();start=time.monotonic();raw="";status="CLI_FAILED";rc=None;md={"parser":parser,"stdout_sha256":None,"stderr_sha256":None,"tool_events_observed":None,"tool_isolation":"requested_not_OS_proven","effective_model_verified":False,"diagnostic_class":None}
    try:
        if t["provider"]=="codex":
            s=subprocess.run([binary,"login","status"],env=env,capture_output=True,timeout=15)
            need(s.returncode==0 and b"Logged in using ChatGPT" in s.stdout+s.stderr,"CODEX_CHATGPT_LOGIN_REQUIRED")
        proc=subprocess.run(argv,input=stdin,cwd=empty,env=env,capture_output=True,timeout=300,check=False);rc=proc.returncode
        md.update(stdout_sha256=digest(proc.stdout),stderr_sha256=digest(proc.stderr),diagnostic_class=diagnostic_class(proc.stdout,proc.stderr,rc))
        if rc==0:
            if parser=="CODEX_LAST_MESSAGE":
                need(final.is_file() and not final.is_symlink() and final.stat().st_size<=64000,"CODEX_FINAL_MISSING")
                raw=final.read_bytes().decode()
                events=[]
                for line in proc.stdout.splitlines():
                    try:events.append(json.loads(line))
                    except (ValueError,UnicodeError):pass
                types={e.get("item",{}).get("type") for e in events if isinstance(e,dict) and isinstance(e.get("item"),dict)}
                md["tool_events_observed"]=sum(z in types for z in ("command_execution","file_change","mcp_tool_call","web_search","collab_tool_call"))
            elif parser=="CURSOR_JSON_RESULT":
                j=load_bytes(proc.stdout);need(isinstance(j,dict) and isinstance(j.get("result"),str),"CURSOR_RESULT_SHAPE");raw=j["result"]
            else:raw=proc.stdout.decode()
            need(bool(raw.strip()) and len(raw.encode())<=64000,"RAW_OUTPUT_EMPTY_OR_LARGE")
            status="CLI_TOOL_ACTIVITY_HOLD" if md["tool_events_observed"] not in (0,None) else "CLI_COMPLETED_UNATTESTED"
    except subprocess.TimeoutExpired:status="CLI_TIMEOUT";raw="";md["diagnostic_class"]="CLIENT_TIMEOUT"
    except (ValueError,UnicodeError,OSError,KeyError,TypeError):status="CLI_OUTPUT_UNREADABLE";raw="";md["diagnostic_class"]="RESPONSE_OR_ADMISSION_ERROR"
    x=response(t,psha,"NATIVE_CLI",status,raw,round(time.monotonic()-start,3),rc,md,asha);seal(work/"ResponseEnvelope.json",x);return x
def bundle(p,psha,mode,responses,asha=None):
    ts=taskmap(p);seen=set()
    for x in responses:
        tid=x["task_id"];need(tid in ts and tid not in seen,"BUNDLE_DUP_OR_UNKNOWN");seen.add(tid);validate_response(ts[tid],psha,x,mode)
        if mode=="NATIVE_CLI":need(x["approval_sha256"]==asha,"LIVE_APPROVAL_MISMATCH")
    need(bool(seen),"EMPTY_BUNDLE")
    if mode=="OFFLINE_MOCK":need(seen==set(ts),"MOCK_BATCH_INCOMPLETE")
    return {"version":V,"batch_id":p["batch_id"],"pack_sha256":psha,"mode":mode,"approval_sha256":asha,"responses":responses,"response_count":len(responses)}
def check_bundle(p,psha,b,approval_obj=None,approval_sha=None):
    mode=b["mode"];need(mode in ("OFFLINE_MOCK","NATIVE_CLI"),"BUNDLE_MODE")
    need(b==bundle(p,psha,mode,b["responses"],b["approval_sha256"]),"BUNDLE_BINDING")
    if mode=="NATIVE_CLI":
        need(approval_obj is not None and approval_sha==b["approval_sha256"],"IMPORT_APPROVAL_REQUIRED")
        for x in b["responses"]:check_approval(p,psha,approval_obj,taskmap(p)[x["task_id"]])
    return b
def pull(root,batch,psha,approval_sha=None):
    p=batchdir(root,batch);need(not p.exists(),"BATCH_ALREADY_PRESENT");rel="runs/model_gateway/"+batch+"/TaskPack.json"
    r=subprocess.run(SSH+[GUARD+"cat "+rel],capture_output=True,timeout=30,check=True)
    need(digest(r.stdout)==psha,"SSH_PACK_HASH");pack=validate_pack(load_bytes(r.stdout));need(pack["batch_id"]==batch,"BATCH_MISMATCH")
    p.parent.mkdir(mode=0o700,exist_ok=True);p.mkdir(mode=0o700);seal(p/"TaskPack.json",r.stdout)
    if approval_sha:
        q=subprocess.run(SSH+[GUARD+"cat runs/model_gateway/"+batch+"/Approval.json"],capture_output=True,timeout=30,check=True)
        need(digest(q.stdout)==approval_sha,"SSH_APPROVAL_HASH");a=load_bytes(q.stdout)
        for tid in a["task_ids"]:check_approval(pack,psha,a,taskmap(pack)[tid])
        seal(p/"Approval.json",q.stdout)
    return {"status":"PASS_DIRECT_SSH_PULL","batch":batch,"pack_sha256":psha,"tasks":pack["task_count"]}
def push(root,batch,psha,kind):
    p=batchdir(root,batch);pack=validate_pack(read(p/"TaskPack.json",psha));bpath=p/("MockBundle.json" if kind=="mock" else "LiveBundle.json")
    raw=bpath.read_bytes();b=load_bytes(raw);ah=digest((p/"Approval.json").read_bytes()) if kind=="live" else None
    check_bundle(pack,psha,b,read(p/"Approval.json",ah) if ah else None,ah)
    remote=GUARD+"umask 077; PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -B src/model_gateway/gateway_v02.py receive --batch "+batch+" --pack-sha "+psha+" --bundle-sha "+digest(raw)+" --kind "+kind
    r=subprocess.run(SSH+[remote],input=raw,capture_output=True,timeout=30,check=True);z=load_bytes(r.stdout)
    need(z.get("bundle_sha256")==digest(raw),"SSH_ACK_MISMATCH")
    return z
def main():
    ap=argparse.ArgumentParser();sub=ap.add_subparsers(dest="op",required=True)
    def args(name,pack=True):
        a=sub.add_parser(name);a.add_argument("--batch",required=True)
        if pack:a.add_argument("--pack-sha",required=True)
        return a
    x=args("prepare",False);x.add_argument("--cases",required=True);x.add_argument("--profiles",required=True)
    x=args("approve");x.add_argument("--task-id",action="append",required=True);x.add_argument("--confirm-subscription-login",action="store_true");x.add_argument("--confirm-no-paid-overages",action="store_true");x.add_argument("--approve-external-synthetic",action="store_true");x.add_argument("--approve-synthetic-argv",action="store_true")
    x=args("pull");x.add_argument("--approval-sha")
    args("mock");args("live")
    x=args("push");x.add_argument("--kind",choices=["mock","live"],required=True)
    x=args("receive");x.add_argument("--kind",choices=["mock","live"],required=True);x.add_argument("--bundle-sha",required=True)
    a=ap.parse_args();os.umask(0o077)
    mac=a.op in ("pull","mock","live","push");root=root_check("mac" if mac else "node");p=batchdir(root,a.batch)
    if a.op=="prepare":
        need(not p.exists(),"BATCH_EXISTS");cs=read(a.cases);ps=read(a.profiles)
        pack=prepare(a.batch,cs,ps);validate_pack(pack);p.parent.mkdir(mode=0o700,parents=True,exist_ok=True);p.mkdir(mode=0o700)
        print(json.dumps({"status":"PASS_PREPARED_NO_DISPATCH","batch":a.batch,"pack_sha256":seal(p/"TaskPack.json",pack),"tasks":pack["task_count"]}));return
    need(ident(a.pack_sha,r"[0-9a-f]{64}"),"PACK_SHA")
    if a.op=="pull":
        need(a.approval_sha is None or ident(a.approval_sha,r"[0-9a-f]{64}"),"APPROVAL_SHA")
        print(json.dumps(pull(root,a.batch,a.pack_sha,a.approval_sha)));return
    pack=validate_pack(read(p/"TaskPack.json",a.pack_sha));need(pack["batch_id"]==a.batch,"BATCH_MISMATCH")
    if a.op=="approve":
        z=approval(pack,a.pack_sha,a.task_id,a.confirm_subscription_login and a.confirm_no_paid_overages and a.approve_external_synthetic and a.approve_synthetic_argv)
        print(json.dumps({"status":"APPROVAL_RECORDED_OWNER_ATTESTATION_NOT_BILLING_PROOF","approval_sha256":seal(p/"Approval.json",z),"max_calls":z["max_calls"]}));return
    if a.op=="mock":
        z=bundle(pack,a.pack_sha,"OFFLINE_MOCK",[mock(t,a.pack_sha) for t in pack["tasks"]])
        print(json.dumps({"status":"PASS_OFFLINE_MOCK_BATCH","responses":z["response_count"],"provider_calls":0,"bundle_sha256":seal(p/"MockBundle.json",z)}));return
    if a.op=="live":
        a1=read(p/"Approval.json");ah=digest((p/"Approval.json").read_bytes());ts=taskmap(pack)
        need(not (p/"LiveBundle.json").exists(),"LIVE_BUNDLE_EXISTS")
        # Exclusive batch reservation: interruption requires explicit reconciliation,
        # not an automatic rerun. Max approved tasks only, sequential.
        rr=p/"live";need(not rr.exists(),"LIVE_BATCH_ALREADY_RESERVED");rr.mkdir(mode=0o700)
        for tid in a1["task_ids"]:check_approval(pack,a.pack_sha,a1,ts[tid])
        rows=[]
        for tid in a1["task_ids"]:
            t=ts[tid];check_approval(pack,a.pack_sha,a1,t);x=live_run(t,a.pack_sha,a1,ah,rr);rows.append(x)
            print(json.dumps({"task_id":tid,"status":x["status"],"runtime_seconds":x["runtime_seconds"]}),flush=True)
            # A failed/unknown run is not retried. Stop remaining calls for that batch.
            if x["status"]!="CLI_COMPLETED_UNATTESTED":break
        z=bundle(pack,a.pack_sha,"NATIVE_CLI",rows,ah)
        print(json.dumps({"status":"LIVE_BATCH_RECORDS_SEALED","responses":len(rows),"bundle_sha256":seal(p/"LiveBundle.json",z)}));return
    if a.op=="push":print(json.dumps(push(root,a.batch,a.pack_sha,a.kind)));return
    if a.op=="receive":
        need(ident(a.bundle_sha,r"[0-9a-f]{64}"),"BUNDLE_SHA")
        raw=sys.stdin.buffer.read(MAX_PAYLOAD+1);need(digest(raw)==a.bundle_sha,"BUNDLE_TRANSFER_HASH");z=load_bytes(raw)
        mode="OFFLINE_MOCK" if a.kind=="mock" else "NATIVE_CLI";need(z["mode"]==mode,"KIND_MODE")
        ah=digest((p/"Approval.json").read_bytes()) if a.kind=="live" else None
        check_bundle(pack,a.pack_sha,z,read(p/"Approval.json",ah) if ah else None,ah)
        inc=p/"incoming";inc.mkdir(mode=0o700,exist_ok=True);need(not inc.is_symlink(),"SYMLINK")
        dest=inc/(a.kind+".json")
        if dest.exists():need(not dest.is_symlink() and digest(dest.read_bytes())==a.bundle_sha,"INCOMING_CONFLICT")
        else:seal(dest,raw)
        print(json.dumps({"status":"PASS_DIRECT_SSH_RETURN_VERIFIED","batch_id":a.batch,"mode":mode,"bundle_sha256":a.bundle_sha,"responses":z["response_count"]}));return
if __name__=="__main__":
    try:main()
    except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError) as e:
        # Never print potentially credential-bearing subprocess output.
        msg=str(e) if isinstance(e,ValueError) and re.fullmatch(r"[A-Z0-9_]+",str(e)) else type(e).__name__
        print("HOLD_"+msg,file=sys.stderr);raise SystemExit(2)
