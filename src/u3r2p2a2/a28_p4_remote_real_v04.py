#!/usr/bin/env python3
"""P4.2 CUDA runtime adapter: source-only, fixed 51 cases, immutable output.
The Python audit fence is application-layer, not a native/OS security sandbox.
No reference, target, rank or scientific mapping input. No retries.
"""
import sys,os,json,hashlib,collections,time,re,socket,subprocess,csv,argparse,datetime
from pathlib import Path
ROOT=Path.cwd().resolve()
B=ROOT/"runs/B2/U3-B/C2/R2/P2/A2"
PREP=B/"p4_remote_preparation_001"
SOURCE=B/"query_source_projection_001"
HIST=B/"p4_prompt_preflight_001"
PREF=B/"p4_remote_real_preflight_001"
REAL=B/"p4_source_hypotheses_001"
OUT=B/"p4_query_hypothesis_freeze_001"
BASE=ROOT/".runtime"
MODEL=BASE/"models/Qwen3-4B-Instruct-2507-modelscope-pinned-v02"
TOK=ROOT/"runs/B2/U3-B/inputs/e5-small-xenova/tokenizer.json"
CONFIG=ROOT/"configs/udf/u3r2p2a2/A28P4RemoteRealExecution_v0.4.json"
GPU_UUID="GPU-58624804-78c2-6724-7b3a-fd00f8812252"
CHANNEL_FILE=ROOT/"src/u3r2p2a2/a28_p4_channels.py"
sys.path.insert(0,str(CHANNEL_FILE.parent))
from a28_p4_channels import evidence,messages,validate,channel_views,need,CHANNELS,SYSTEM

def sha(b):return hashlib.sha256(b).hexdigest()
def file_sha(p):
 h=hashlib.sha256()
 with Path(p).open("rb") as f:
  for b in iter(lambda:f.read(4*1024*1024),b""):h.update(b)
 return h.hexdigest()
def safe(p):
 p=Path(p)
 need(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(ROOT),"PIN_PATH")
 return p
def read(p,h):
 b=safe(p).read_bytes();need(sha(b)==h,"PIN_DRIFT");return json.loads(b)
