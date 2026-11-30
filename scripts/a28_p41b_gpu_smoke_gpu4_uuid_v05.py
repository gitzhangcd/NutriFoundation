#!/usr/bin/env python3
"""A2.8 P4.1-B synthetic-only remote GPU qualification. No source/reference inputs.
Requires completely verified project-local model and environment manifests.
No GPU allocation when a shared card is ineligible. No auto launch or retry.
"""
import csv,hashlib,json,os,re,socket,subprocess,sys,time
from pathlib import Path
ROOT=Path.cwd().resolve()
assert socket.gethostname()=="node01" and str(ROOT)=="/data/home/zcd/projects/NutriFoundation","HOST_OR_WORKSPACE_STOP"
BASE=ROOT/".runtime"
B=ROOT/"runs/B2/U3-B/C2/R2/P2/A2/p4_remote_preparation_001"
PLAN=ROOT/"configs/udf/u3r2p2a2/A28P4RemoteRuntimeProvisioning_v0.2.json"
PLAN_SHA="5485f3ec2baf7974298f445c26705c833a3c8b61c70822e81050042d4ba394fa"
GPU_UUID="GPU-58624804-78c2-6724-7b3a-fd00f8812252"
UUID_POLICY_SHA="6dd914ddeff6c354300482582c7fe16801f1b194023ae0510b34f7fd85fede1c"
OUT=ROOT/"runs/B2/U3-B/C2/R2/P2/A2/p4_remote_smoke_001"
Q=["nvidia-smi","--query-gpu=index,memory.used,memory.total,utilization.gpu","--format=csv"]
def sha(p):
 h=hashlib.sha256()
 with Path(p).open("rb") as f:
  for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
 return h.hexdigest()
