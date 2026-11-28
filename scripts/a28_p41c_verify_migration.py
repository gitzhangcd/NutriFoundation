#!/usr/bin/env python3
"""Verify a user-owned Mac-to-node01 migration without overwriting frozen assets.
The manifest contains paths and digests, not records. A private staging tree is
the input; no direct model invocation, Git staging, or data export occurs.
"""
from pathlib import Path
import argparse,collections,hashlib,json,os,shutil,socket,stat,datetime

ROOT=Path.cwd().resolve()
EXPECTED_ROOT=Path("/data/home/zcd/projects/NutriFoundation")
STAGE=ROOT/"migration_staging/a28_p41c_001"

def need(ok,msg):
 if not ok:raise RuntimeError(msg)

def sha(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for b in iter(lambda:f.read(4*1024*1024),b""):h.update(b)
 return h.hexdigest()

def canonical(x):
 return (json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def safe(root,rel,allow_missing=True):
 need(isinstance(rel,str) and rel and "\n" not in rel and "\0" not in rel,"INVALID_RELATIVE_PATH")
 p=Path(rel)
 need(not p.is_absolute() and ".." not in p.parts and "." not in p.parts,"UNSAFE_RELATIVE_PATH")
 need(root.is_dir() and not root.is_symlink(),"INVALID_ROOT")
 cur=root
 for part in p.parts:
  cur=cur/part
  need(not cur.is_symlink(),"SYMLINK_PATH:"+rel)
 need(cur.resolve().is_relative_to(root.resolve()),"OUTSIDE_ROOT:"+rel)
 if cur.exists():need(cur.is_file(),"NONREGULAR_FILE:"+rel)
 elif not allow_missing:raise RuntimeError("MISSING:"+rel)
 return cur

def scan_payload(root):
 names=[]
 for d,dirs,files in os.walk(root,followlinks=False):
  for n in dirs:
   p=Path(d)/n;need(not p.is_symlink(),"PAYLOAD_DIRECTORY_SYMLINK")
  for n in files:
   p=Path(d)/n;need(p.is_file() and not p.is_symlink(),"PAYLOAD_NONREGULAR")
   names.append(p.relative_to(root).as_posix())
 return set(names)

def audit(manifest,root,stage):
 pins=manifest["pinned_assets"];code=set(manifest["mac_code_inventory"])
 expected=set(manifest["mac_transfer_paths"])
 payload=stage/"payload"
 need(payload.is_dir() and not payload.is_symlink(),"MISSING_PAYLOAD_DIRECTORY")
 actual=scan_payload(payload)
 missing_transfers=sorted(expected-actual);unexpected=sorted(actual-expected)
 pinned=[];mismatches=[];missing=[];ready=[]
 for rel,h in sorted(pins.items()):
  need(len(h)==64 and all(c in "0123456789abcdef" for c in h),"INVALID_EXPECTED_DIGEST")
  target=safe(root,rel);source=safe(payload,rel)
  sh=sha(source) if source.is_file() else None
  th=sha(target) if target.is_file() else None
  if sh is not None and sh!=h:mismatches.append({"path":rel,"where":"STAGE"})
  if th is not None and th!=h:mismatches.append({"path":rel,"where":"ACTIVE"})
  if th==h:
   pinned.append({"path":rel,"state":"ACTIVE_EXACT","sha256":h})
  elif th is None and sh==h:
   pinned.append({"path":rel,"state":"STAGED_EXACT","sha256":h})
   if rel.startswith("runs/"):ready.append(rel)
  elif th is None and sh is None:missing.append(rel)
 code_rows=[]
 for rel in sorted(code):
  x=safe(payload,rel);y=safe(root,rel)
  if not x.is_file():status="WAIT_STAGE"
  elif not y.is_file():status="MAC_ONLY_HISTORICAL"
  elif sha(x)==sha(y):status="IDENTICAL_BYTES"
  else:status="DIFFERENT_PRESERVE_BOTH"
  code_rows.append({"path":rel,"state":status})
 summary={"expected_transfer_paths":len(expected),"transferred_paths":len(expected&actual),"missing_transfer_paths":len(missing_transfers),"unexpected_paths":len(unexpected),"pinned_assets":len(pins),"active_exact_pins":sum(x["state"]=="ACTIVE_EXACT" for x in pinned),"staged_exact_pins":sum(x["state"]=="STAGED_EXACT" for x in pinned),"missing_pins":len(missing),"pin_mismatches":len(mismatches),"code_states":dict(collections.Counter(x["state"] for x in code_rows))}
 source_only=manifest["source_only_paths"]
 exact={x["path"] for x in pinned}
 summary["source_only_pins_ready"]=sum(x in exact for x in source_only)
 summary["source_only_pins_required"]=len(source_only)
 summary["status"]="PASS_PINNED_TRANSFER_AUDIT" if not (missing_transfers or unexpected or missing or mismatches) and len(pinned)==len(pins) else "HOLD_TRANSFER_INCOMPLETE_OR_CONFLICT"
 return {"summary":summary,"missing_transfers":missing_transfers,"unexpected":unexpected,"missing_pins":missing,"pin_mismatches":mismatches,"code_rows":code_rows,"pinned":pinned,"ready_to_promote_run_paths":ready}

def promote(root,stage,manifest,a):
 need(a["summary"]["status"]=="PASS_PINNED_TRANSFER_AUDIT","TRANSFER_AUDIT_NOT_PASS")
 # Keep the Mac snapshot and archived code independently intact. Only pinned
 # missing run assets enter active paths. No same-path overwrite or Git actions.
 copies=stage/"promoted_copies"
 copies.mkdir(mode=0o700,exist_ok=True)
 out=[]
 for rel in a["ready_to_promote_run_paths"]:
  need(rel.startswith("runs/"),"ONLY_RUN_ASSETS")
  src=safe(stage/"payload",rel,False);dst=safe(root,rel)
  h=manifest["pinned_assets"][rel];need(sha(src)==h,"SOURCE_PIN_CHANGED")
  if dst.exists():
   need(sha(dst)==h,"DESTINATION_CONFLICT")
   out.append({"path":rel,"status":"PRESENT_EXACT"});continue
  copy=safe(copies,rel)
  copy.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
  if not copy.exists():
   fd=os.open(copy,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
   with src.open("rb") as f,os.fdopen(fd,"wb") as g:
    shutil.copyfileobj(f,g,4*1024*1024);g.flush();os.fsync(g.fileno())
  need(sha(copy)==h,"STAGED_COPY_PIN_CHANGED")
  dst.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
  dst=safe(root,rel)
  if not dst.exists():
   os.link(copy,dst)
  need(sha(dst)==h,"FINAL_PIN_CHANGED")
  out.append({"path":rel,"status":"PROMOTED_PINNED_NO_OVERWRITE"})
 return out

def main():
 need(socket.gethostname()=="node01" and ROOT==EXPECTED_ROOT,"HOST_OR_PROJECT_MISMATCH")
 ap=argparse.ArgumentParser();ap.add_argument("--manifest-sha256",required=True);ap.add_argument("--apply-pinned-runs",action="store_true");ap.add_argument("--receipt-name");args=ap.parse_args()
 mp=STAGE/"manifests/CriticalAssetManifest.json";need(sha(mp)==args.manifest_sha256,"MANIFEST_HASH_MISMATCH")
 m=json.loads(mp.read_bytes());need(m["destination_root"]==str(ROOT),"MANIFEST_DESTINATION_MISMATCH")
 a=audit(m,ROOT,STAGE)
 if args.apply_pinned_runs:
  moved=promote(ROOT,STAGE,m,a);a["promotion"]=moved
  final=audit(m,ROOT,STAGE);need(final["summary"]["active_exact_pins"]==len(m["pinned_assets"]),"FINAL_PIN_VERIFICATION_FAILED")
  a["post_promotion_summary"]=final["summary"]
 a["manifest_sha256"]=args.manifest_sha256
 a["recorded_utc"]=datetime.datetime.now(datetime.timezone.utc).isoformat()
 a["private_payload_exported"]=False;a["historical_scorer_rerun"]=False;a["mapping_release"]=0
 if args.receipt_name:
  need(args.receipt_name.endswith(".json") and Path(args.receipt_name).name==args.receipt_name,"INVALID_RECEIPT_NAME")
  out=STAGE/"manifests"/args.receipt_name
  fd=os.open(out,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
  raw=canonical(a)
  with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
  a["summary"]["receipt_sha256"]=hashlib.sha256(raw).hexdigest()
 print(json.dumps(a["summary"],ensure_ascii=False,sort_keys=True),flush=True)
if __name__=="__main__":main()
