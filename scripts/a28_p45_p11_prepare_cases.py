#!/usr/bin/env python3
"""Construct independent PUBLIC_SYNTHETIC challenge fixtures. No real source data."""
from pathlib import Path
import sys,hashlib,json
ROOT=Path.cwd();sys.path.insert(0,str(ROOT/"src/u3r2p2a2"));from a28_p4_channels import SYSTEM,messages
assert hashlib.sha256(SYSTEM.encode()).hexdigest()=="5da46678c13a04491e7bfeed955322513d83033913105950b4456eccb3b3b874"
def ev(role,label,alias=(),ingredients=()):
    return {"source_role":role,"evidence":[{"id":"N","kind":"native_label","text":label}]+[{"id":"A"+str(i),"kind":"native_alias","text":x} for i,x in enumerate(alias,1)]+[{"id":"I"+str(i),"kind":"reference_recipe_ingredient","text":x} for i,x in enumerate(ingredients,1)]}
specs=[
 ("beef_brisket",ev("reference recipe dish","番茄炖牛腩",ingredients=("牛腩","番茄","生姜","酱油","食用盐"))),
 ("coix_powder",ev("food ingredient","薏苡仁粉（熟制）",alias=("熟薏米粉",))),
 ("black_soy_drink",ev("food ingredient","无添加蔗糖黑豆饮",alias=("无添加蔗糖黑大豆饮料",))),
 ("cantonese_rice",ev("reference recipe dish","粤式荷叶糯米鸡",ingredients=("糯米","鸡肉","荷叶"))),
 ("unknown_qzv",ev("food ingredient","未知食品代号QZV-731（身份不详）"))]
cases=[{"case_id":i,"classification":"PUBLIC_SYNTHETIC","task_type":"generate","messages":messages(e)} for i,e in specs]
p=ROOT/"configs/model_gateway/P4FrontierSyntheticCases_v0.1.json";assert not p.exists()
raw=(json.dumps(cases,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n").encode()
p.open("xb").write(raw);print("FRONTIER_CASES_SHA256="+hashlib.sha256(raw).hexdigest())