def readj(p):return json.loads(Path(p).read_bytes())
def save(p,x):
 raw=(json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n").encode()
 fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
 with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 return hashlib.sha256(raw).hexdigest()
def select(snapshot):
 eligible=[]
 seen=set()
 for a in list(csv.reader(snapshot.splitlines()))[1:]:
  if len(a)!=4:raise ValueError("GPU_CSV")
  idx=int(a[0].strip());assert idx not in seen;seen.add(idx)
  if idx!=4:continue
  if not all(re.match(r"^\s*\d+",v) for v in a[1:]):continue
  used,total,util=[int(re.match(r"^\s*(\d+)",v).group(1)) for v in a[1:]]
  if total-used>=20480 and util<=10:eligible.append((util,used-total,idx,total-used))
 return min(eligible) if eligible else None
def gpu_identity(idx):
 assert idx==4,"PHYSICAL_GPU4_REQUIRED"
 raw=subprocess.run(["nvidia-smi","-i","4","--query-gpu=index,pci.bus_id,uuid","--format=csv,noheader"],capture_output=True,text=True,check=True).stdout
 rows=list(csv.reader(raw.splitlines()))
 assert len(rows)==1 and len(rows[0])==3,"GPU4_IDENTITY_ROWS"
 i=int(rows[0][0].strip());bus=rows[0][1].strip();uuid=rows[0][2].strip()
 assert i==4 and uuid==GPU_UUID and bus.upper()=="00000000:AA:00.0","PHYSICAL_GPU4_UUID_OR_BUS_MISMATCH"
 return i,bus,uuid
def env():
 paths={"HOME":"runtime-home","HF_HOME":"cache/hf","PIP_CACHE_DIR":"cache/pip","TMPDIR":"tmp","XDG_CACHE_HOME":"cache/xdg","TORCH_HOME":"cache/torch","TRITON_CACHE_DIR":"cache/triton","CUDA_CACHE_PATH":"cache/cuda"}
 for k,v in paths.items():os.environ[k]=str(BASE/v)
 os.environ.update({"HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1","HF_HUB_DISABLE_IMPLICIT_TOKEN":"1","HF_HUB_DISABLE_TELEMETRY":"1","DO_NOT_TRACK":"1","TOKENIZERS_PARALLELISM":"false","PYTHONNOUSERSITE":"1","PYTHONDONTWRITEBYTECODE":"1","OMP_NUM_THREADS":"2","MKL_NUM_THREADS":"2","OPENBLAS_NUM_THREADS":"2"})
 for k in ("HF_TOKEN","HUGGINGFACE_HUB_TOKEN","HUGGING_FACE_HUB_TOKEN"):os.environ.pop(k,None)
def main():
 assert os.environ.get("CUDA_VISIBLE_DEVICES")==GPU_UUID,"GPU4_UUID_EXPLICIT_ENV_REQUIRED"
 uuid_policy=ROOT/"configs/udf/u3r2p2a2/Node01GPU4UUIDBindingPolicy_v0.1.json"
 assert sha(uuid_policy)==UUID_POLICY_SHA and readj(uuid_policy)["physical_gpu_uuid"]==GPU_UUID,"GPU4_UUID_POLICY_DRIFT"
 policy=ROOT/"configs/udf/u3r2p2a2/Node01GPU4ExecutionPolicy_v0.1.json"
 assert sha(policy)=="14312e33b45110c1edc231e87359d11bab5170923be1e6e71ec55f13a05a3eb2" and readj(policy)["physical_gpu_index"]==4,"GPU4_POLICY_DRIFT"
 assert not OUT.exists(),"SMOKE_OUTPUT_EXISTS"
 assert sha(PLAN)==PLAN_SHA
 plan=readj(PLAN);p0=ROOT/"configs/udf/u3r2p2a2/A28P4LLMExperiment_v0.1.json";assert sha(p0)==plan["parent_experiment_sha256"]
 prior=readj(p0)
 for p,h in prior["code_sha256"].items():assert sha(ROOT/p)==h
 em=B/"RemoteEnvironmentManifest.json";mm=B/"RemoteModelManifest.json";tr=B/"E5TokenizerReceipt.json"
 if not all(p.is_file() for p in (em,mm,tr)):
  print("HOLD_PROVISIONING_NOT_COMPLETE",flush=True);return
 e=readj(em);m=readj(mm);t=readj(tr)
 assert e["status"]=="PASS_PINNED_PYTHON_IMPORTS_CUDA_BUILD_ONLY" and e["torch_cuda_build"]=="12.8"
 assert m["status"]=="PASS_PUBLIC_MODEL_ARTIFACTS_VERIFIED" and m["plan_sha256"]==PLAN_SHA and len(m["files"])==len(plan["selected_model"]["files"])==14 and {x["name"]:x for x in m["files"]}=={x["name"]:x for x in plan["selected_model"]["files"]}
 d=(ROOT/m["model_directory"]).resolve();assert d.is_relative_to(BASE/"models")
 for x in m["files"]:
  p=d/x["name"];assert p.is_file() and not p.is_symlink() and p.stat().st_size==x["size"] and sha(p)==x["sha256"],"MODEL_FILE_DRIFT"
 tokpath=ROOT/t["path"];assert sha(tokpath)==prior["e5_tokenizer_sha256"]
 snapshot=subprocess.run(Q,check=True,capture_output=True,text=True).stdout
 print(snapshot,flush=True)
 choice=select(snapshot)
 if choice is None:
  print("HOLD_GPU4_BUSY_OR_INSUFFICIENT_NO_FALLBACK",flush=True);return
 util,_,idx,free=choice;assert idx==4
 _,bus,uuid=gpu_identity(idx)
 # Snapshot again just before selecting and exposing the device.
 latest=subprocess.run(Q,check=True,capture_output=True,text=True).stdout
 now=select(latest)
 if now is None or now[2]!=idx:
  print("HOLD_GPU_STATE_CHANGED",flush=True);return
 # Fail closed if another compute process has appeared since admission.
 apps=subprocess.run(["nvidia-smi","-i","4","--query-compute-apps=pid","--format=csv,noheader,nounits"],capture_output=True,text=True,check=True).stdout.strip()
 if apps and apps!="No running processes found":
  print("HOLD_GPU4_PROCESS_APPEARED_NO_FALLBACK",flush=True);return
 env();os.environ["CUDA_DEVICE_ORDER"]="PCI_BUS_ID";assert os.environ.get("CUDA_VISIBLE_DEVICES")==GPU_UUID,"GPU4_UUID_ENV_DRIFT"
 import importlib.metadata as md
 import torch,transformers
 from transformers import AutoTokenizer,AutoModelForCausalLM
 from tokenizers import Tokenizer
 assert torch.__version__==e["torch"] and torch.version.cuda=="12.8" and transformers.__version__==e["transformers"]
 assert {x.metadata["Name"]:x.version for x in md.distributions()}==e["packages"],"INSTALLED_PACKAGE_DRIFT"
 assert torch.cuda.is_available() and torch.cuda.device_count()==1
 prop=torch.cuda.get_device_properties(0)
 if hasattr(prop,"uuid"):
  def norm(x):return re.sub(r"[^0-9a-f]","",str(x).lower().replace("gpu-",""))
  assert norm(prop.uuid)==norm(uuid)==norm(GPU_UUID),"CUDA_DEVICE_UUID_MISMATCH"
  print(json.dumps({"status":"PASS_PHYSICAL_GPU4_UUID","actual_torch_uuid":str(prop.uuid),"physical_gpu_index":idx,"cuda_visible_devices":os.environ["CUDA_VISIBLE_DEVICES"],"visible_count":torch.cuda.device_count()}),flush=True)
 else:raise RuntimeError("CUDA_UUID_UNAVAILABLE_FAIL_CLOSED")
 assert torch.cuda.is_bf16_supported(),"BF16_UNAVAILABLE"
 assert torch.cuda.mem_get_info(0)[0]>=20480*1024*1024,"CUDA_FREE_MEMORY_CHANGED"
 # Application-layer read fence. Native extensions are not an OS sandbox.
 state={"denied":0}
 def hook(event,args):
  if event in ("socket.connect","socket.bind","socket.getaddrinfo","subprocess.Popen","os.system","os.exec","os.posix_spawn"):
   state["denied"]+=1;raise PermissionError("NO_EXTERNAL_DISPATCH")
  if event!="open" or isinstance(args[0],int):return
  p=Path(os.fsdecode(args[0])).resolve();mode=args[1] or "";flags=args[2] or 0
  writing=any(x in mode for x in "wax+") or flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND)
  protected=[Path("/data/home/zcd/nutridata"),Path("/data/home/zcd/recipe1m"),Path("/data/home/zcd/opt"),Path("/data/home/zcd/.ssh")]
  if any(p.is_relative_to(x) for x in protected):
   state["denied"]+=1;raise PermissionError("PROTECTED_INPUT")
  if p.is_relative_to(ROOT):
   allowed=p.is_relative_to(BASE) or p.is_relative_to(ROOT/"src") or p.is_relative_to(ROOT/"configs") or p.is_relative_to(OUT)
   if not allowed or (writing and not (p.is_relative_to(BASE/"cache") or p.is_relative_to(BASE/"tmp") or p.is_relative_to(OUT))):
    state["denied"]+=1;raise PermissionError("PROJECT_IO_DENIED")
  elif writing:
   state["denied"]+=1;raise PermissionError("EXTERNAL_WRITE_DENIED")
 # Use exact frozen synthetic cases and channel implementation; no raw source data.
 sys.path.insert(0,str(ROOT/"src/u3r2p2a2"))
 from a28_p4_run import smoke_sources
 from a28_p4_channels import SYSTEM,evidence,messages,validate,channel_views
 assert hashlib.sha256(SYSTEM.encode()).hexdigest()==prior["prompt_sha256"]
 receipt_pins={"environment":sha(em),"model":sha(mm),"e5_tokenizer":sha(tr)}
 sys.addaudithook(hook)
 torch.manual_seed(prior["generation"]["seed"])
 x=torch.ones((32,32),dtype=torch.bfloat16,device="cuda:0")
 assert float((x@x)[0,0].item())==32.0
 print("PASS_CUDA_BF16_TENSOR_TEST",flush=True)
 del x
 torch.cuda.reset_peak_memory_stats()
 et=Tokenizer.from_file(str(tokpath));et.no_truncation();et.no_padding()
 tok=AutoTokenizer.from_pretrained(str(d),local_files_only=True,trust_remote_code=False)
 model=AutoModelForCausalLM.from_pretrained(str(d),local_files_only=True,trust_remote_code=False,torch_dtype=torch.bfloat16,device_map={"":0},attn_implementation="sdpa").eval()
 print("PASS_PINNED_QWEN_MODEL_LOAD",flush=True)
 OUT.mkdir(mode=0o700)
 rows=[]
 for i,(s,q0) in enumerate(smoke_sources(),1):
  ev=evidence(s);prompt=tok.apply_chat_template(messages(ev),add_generation_prompt=True,tokenize=False)
  z=tok([prompt],return_tensors="pt",add_special_tokens=False).to("cuda:0")
  t0=time.monotonic()
  with torch.inference_mode():g=model.generate(**z,max_new_tokens=384,do_sample=False,use_cache=True)
  raw=tok.decode(g[0,z["input_ids"].shape[1]:],skip_special_tokens=True)
  sec=round(time.monotonic()-t0,3)
  try:h=validate(raw,ev);valid=True;err=None
  except ValueError as ex:h=None;valid=False;err=str(ex)
  views,stats=channel_views(h,ev,q0,lambda x:len(et.encode(x).ids))
  rows.append({"synthetic_case":i,"raw_completion":raw,"completion_sha256":hashlib.sha256(raw.encode()).hexdigest(),"structure_valid":valid,"validation_error":err,"hypotheses":h,"views":views,"view_stats":stats,"runtime_seconds":sec})
  print(json.dumps({"synthetic_case":i,"structure_valid":valid,"identity_abstain":stats["identity_abstain"],"seconds":sec}),flush=True)
 assert len(rows)==4 and state["denied"]==0
 n=sum(x["structure_valid"] for x in rows);k=sum(x["structure_valid"] and not x["view_stats"]["identity_abstain"] for x in rows)
 report={"version":"A2.8-P4-REMOTE-SMOKE-v0.2","status":"PASS_REMOTE_SYNTHETIC_GENERATION_SMOKE" if n>=3 and k>=2 else "HOLD_REMOTE_SYNTHETIC_GENERATION_SMOKE","plan_sha256":PLAN_SHA,"parent_contract_sha256":plan["parent_experiment_sha256"],"receipt_pins":receipt_pins,"gpu_index":idx,"gpu_policy_sha256":"14312e33b45110c1edc231e87359d11bab5170923be1e6e71ec55f13a05a3eb2","gpu_uuid":uuid,"actual_torch_uuid":str(prop.uuid),"uuid_binding_policy_sha256":UUID_POLICY_SHA,"gpu_pci_bus":bus,"cuda_visible_devices":os.environ["CUDA_VISIBLE_DEVICES"],"cuda_tensor_test_passed":True,"synthetic_cases":4,"valid_structures":n,"nonabstaining_cases":k,"completion_file_sha256":save(OUT/"SyntheticCompletions.json",rows),"peak_gpu_allocated_bytes":torch.cuda.max_memory_allocated(0),"source_data_read":False,"reference_outputs_read":0,"application_io_denials":state["denied"],"mapping_release":0}
 print(json.dumps({**report,"receipt_sha256":save(OUT/"RemoteSmokeReceipt.json",report)}),flush=True)
if __name__=="__main__":main()
