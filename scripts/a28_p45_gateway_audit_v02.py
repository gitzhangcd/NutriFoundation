#!/usr/bin/env python3
"""Local P4 structure audit for an imported gateway batch. Not semantic Gold."""
from pathlib import Path
import argparse,sys,json,collections,hashlib,socket,os
ROOT=Path.cwd().resolve()
sys.path.insert(0,str(ROOT/"src/model_gateway"));import gateway_v02 as g
sys.path.insert(0,str(ROOT/"src/u3r2p2a2"));from a28_p4_channels import validate,SYSTEM
def main():
 p=argparse.ArgumentParser();p.add_argument("--batch",required=True);p.add_argument("--pack-sha",required=True);p.add_argument("--kind",choices=["mock","live"],required=True);a=p.parse_args()
 assert socket.gethostname()=="node01" and ROOT==g.NODE and os.environ.get("CUDA_VISIBLE_DEVICES")==""
 assert hashlib.sha256(SYSTEM.encode()).hexdigest()=="5da46678c13a04491e7bfeed955322513d83033913105950b4456eccb3b3b874"
 d=g.batchdir(ROOT,a.batch);pack=g.validate_pack(g.read(d/"TaskPack.json",a.pack_sha));ts=g.taskmap(pack)
 path=d/"incoming"/(a.kind+".json");raw=path.read_bytes();b=g.load_bytes(raw);ah=g.digest((d/"Approval.json").read_bytes()) if a.kind=="live" else None
 g.check_bundle(pack,a.pack_sha,b,g.read(d/"Approval.json",ah) if ah else None,ah)
 rows=[];by=collections.defaultdict(collections.Counter)
 for x in b["responses"]:
  t=ts[x["task_id"]];assert t["messages"][0]["content"]==SYSTEM
  r={"task_id":x["task_id"],"profile_id":x["profile_id"],"provider":x["provider"],"model_requested":x["model_requested"],"reasoning_effort_requested":x["reasoning_effort_requested"],"execution_mode":x["mode"],"execution_status":x["status"],"structure_valid":False,"validation_error":None,"identity_abstain":True}
  c=by[x["profile_id"]];c["received"]+=1
  if x["status"] in ("MOCK_ONLY","CLI_COMPLETED_UNATTESTED"):
   try:
    h=validate(x["raw_response"],json.loads(t["messages"][1]["content"]));r["structure_valid"]=True;r["identity_abstain"]=not bool(h["identity"])
    for k in ("identity","state","composition","region"):c[k+"_nonempty"]+=bool(h[k])
   except ValueError as e:r["validation_error"]=str(e)
  else:r["validation_error"]="EXECUTION_NOT_ADMITTED"
  c["structure_valid"]+=r["structure_valid"];c["identity_abstain"]+=r["identity_abstain"]
  rows.append(r)
 out={"status":"PASS_LOCAL_GATEWAY_STRUCTURE_AUDIT","batch":a.batch,"mode":b["mode"],"pack_sha256":a.pack_sha,"bundle_sha256":g.digest(raw),"responses":len(rows),"per_profile":{k:dict(v) for k,v in by.items()},"case_rows":rows,"model_quality_established":False,"scientific_reference_qualified":False,"real_provider_calls":0 if a.kind=="mock" else None,"billing_attested":False,"mapping_release":0}
 z=d/("P4StructureAudit_"+a.kind+".json");h=g.seal(z,out)
 print(json.dumps({k:v for k,v in out.items() if k!="case_rows"}|{"audit_sha256":h},ensure_ascii=False))
if __name__=="__main__":main()