def canon(x):return (json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def save(p,x):
 raw=canon(x);fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 return sha(raw)
def offline():
 for k,v in {"HOME":"runtime-home","HF_HOME":"cache/hf","PIP_CACHE_DIR":"cache/pip","TMPDIR":"tmp","XDG_CACHE_HOME":"cache/xdg","TORCH_HOME":"cache/torch","TRITON_CACHE_DIR":"cache/triton","CUDA_CACHE_PATH":"cache/cuda"}.items():os.environ[k]=str(BASE/v)
 os.environ.update({"HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1","HF_HUB_DISABLE_IMPLICIT_TOKEN":"1","HF_HUB_DISABLE_TELEMETRY":"1","DO_NOT_TRACK":"1","PYTHONNOUSERSITE":"1","PYTHONDONTWRITEBYTECODE":"1","TOKENIZERS_PARALLELISM":"false","OMP_NUM_THREADS":"2","OPENBLAS_NUM_THREADS":"2","MKL_NUM_THREADS":"2"})
 for k in ("HF_TOKEN","HUGGINGFACE_HUB_TOKEN","HUGGING_FACE_HUB_TOKEN","HUGGINGFACE_TOKEN"):os.environ.pop(k,None)
def load_contract(h):
 c=read(CONFIG,h);need(c["runner_sha256"]==file_sha(Path(__file__)),"ADAPTER_DRIFT")
 ct=read(ROOT/c["experiment_path"],c["experiment_sha256"])
 need(ct["status"]=="FROZEN_P4_DEVELOPMENT_ONLY" and ct["generation"]=={"max_new_tokens":384,"temperature":0.0,"seed":20261129,"retries":0},"CONTRACT_DRIFT")
 need(ct["expected_batch_sizes"]==[8,8,8,8,8,8,3] and sha(SYSTEM.encode())==ct["prompt_sha256"],"METHOD_DRIFT")
 for p,x in {**ct["code_sha256"],**c["pins"]}.items():
  if (ROOT/p).is_relative_to(SOURCE) or (ROOT/p).is_relative_to(HIST):continue
  need(file_sha(safe(ROOT/p))==x,"PIN_DRIFT")
 need(c["physical_gpu_uuid"]==GPU_UUID and c["no_external_dispatch"] is True,"RUNTIME_POLICY")
 return c,ct
def fence(c,ct,mode):
 # All project reads are limited to explicit source-only/provenance pins,
 # immutable public model and runtime, and the phase's own artifacts.
 allowed={ROOT/p for p in c["pins"]}|{ROOT/p for p in ct["code_sha256"]}|{CONFIG,Path(__file__).resolve(),ROOT/c["experiment_path"],TOK,CHANNEL_FILE}
 if mode=="generate":allowed|={PREF/"PreflightReceipt.json",PREF/"PrivatePromptDigests51.json"}
 if mode=="join":allowed|={PREF/"PreflightReceipt.json",PREF/"PrivatePromptDigests51.json"}
 state={"denied":0,"events":[]}
 writes=(PREF,) if mode=="preflight" else (REAL,) if mode=="generate" else (OUT,)
 reads=(BASE/"envs/p4-cuda-v02",MODEL,BASE/"cache",BASE/"tmp",BASE/"runtime-home")+writes
 if mode=="join":reads+=(REAL,)
 def deny(event):
  state["denied"]+=1;state["events"].append(event);raise PermissionError("P4_SOURCE_PHASE_IO_DENIED")
 def hook(event,args):
  if event in ("subprocess.Popen","os.system","os.exec","os.posix_spawn","socket.connect","socket.bind","socket.getaddrinfo"):deny(event)
  if event!="open" or isinstance(args[0],int):return
  p=Path(os.fsdecode(args[0])).resolve();m=args[1] or "";fl=args[2] or 0
  writing=any(x in m for x in "wax+") or fl&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND)
  if p.is_relative_to(ROOT):
   if writing:
    if any(p.is_relative_to(x) for x in writes+(BASE/"cache",BASE/"tmp")):return
   elif p in allowed or any(p.is_relative_to(x) for x in reads):return
   deny("project_open")
  elif writing:deny("external_write")
  elif not any(p.is_relative_to(Path(x)) for x in ("/usr","/lib","/lib64","/etc","/proc","/sys","/dev")):deny("external_read")
 sys.addaudithook(hook);return state

def inputs(c,ct):
 sr=read(SOURCE/"ProjectionReceipt.json",ct["source_projection_receipt_sha256"])
 p=read(SOURCE/"PrivateSourceOnly51.json",ct["source_projection_packet_sha256"])
 need(sr["source_only_packet_sha256"]==ct["source_projection_packet_sha256"] and sr["reference_outputs_read"]==sr["target_ids_projected"]==0,"SOURCE_RECEIPT")
 need(p["reference_outputs_included"] is False and p["rank_hints_included"] is False and p["mapping_release"] is False,"SOURCE_SCOPE")
 rows=sorted(p["rows"],key=lambda x:(x["cohort"],x["source"]["review_id"]))
 need(len(rows)==len({x["source"]["review_id"] for x in rows})==51 and collections.Counter(x["cohort"] for x in rows)==ct["cohorts"],"SOURCE_COHORT")
 need(len(p["budgets"])==204 and len({(x["review_id"],x["scope"]) for x in p["budgets"]})==204,"BUDGETS")
 d=read(HIST/"PrivatePromptDigests.json",c["pins"][str((HIST/"PrivatePromptDigests.json").relative_to(ROOT))])
 need(len(d)==51,"HISTORICAL_DIGEST_COUNT")
 ix={x["review_id"]:x for x in d}
 need(set(ix)=={x["source"]["review_id"] for x in rows},"DIGEST_BINDING")
 return p,rows,ix
