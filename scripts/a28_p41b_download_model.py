#!/usr/bin/env python3
"""Download only the pinned public Qwen files on node01; no scientific inputs or GPU."""
import hashlib,json,os,re,socket,subprocess,urllib.parse
from pathlib import Path
assert socket.gethostname()=="node01","HOST_MISMATCH_STOP"
ROOT=Path.cwd().resolve()
assert str(ROOT)=="/data/home/zcd/projects/NutriFoundation"
PLAN=Path("configs/udf/u3r2p2a2/A28P4RemoteRuntimeProvisioning_v0.2.json")
EXPECTED="5485f3ec2baf7974298f445c26705c833a3c8b61c70822e81050042d4ba394fa"
OUT=Path("runs/B2/U3-B/C2/R2/P2/A2/p4_remote_preparation_001")
def sha(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
 return h.hexdigest()
def verify(p,x):
 return p.is_file() and not p.is_symlink() and p.stat().st_size==x["size"] and sha(p)==x["sha256"]
def save(p,obj):
 raw=(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
 fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
 with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 return hashlib.sha256(raw).hexdigest()
def main():
 assert sha(PLAN)==EXPECTED
 p=json.loads(PLAN.read_bytes());m=p["selected_model"];d=Path(m["model_directory"])
 assert m["repo"]=="Qwen/Qwen3-4B-Instruct-2507" and d.resolve().is_relative_to(ROOT/".runtime/models")
 assert d.is_dir() and not d.is_symlink() and not (OUT/"RemoteModelManifest.json").exists()
 files=m["files"];assert len(files)==14
 total=0;results=[]
 for x in sorted(files,key=lambda x:(x["name"].endswith(".safetensors"),x["name"])):
  n=x["name"];assert "/" not in n and n not in (".","..") and re.fullmatch(r"[a-f0-9]{40}",x["file_revision"])
  dest=d/n;part=d/(n+".part")
  if dest.exists():
   assert verify(dest,x),"EXISTING_FILE_PIN_DRIFT"
  else:
   assert not dest.is_symlink() and not part.is_symlink()
   if part.exists():assert part.is_file() and part.stat().st_size<=x["size"],"PARTIAL_SIZE"
   if not part.exists() or part.stat().st_size!=x["size"]:
    url="https://modelscope.cn/api/v1/models/"+m["repo"]+"/repo?"+urllib.parse.urlencode({"Revision":x["file_revision"],"FilePath":n})
    print(json.dumps({"status":"DOWNLOAD_START","file":n,"expected_bytes":x["size"],"resume_bytes":part.stat().st_size if part.exists() else 0}),flush=True)
    subprocess.run(["curl","-q","--fail","--silent","--show-error","--location","--connect-timeout","15","--max-time","3600","--retry","2","--retry-delay","3","--continue-at","-","--max-filesize",str(x["size"]),"--output",str(part),url],check=True)
   assert verify(part,x),"COMPLETE_FILE_PIN_DRIFT"
   assert not dest.exists();part.rename(dest)
   assert verify(dest,x)
  total+=x["size"];results.append(x)
  print(json.dumps({"status":"VERIFIED_PUBLIC_FILE","file":n,"bytes":x["size"],"cumulative_verified_bytes":total}),flush=True)
 assert len(results)==14 and all(verify(d/x["name"],x) for x in results)
 rec={"version":"A2.8-P4-REMOTE-MODEL-MANIFEST-v0.2","status":"PASS_PUBLIC_MODEL_ARTIFACTS_VERIFIED","plan_sha256":EXPECTED,"model":m["repo"],"dtype":m["dtype"],"files":results,"verified_bytes":total,"model_directory":str(d),"generation_executed":False,"source_data_read":False,"mapping_release":0}
 print(json.dumps({"status":rec["status"],"receipt_sha256":save(OUT/"RemoteModelManifest.json",rec),"verified_bytes":total,"files":len(results)}),flush=True)
if __name__=="__main__":main()
