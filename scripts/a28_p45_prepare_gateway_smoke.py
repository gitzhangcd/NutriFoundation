#!/usr/bin/env python3
"""Build public synthetic P4-shaped messages, no reads of real source packs."""
from pathlib import Path
import sys,hashlib,json
ROOT=Path.cwd();sys.path.insert(0,str(ROOT/"src/u3r2p2a2"));from a28_p4_channels import SYSTEM,messages
assert hashlib.sha256(SYSTEM.encode()).hexdigest()=="5da46678c13a04491e7bfeed955322513d83033913105950b4456eccb3b3b874"
def ev(role,label,ingredients=()):
 return {"source_role":role,"evidence":[{"id":"N","kind":"native_label","text":label}]+[{"id":"I"+str(i),"kind":"reference_recipe_ingredient","text":x} for i,x in enumerate(ingredients,1)]}
cases=[{"case_id":i,"classification":"PUBLIC_SYNTHETIC","task_type":"generate","messages":messages(e)} for i,e in [
 ("oat_drink",ev("food ingredient","无糖燕麦饮")),
 ("egg_recipe",ev("reference recipe dish","香菇蒸鸡蛋",("香菇","鸡蛋"))),
 ("unknown_code",ev("food ingredient","合成未知代号食品ZXQ"))]]
p=ROOT/"configs/model_gateway/P4SyntheticCases_v0.1.json";assert not p.exists()
raw=(json.dumps(cases,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n").encode()
p.open("xb").write(raw);print("SYNTHETIC_CASES_SHA256="+hashlib.sha256(raw).hexdigest())