def get_tokenizers():
 from transformers import AutoTokenizer
 from tokenizers import Tokenizer
 t=AutoTokenizer.from_pretrained(str(MODEL),local_files_only=True,trust_remote_code=False)
 et=Tokenizer.from_file(str(TOK));et.no_padding();et.no_truncation()
 return t,lambda s:len(et.encode(s).ids)
def prompts(t,rows,ix):
 out=[]
 for i,x in enumerate(rows,1):
  s=x["source"];ev=evidence(s);m=messages(ev);p=t.apply_chat_template(m,add_generation_prompt=True,tokenize=False)
  ids=t(p,add_special_tokens=False)["input_ids"];h=sha(p.encode())
  old=ix[s["review_id"]]
  need(h==old["prompt_sha256"] and len(ids)==old["tokens"],"FROZEN_PROMPT_MISMATCH")
  out.append({"ordinal":i,"review_id":s["review_id"],"cohort":x["cohort"],"prompt_sha256":h,"tokens":len(ids),"input_token_ids_sha256":sha(canon(ids))})
 return out
def check_runtime(c):
 import importlib.metadata as md
 em=read(PREP/"RemoteEnvironmentManifest.json",c["pins"][str((PREP/"RemoteEnvironmentManifest.json").relative_to(ROOT))])
 mm=read(PREP/"RemoteModelManifest.json",c["pins"][str((PREP/"RemoteModelManifest.json").relative_to(ROOT))])
 need(em["status"]=="PASS_PINNED_PYTHON_IMPORTS_CUDA_BUILD_ONLY" and mm["status"]=="PASS_PUBLIC_MODEL_ARTIFACTS_VERIFIED","RUNTIME_MANIFEST")
 need({x.metadata["Name"]:x.version for x in md.distributions()}==em["packages"],"RUNTIME_PACKAGE_DRIFT")
 need(mm["model_directory"]==str(MODEL.relative_to(ROOT)) and len(mm["files"])==14,"MODEL_SCOPE")
 for x in mm["files"]:
  p=safe(MODEL/x["name"]);need(p.stat().st_size==x["size"] and file_sha(p)==x["sha256"],"MODEL_FILE_DRIFT")
 need(file_sha(TOK)==c["e5_tokenizer_sha256"],"E5_DRIFT")
 return em,mm
def gpu_admit():
 need(os.environ.get("CUDA_VISIBLE_DEVICES")==GPU_UUID,"GPU_UUID_MASK_REQUIRED")
 q=subprocess.run(["nvidia-smi","--query-gpu=index,memory.used,memory.total,utilization.gpu","--format=csv"],capture_output=True,text=True,check=True).stdout
 rows=list(csv.reader(q.splitlines()))[1:];r=next(x for x in rows if x[0].strip()=="4")
 used,total,util=[int(x.strip().split()[0]) for x in r[1:]]
 print(json.dumps({"gpu4_used_mib":used,"gpu4_total_mib":total,"gpu4_utilization":util}),flush=True)
 need(total-used>=20480 and util<=10,"GPU4_BUSY_OR_INSUFFICIENT")
 q=subprocess.run(["nvidia-smi","-i","4","--query-gpu=uuid,pci.bus_id","--format=csv,noheader"],capture_output=True,text=True,check=True).stdout.strip()
 need(q==GPU_UUID+", 00000000:AA:00.0","PHYSICAL_GPU4_IDENTITY")
 a=subprocess.run(["nvidia-smi","-i","4","--query-compute-apps=pid","--format=csv,noheader,nounits"],capture_output=True,text=True,check=True).stdout.strip()
 need(not a or a=="No running processes found","GPU4_PROCESS_PRESENT")
def stats_add(c,x):
 st=x["view_stats"];h=x["hypotheses"]
 c["cases"]+=1;c["valid"]+=x["structure_valid"];c["identity_abstain"]+=st["identity_abstain"];c["monolithic_truncated_views"]+=st["monolithic_truncated_views"];c["omitted_segment_terms"]+=st["omitted_segment_terms"]
 for ch in CHANNELS:c[ch+"_nonempty"]+=bool(h and h[ch])
def diagnostics(c,x):
 c["generated_tokens"]+=x["generated_tokens"];c["generation_seconds"]+=x["runtime_seconds"];c["reached_max_new_tokens"]+=x["generated_tokens"]==384
 if x["validation_error"]:c["invalid_"+x["validation_error"]]+=1
 hy=x["hypotheses"]
 if hy:
  c["identity_unknown_lexical_marker"]+=any(re.search(r"\b(?:unknown|unidentified|unspecified|unclear)\b",z["q"],re.I) is not None for z in hy["identity"])
def classify(raw,ev,q0,count):
 try:h=validate(raw,ev);err=None
 except ValueError as e:
  h=None;err=str(e);need(re.fullmatch("[A-Z_]+",err) is not None,"ERROR_SANITIZATION")
 v,st=channel_views(h,ev,q0,count)
 return h,err,v,st
def main():
 a=argparse.ArgumentParser();a.add_argument("mode",choices=["preflight","generate","join"]);a.add_argument("--contract-sha256",required=True);a.add_argument("--preflight-sha256");args=a.parse_args()
 need(socket.gethostname()=="node01" and str(ROOT)=="/data/home/zcd/projects/NutriFoundation","HOST_OR_PROJECT")
 offline();c,ct=load_contract(args.contract_sha256)
 # Imports are source-free. The audit fence is installed before source packet access.
 import torch,transformers
 from transformers import AutoModelForCausalLM
 from tokenizers import Tokenizer
 need(torch.__version__=="2.8.0+cu128" and torch.version.cuda=="12.8" and transformers.__version__=="4.55.4","RUNTIME_VERSIONS")
 check_runtime(c)
 if args.mode=="preflight":
  need(os.environ.get("CUDA_VISIBLE_DEVICES")=="","PREFLIGHT_GPU_HIDDEN");need(not PREF.exists() and not REAL.exists() and not OUT.exists(),"PREFLIGHT_OUTPUT_EXISTS")
 elif args.mode=="generate":
  need(not REAL.exists() and not OUT.exists(),"REAL_OUTPUT_EXISTS")
  gpu_admit()
  need(torch.cuda.is_available() and torch.cuda.device_count()==1,"CUDA_DEVICE_COUNT")
  prop=torch.cuda.get_device_properties(0);need(str(prop.uuid).lower()==GPU_UUID[4:].lower(),"CUDA_PHYSICAL_UUID_MISMATCH")
  need(torch.cuda.is_bf16_supported() and torch.cuda.mem_get_info(0)[0]>=20480*1024*1024,"CUDA_BF16_OR_MEMORY")
  print(json.dumps({"status":"PASS_PHYSICAL_GPU4_UUID","torch_uuid":str(prop.uuid),"visible_count":1}),flush=True)
 else:
  need(os.environ.get("CUDA_VISIBLE_DEVICES")=="","JOIN_GPU_HIDDEN");need(not OUT.exists(),"JOIN_EXISTS")
 # Public/runtime pinning is performed before source access; no reference contents.
 state=fence(c,ct,args.mode)
 for path,h in c["pins"].items():
  if (ROOT/path).is_relative_to(SOURCE) or (ROOT/path).is_relative_to(HIST):need(file_sha(safe(ROOT/path))==h,"SOURCE_OR_DIGEST_PIN_DRIFT")
 t,count=get_tokenizers()
 if args.mode=="preflight":
  p,rows,ix=inputs(c,ct);dig=prompts(t,rows,ix);need(state["denied"]==0,"IO_DENIAL")
  PREF.mkdir(mode=0o700)
  dh=save(PREF/"PrivatePromptDigests51.json",dig)
  r={"status":"PASS_REMOTE_SOURCE_ONLY_PREFLIGHT","execution_contract_sha256":args.contract_sha256,"cases":51,"cohorts":ct["cohorts"],"prompt_digest_sha256":dh,"historical_prompt_hash_matches":51,"historical_token_count_matches":51,"tokens_min":min(x["tokens"] for x in dig),"tokens_max":max(x["tokens"] for x in dig),"reference_outputs_read":0,"target_inputs_read":0,"application_io_denials":state["denied"],"model_generation_calls":0,"mapping_release":0}
  print(json.dumps({**r,"receipt_sha256":save(PREF/"PreflightReceipt.json",r)}),flush=True);return
 pf=read(PREF/"PreflightReceipt.json",args.preflight_sha256)
 need(pf["status"]=="PASS_REMOTE_SOURCE_ONLY_PREFLIGHT" and pf["execution_contract_sha256"]==args.contract_sha256 and pf["cases"]==51,"PREFLIGHT_GATE")
 dig=read(PREF/"PrivatePromptDigests51.json",pf["prompt_digest_sha256"])
 if args.mode=="generate":
  torch.manual_seed(ct["generation"]["seed"])
  model=AutoModelForCausalLM.from_pretrained(str(MODEL),local_files_only=True,trust_remote_code=False,torch_dtype=torch.bfloat16,device_map={"":0},attn_implementation="sdpa").eval()
  need(next(model.parameters()).device.type=="cuda" and next(model.parameters()).device.index==0,"MODEL_DEVICE")
  torch.cuda.reset_peak_memory_stats()
  print("PASS_PINNED_QWEN_MODEL_LOAD",flush=True)
  p,rows,ix=inputs(c,ct);need(prompts(t,rows,ix)==dig,"PROMPT_DIGEST_DRIFT")
  need(state["denied"]==0,"IO_DENIAL")
  REAL.mkdir(mode=0o700);start=time.monotonic();receipts={};total_calls=0;offset=0
  for k,bs in enumerate(ct["expected_batch_sizes"],1):
   dest=REAL/("batch_"+str(k).zfill(2));dest.mkdir(mode=0o700)
   hashes={};summary=collections.Counter()
   for pos,item in enumerate(rows[offset:offset+bs],offset+1):
    s=item["source"];ev=evidence(s);ctx=item["context"];q0=[ctx["label_query"],ctx["context_query"]]
    prompt=t.apply_chat_template(messages(ev),add_generation_prompt=True,tokenize=False)
    z=t([prompt],return_tensors="pt",add_special_tokens=False).to("cuda:0")
    need(sha(prompt.encode())==dig[pos-1]["prompt_sha256"] and sha(canon(z["input_ids"][0].tolist()))==dig[pos-1]["input_token_ids_sha256"],"CASE_PROMPT_DRIFT")
    ti=time.monotonic();total_calls+=1
    with torch.inference_mode():g=model.generate(**z,max_new_tokens=384,do_sample=False,use_cache=True)
    ids=g[0,z["input_ids"].shape[1]:].tolist();raw=t.decode(ids,skip_special_tokens=True);elapsed=round(time.monotonic()-ti,3)
    h,err,v,st=classify(raw,ev,q0,count)
    x={"review_id":s["review_id"],"cohort":item["cohort"],"source_ref":s["source_ref"],"source_artifact_sha256":s["artifact_sha256"],"raw_completion":raw,"completion_sha256":sha(raw.encode()),"completion_token_ids":ids,"generated_tokens":len(ids),"prompt_sha256":dig[pos-1]["prompt_sha256"],"evidence":ev,"hypotheses":h,"structure_valid":err is None,"validation_error":err,"views":v,"view_stats":st,"runtime_seconds":elapsed,"model_output_hypothesis_only":True,"scientific_mapping_release":False}
    need(state["denied"]==0,"IO_DENIAL")
    name="Case_"+str(pos).zfill(3)+".json";hashes[name]=save(dest/name,x);stats_add(summary,x)
    print(json.dumps({"batch":k,"ordinal":pos,"structure_valid":x["structure_valid"],"identity_abstain":st["identity_abstain"],"tokens":len(ids),"seconds":elapsed}),flush=True)
   offset+=bs
   rc={"status":"PASS_SOURCE_ONLY_BATCH_FREEZE","batch":k,"contract_sha256":c["experiment_sha256"],"runtime_adapter_sha256":args.contract_sha256,"runtime_manifest_sha256":c["pins"][str((PREP/"RemoteModelManifest.json").relative_to(ROOT))],"smoke_receipt_sha256":c["pins"][str((PREP/"A28P41B4FinalVerificationReceipt.json").relative_to(ROOT))],"source_projection_receipt_sha256":ct["source_projection_receipt_sha256"],"preflight_receipt_sha256":args.preflight_sha256,"counts":dict(summary),"case_file_hashes":hashes,"reference_outputs_read":0,"target_inputs_read":0,"application_io_denials":state["denied"],"mapping_release":0}
   receipts[str(k)]=save(dest/"BatchReceipt.json",rc);print(json.dumps({"batch":k,"counts":dict(summary),"batch_receipt_sha256":receipts[str(k)]}),flush=True)
  need(offset==total_calls==51 and state["denied"]==0,"COMPLETE_RUN")
  r={"status":"PASS_REMOTE_SOURCE_ONLY_GENERATION_COMPLETE","execution_contract_sha256":args.contract_sha256,"preflight_receipt_sha256":args.preflight_sha256,"batch_receipt_sha256":receipts,"model_generation_calls":total_calls,"generation_retries":0,"physical_gpu_uuid":GPU_UUID,"actual_torch_uuid":str(prop.uuid),"peak_gpu_allocated_bytes":torch.cuda.max_memory_allocated(0),"wall_generation_seconds":round(time.monotonic()-start,3),"reference_outputs_read":0,"target_inputs_read":0,"application_io_denials":state["denied"],"mapping_release":0}
  print(json.dumps({**r,"receipt_sha256":save(REAL/"GenerationReceipt.json",r)}),flush=True);return
 # Independent CPU join of all sealed raw completions, no reference lookup.
 p,rows,ix=inputs(c,ct);need(prompts(t,rows,ix)==dig,"JOIN_PROMPT_DRIFT")
 gr_path=REAL/"GenerationReceipt.json";gr=json.loads(gr_path.read_bytes());gh=file_sha(gr_path)
 need(gr["status"]=="PASS_REMOTE_SOURCE_ONLY_GENERATION_COMPLETE" and gr["execution_contract_sha256"]==args.contract_sha256 and gr["preflight_receipt_sha256"]==args.preflight_sha256 and gr["model_generation_calls"]==51 and gr["generation_retries"]==gr["reference_outputs_read"]==gr["target_inputs_read"]==gr["application_io_denials"]==gr["mapping_release"]==0 and gr["physical_gpu_uuid"]==GPU_UUID and gr["actual_torch_uuid"]==GPU_UUID[4:],"GENERATION_RECEIPT")
 need(set(gr["batch_receipt_sha256"])=={str(i) for i in range(1,8)},"BATCH_SET")
 output=[];summary=collections.defaultdict(collections.Counter);diag=collections.defaultdict(collections.Counter)
 for k,bs in enumerate(ct["expected_batch_sizes"],1):
  dest=REAL/("batch_"+str(k).zfill(2));br=read(dest/"BatchReceipt.json",gr["batch_receipt_sha256"][str(k)])
  need(br["status"]=="PASS_SOURCE_ONLY_BATCH_FREEZE" and br["batch"]==k and br["contract_sha256"]==c["experiment_sha256"] and br["runtime_adapter_sha256"]==args.contract_sha256 and br["preflight_receipt_sha256"]==args.preflight_sha256 and br["source_projection_receipt_sha256"]==ct["source_projection_receipt_sha256"] and br["runtime_manifest_sha256"]==c["pins"][str((PREP/"RemoteModelManifest.json").relative_to(ROOT))] and br["smoke_receipt_sha256"]==c["pins"][str((PREP/"A28P41B4FinalVerificationReceipt.json").relative_to(ROOT))],"BATCH_BINDING")
  need(br["reference_outputs_read"]==br["target_inputs_read"]==br["application_io_denials"]==br["mapping_release"]==0 and len(br["case_file_hashes"])==bs,"BATCH_SCOPE")
  bc=collections.Counter()
  for name,hsh in sorted(br["case_file_hashes"].items()):
   i=len(output);need(name=="Case_"+str(i+1).zfill(3)+".json","CASE_ORDER")
   x=read(dest/name,hsh);it=rows[i];s=it["source"];ctx=it["context"];ev=evidence(s);q0=[ctx["label_query"],ctx["context_query"]]
   need(x["review_id"]==s["review_id"] and x["cohort"]==it["cohort"] and x["source_ref"]==s["source_ref"] and x["source_artifact_sha256"]==s["artifact_sha256"] and x["evidence"]==ev and x["prompt_sha256"]==dig[i]["prompt_sha256"],"SOURCE_BINDING")
   need(x["completion_sha256"]==sha(x["raw_completion"].encode()) and len(x["completion_token_ids"])==x["generated_tokens"]<=384 and t.decode(x["completion_token_ids"],skip_special_tokens=True)==x["raw_completion"],"RAW_COMPLETION")
   hy,err,v,st=classify(x["raw_completion"],ev,q0,count)
   need((hy,err,v,st)==(x["hypotheses"],x["validation_error"],x["views"],x["view_stats"]) and x["structure_valid"]==(err is None),"REVALIDATION_DRIFT")
   need(v["O0"]==q0[0] and v["O1"]==q0[1] and all(v[z] is None or count(v[z])<=64 for z in ("I","S","C","R")),"CHANNEL_INVARIANTS")
   need(x["model_output_hypothesis_only"] and x["scientific_mapping_release"] is False,"OUTPUT_RELEASE")
   output.append({"review_id":x["review_id"],"cohort":x["cohort"],"source_ref":x["source_ref"],"source_artifact_sha256":x["source_artifact_sha256"],"case_record_sha256":hsh,"structure_valid":x["structure_valid"],"views":v,"view_stats":st})
   stats_add(bc,x);stats_add(summary[x["cohort"]],x);diagnostics(diag[x["cohort"]],x)
  need(dict(bc)==br["counts"],"BATCH_RECOUNT")
 need(len(output)==51 and len({x["review_id"] for x in output})==51 and state["denied"]==0,"JOIN_COMPLETE")
 OUT.mkdir(mode=0o700)
 vh=save(OUT/"PrivateLLMChannelViews51.json",{"version":"A2.8-P4-CHANNEL-VIEWS-v0.1","rows":output,"budgets":p["budgets"],"reference_outputs_included":False,"mapping_release":False})
 r={"status":"PASS_SOURCE_ONLY_LLM_HYPOTHESIS_FREEZE","contract_sha256":c["experiment_sha256"],"remote_execution_contract_sha256":args.contract_sha256,"preflight_receipt_sha256":args.preflight_sha256,"runtime_manifest_sha256":c["pins"][str((PREP/"RemoteModelManifest.json").relative_to(ROOT))],"smoke_receipt_sha256":c["pins"][str((PREP/"A28P41B4FinalVerificationReceipt.json").relative_to(ROOT))],"generation_receipt_sha256":gh,"batch_receipt_sha256":gr["batch_receipt_sha256"],"private_views_sha256":vh,"cases":51,"scope_budgets":204,"cohorts":{k:dict(v) for k,v in summary.items()},"diagnostics":{k:{**v,"generation_seconds":round(v["generation_seconds"],3)} for k,v in diag.items()},"original_query_preservation":51,"reference_outputs_read":0,"target_inputs_read":0,"application_io_denials":state["denied"],"model_generation_calls":51,"generation_retries":0,"new_confirmation_set":False,"scientific_reference_qualified":False,"mapping_release":0}
 print(json.dumps({**r,"receipt_sha256":save(OUT/"LLMQueryFreezeReceipt.json",r)},ensure_ascii=False),flush=True)
if __name__=="__main__":main()
