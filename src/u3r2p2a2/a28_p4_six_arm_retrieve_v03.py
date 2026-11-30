#!/usr/bin/env python3
"""P4.3 six-arm, reference-blind, fixed-universe R0 retrieval and rank freeze.
Exact historical Encoder and target parser definitions are extracted from pinned
source ASTs to avoid importing unrelated historical ingestion/admission modules.
Application audit hook is not an OS/native sandbox. No scientific mapping.
"""
import os,sys,json,hashlib,collections,time,socket,argparse,ast,csv,io,zipfile,posixpath,re,datetime
import pathlib as P
import xml.etree.ElementTree as E
from pathlib import Path
from types import SimpleNamespace
ROOT=Path.cwd().resolve()
B=ROOT/"runs/B2/U3-B/C2/R2/P2/A2"
DEST=B/"p4_candidate_retrieval_001"
RUNTIME=B/"p4_retrieval_runtime_001"
MODEL=ROOT/"runs/B2/U3-B/inputs/e5-small-xenova"
CONFIG=ROOT/"configs/udf/u3r2p2a2/A28P4SixArmRetrieval_v0.3.json"
SCOPES=("FoodOn","FDC_SR_Legacy","FNDDS","FOODON_EXTENSION")
SLOTS_ALL=("O0","O1","D0","D1","M0","M1","I","S","C","R")
SCOPE_N={"FoodOn":12362,"FDC_SR_Legacy":7793,"FNDDS":8690,"FOODON_EXTENSION":1174}
sys.path.insert(0,str(ROOT/"src/u3r2p2a2"))
from a28_p4_channels import ARMS,SLOTS,slot_plan,fuse,need

def canon(x):return (json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False)+"\n").encode()
def sha_bytes(x):return hashlib.sha256(x).hexdigest()
def sha_file(p):
 h=hashlib.sha256()
 with Path(p).open("rb") as f:
  for b in iter(lambda:f.read(4*1024*1024),b""):h.update(b)
 return h.hexdigest()
def safe(p):
 p=Path(p);need(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(ROOT),"PIN_PATH");return p
def read(p,h=None):
 raw=safe(p).read_bytes();need(h is None or sha_bytes(raw)==h,"PIN_DRIFT");return json.loads(raw)
def save(p,x):
 raw=x if isinstance(x,bytes) else canon(x)
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 return sha_bytes(raw)
def save_array(p,x):
 import numpy as np
 with Path(p).open("xb") as f:np.save(f,x,allow_pickle=False);f.flush();os.fsync(f.fileno())
 return sha_file(p)
def load_array(p,h):
 import numpy as np
 need(sha_file(safe(p))==h,"ARRAY_PIN")
 return np.load(p,allow_pickle=False)
def load_lines(p,h):
 need(sha_file(safe(p))==h,"LINES_PIN")
 with Path(p).open(encoding="utf8") as f:return [json.loads(x) for x in f if x.strip()]
def setup(c,mode,scope):
 # Imports source-free, only exact pinned runtime and source/query/target paths
 # admitted when the data-phase guard is installed.
 allowed={ROOT/x for x in c["pins"]}|{CONFIG,Path(__file__).resolve()}
 env=ROOT/".runtime/envs/p4-retrieval-cpu-v01"
 read_roots=[env,DEST]
 write_root=DEST/"query" if mode=="prepare" else DEST/"scopes"/scope if mode=="scope" else DEST/"freeze"
 state={"denied":0}
 def deny():state["denied"]+=1;raise PermissionError("P43_REFERENCE_BLIND_IO_DENIED")
 def hook(event,args):
  if event in ("subprocess.Popen","os.system","os.exec","os.posix_spawn","socket.connect","socket.bind","socket.getaddrinfo"):deny()
  if event!="open" or isinstance(args[0],int):return
  p=Path(os.fsdecode(args[0])).resolve();m=args[1] or "";fl=args[2] or 0
  writing=any(x in m for x in "wax+") or fl&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND)
  if p.is_relative_to(ROOT):
   if writing:
    if p.is_relative_to(write_root):return
   elif p in allowed or any(p.is_relative_to(x) for x in read_roots):return
   deny()
  elif writing:deny()
  elif not any(p.is_relative_to(Path(x)) for x in ("/usr","/lib","/lib64","/etc","/proc","/sys","/dev")):deny()
 sys.addaudithook(hook)
 return state
def extract_defs(path,names,assignments,env):
 tree=ast.parse(Path(path).read_text())
 nodes=[]
 for n in tree.body:
  if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name in names:nodes.append(n)
  elif isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and n.targets[0].id in assignments:nodes.append(n)
 got={n.name if isinstance(n,(ast.FunctionDef,ast.ClassDef)) else n.targets[0].id for n in nodes}
 need(got==set(names)|set(assignments),"PINNED_DEFINITION_SET")
 exec(compile(ast.Module(body=nodes,type_ignores=[]),str(path),"exec"),env)
 return env
def implementations():
 import numpy as np,onnxruntime as ort
 from tokenizers import Tokenizer
 env={"P":P,"E":E,"csv":csv,"io":io,"zipfile":zipfile,"posixpath":posixpath,"re":re}
 extract_defs(ROOT/"src/u3c1/run_c1.py",{"require","rows","unique","key","parse_standards"},{"EXT","BASE"},env)
 enc=extract_defs(ROOT/"src/u3b/run_u3b.py",{"Encoder"},set(),{"np":np,"ort":ort,"Tokenizer":Tokenizer,"require":env["require"]})["Encoder"]
 return enc,env["parse_standards"],env["key"]
def inputs(c):
 ct=read(ROOT/c["experiment_path"],c["pins"][c["experiment_path"]])
 need(ct["arms"]==list(ARMS) and ct["cohorts"]=={"EXPOSED19":19,"EXPOSED32":32},"EXPERIMENT")
 for a in ARMS:
  for s in SCOPES:need(slot_plan(a,s)==ct["slot_plans"][a]["extension" if s=="FOODON_EXTENSION" else "original"],"SLOT_PLAN_DRIFT")
 f=read(B/"p4_query_hypothesis_freeze_001/LLMQueryFreezeReceipt.json")
 q=read(B/"p4_query_hypothesis_freeze_001/PrivateLLMChannelViews51.json",f["private_views_sha256"])
 qr=read(B/"query_reconstruction_001/QueryFreezeReceipt.json")
 d=read(B/"query_reconstruction_001/PrivateQueryViews51.json",qr["private_query_views_sha256"])
 need(f["status"]=="PASS_SOURCE_ONLY_LLM_HYPOTHESIS_FREEZE" and f["contract_sha256"]==c["pins"][c["experiment_path"]] and f["cases"]==51 and f["scope_budgets"]==204,"LLM_FREEZE")
 need(f["reference_outputs_read"]==f["target_inputs_read"]==f["mapping_release"]==0 and q["reference_outputs_included"] is False and q["mapping_release"] is False and d["mapping_release"] is False,"SOURCE_SCOPE")
 need(qr["status"]=="PASS_SOURCE_GROUNDED_QUERY_FREEZE" and qr["reference_outputs_read"]==qr["target_standard_payloads_read"]==0,"DETERMINISTIC_QUERY_FREEZE")
 dr={x["review_id"]:x for x in d["queries"]}
 rows=sorted(q["rows"],key=lambda x:(x["cohort"],x["review_id"]))
 ids=[x["review_id"] for x in rows]
 need(len(ids)==len(set(ids))==len(dr)==51 and set(ids)==set(dr),"CASE_SET")
 need(dict(collections.Counter(x["cohort"] for x in rows))==ct["cohorts"],"CASE_COHORT")
 budget={(x["review_id"],x["scope"]):x["pool_budget"] for x in q["budgets"]}
 need(len(q["budgets"])==len(d["budgets"])==len(budget)==204 and budget=={(x["review_id"],x["scope"]):x["pool_budget"] for x in d["budgets"]} and set(budget)=={(i,s) for i in ids for s in SCOPES},"BUDGET")
 need(sum(budget.values())==6302 and all(type(v) is int and 0<v<=(24 if k[1]=="FOODON_EXTENSION" else 40) for k,v in budget.items()),"BUDGET_CAP")
 result=[]
 for x in rows:
  z=dr[x["review_id"]];v=x["views"]
  need(set(v)==set(SLOTS_ALL)-{"D0","D1"} and x["cohort"]==z["cohort"] and x["source_ref"]==z["source_ref"] and x["source_artifact_sha256"]==z["artifact_sha256"],"QUERY_BINDING")
  need([v["O0"],v["O1"]]==z["q0"] and len(z["q1"])==2,"ORIGINAL_VIEW_DRIFT")
  allv={**v,"D0":z["q1"][0],"D1":z["q1"][1]}
  need(all(allv[k] is None or isinstance(allv[k],str) and allv[k].startswith("query: ") for k in SLOTS_ALL),"QUERY_TEXT_SHAPE")
  need(all(allv[k] for k in ("O0","O1","D0","D1")),"CONTROL_VIEW_MISSING")
  if x["view_stats"]["identity_abstain"]:need(all(allv[k] is None for k in ("M0","M1","I","S","C","R")),"ABSTENTION_DRIFT")
  result.append({"review_id":x["review_id"],"cohort":x["cohort"],"identity_abstain":x["view_stats"]["identity_abstain"],"views":allv})
 need(sum(x["identity_abstain"] for x in result)==20,"ABSTENTION_COUNT")
 u=read(ROOT/c["universe_path"])
 o=set(map(tuple,u["original"]));e=set(map(tuple,u["extension"]));need(len(o)==len(u["original"])==28845 and len(e)==len(u["extension"])==1174 and not o&e,"UNIVERSE")
 by={s:sorted(t for t in o if t[0]==s) for s in SCOPES[:3]};by[SCOPES[3]]=sorted(e)
 need(all(len(by[s])==SCOPE_N[s] for s in SCOPES) and sum(map(len,by.values()))==30019 and all(len(t)==3 and all(isinstance(x,str) for x in t) for t in o|e),"TARGET_SCOPE")
 return ct,result,budget,by
def query_catalog(rows):
 # First original channels across ordered cases, then deterministic controls,
 # then generated channels; exact-text deduplication across all arms.
 texts=[];ix={};slots={}
 for family in (("O0","O1"),("D0","D1"),("M0","M1","I","S","C","R")):
  for x in rows:
   rid=x["review_id"]
   for k in family:
    t=x["views"][k]
    if t is None:slots[rid,k]=None;continue
    if t not in ix:ix[t]=len(texts);texts.append(t)
    slots[rid,k]=ix[t]
 return texts,slots
def check_vectors(v,n):
 import numpy as np
 need(v.shape==(n,384) and v.dtype==np.float32 and np.isfinite(v).all() and np.allclose(np.linalg.norm(v,axis=1),1,rtol=1e-4,atol=1e-5),"EMBEDDING_SHAPE_OR_NORM")
def target_texts(by,scope,parser,key):
 voc,_=parser(SimpleNamespace(root=ROOT))
 arr=[]
 for t in by[scope]:
  x=voc[key(t[0],t[2])]
  need(not x["deprecated"] and isinstance(x["label"],str) and bool(x["label"].strip()),"TARGET_R0_INVALID")
  arr.append("passage: "+x["label"])
 return arr
def query_stats(rows,texts,slots,tok):
 per={}
 for a in ARMS:
  indices=[slots[x["review_id"],k] for x in rows for k in SLOTS[a]]
  present=[i for i in indices if i is not None]
  per[a]={"logical_views":len(indices),"active_views":len(present),"absent_views":len(indices)-len(present),"unique_query_texts":len(set(present)),"truncated_active_views":sum(len(tok.encode(texts[i]).ids)>64 for i in present)}
 return per
def top_proposals(rows,slots,scores,scope,targets):
 import numpy as np
 maxk={k:max([slot_plan(a,scope)[k]["topk"] for a in ARMS if k in SLOTS[a]]) for k in SLOTS_ALL}
 # Stable ascending immutable tuple order is the dense similarity tie-break.
 cache={}
 for idx in sorted(set(v for v in slots.values() if v is not None)):
  cache[idx]=list(map(int,np.argsort(-scores[idx],kind="stable")[:max(maxk.values())]))
 out=[]
 for x in rows:
  rid=x["review_id"];r={}
  for k in SLOTS_ALL:
   ix=slots[rid,k];r[k]=[] if ix is None else cache[ix][:maxk[k]]
  out.append({"review_id":rid,"scope":scope,"slots":r})
 return out
def arm_ranks(rows,budget,scope,targets,props):
 result=[];counts=collections.defaultdict(collections.Counter);byco=collections.defaultdict(collections.Counter)
 for x,p in zip(rows,props):
  rid=x["review_id"];need(p["review_id"]==rid and p["scope"]==scope,"PROPOSAL_ORDER")
  for a in ARMS:
   plan=slot_plan(a,scope);cap=budget[rid,scope]
   slotr={k:[targets[j] for j in p["slots"][k][:z["topk"]]] for k,z in plan.items()}
   need(all(len(slotr[k]) in (0,z["topk"]) and len(set(slotr[k]))==len(slotr[k]) for k,z in plan.items()),"PROPOSAL_SLOT")
   need(all(bool(slotr[k])==(x["views"][k] is not None) for k in plan),"PROPOSAL_PRESENCE")
   z=fuse(a,scope,slotr,cap);need(len(z)==len(set(z))<=cap and all(t in targets for t in z),"RANK_CAP_OR_SCOPE")
   row={"review_id":rid,"scope":scope,"arm":a,"pool_budget":cap,"targets":[list(t) for t in z]}
   result.append(row)
   c=counts[a];d=byco[x["cohort"]+"|"+a]
   for v in (c,d):
    v["rank_groups"]+=1;v["final_cap_sum"]+=cap;v["planned_slots"]+=sum(t["topk"] for t in plan.values());v["used_slots"]+=sum(map(len,slotr.values()));v["unspent_slots"]+=sum(t["topk"] for t in plan.values())-sum(map(len,slotr.values()));v["unique_proposals"]+=len(set(t for seq in slotr.values() for t in seq));v["candidate_edges"]+=len(z);v["empty_rank_groups"]+=not z
   if x["identity_abstain"] and a in ("L00","L01"):need(not z,"ABSTAIN_LLM_ONLY")
   if x["identity_abstain"] and a in ("L10","L11"):need(bool(z),"PRESERVED_ORIGINAL_PROPOSALS")
 return result,{a:dict(v) for a,v in counts.items()},{a:dict(v) for a,v in byco.items()}
def verify_pins(c):
 for p,h in c["pins"].items():need(sha_file(safe(ROOT/p))==h,"INPUT_PIN_DRIFT")
def main():
 ap=argparse.ArgumentParser();ap.add_argument("mode",choices=["prepare","scope","join"]);ap.add_argument("--contract-sha256",required=True);ap.add_argument("--scope",choices=SCOPES);ap.add_argument("--query-receipt-sha256");args=ap.parse_args()
 need(socket.gethostname()=="node01" and str(ROOT)=="/data/home/zcd/projects/NutriFoundation" and os.environ.get("CUDA_VISIBLE_DEVICES")=="","HOST_OR_CPU_ONLY")
 c=read(CONFIG,args.contract_sha256);need(c["runner_sha256"]==sha_file(Path(__file__)) and c["status"]=="FROZEN_P43_RETRIEVAL_ONLY" and c["encoder_profile"]=={"threads":4,"batch_size":128,"max_tokens":64},"RUNNER_CONTRACT")
 import numpy as np,onnxruntime as ort,tokenizers,importlib.metadata as md
 from tokenizers import Tokenizer
 need(np.__version__=="2.0.2" and ort.__version__=="1.19.2" and tokenizers.__version__=="0.21.4","CPU_RUNTIME")
 state=setup(c,args.mode,args.scope);verify_pins(c)
 env=read(RUNTIME/"EnvironmentReceipt.json")
 need(env["status"]=="PASS_PINNED_CPU_RETRIEVAL_ENV" and {x.metadata["Name"]:x.version for x in md.distributions()}==env["packages"],"RUNTIME_PACKAGE_DRIFT")
 enc,parser,key=implementations()
 ct,rows,budget,by=inputs(c);texts,slots=query_catalog(rows)
 tok=Tokenizer.from_file(str(MODEL/"tokenizer.json"));tok.no_padding();tok.no_truncation()
 need(all(len(tok.encode(x["views"][k]).ids)<=64 for x in rows for k in ("I","S","C","R") if x["views"][k] is not None),"SEGMENT_TOKEN_CAP")
 qs=query_stats(rows,texts,slots,tok);catalog_sha=sha_bytes(canon(texts));slot_sha=sha_bytes(canon([{"review_id":x["review_id"],"slots":{k:slots[x["review_id"],k] for k in SLOTS_ALL}} for x in rows]))
 qdir=DEST/"query"
 if args.mode=="prepare":
  need(not DEST.exists(),"RETRIEVAL_DEST_EXISTS");DEST.mkdir(mode=0o700);qdir.mkdir(mode=0o700);(DEST/"scopes").mkdir(mode=0o700)
  t=time.monotonic();encoder=enc(MODEL,c["encoder_profile"]);need(encoder.session.get_providers()==["CPUExecutionProvider"],"PROVIDER")
  qmat=encoder.encode(texts);check_vectors(qmat,len(texts));h=save_array(qdir/"PrivateQueryEmbeddings.npy",qmat)
  rec={"status":"PASS_SHARED_QUERY_EMBEDDINGS_FREEZE","contract_sha256":args.contract_sha256,"cases":51,"scope_budgets":204,"unique_query_texts":len(texts),"query_catalog_sha256":catalog_sha,"slot_index_sha256":slot_sha,"query_embedding_sha256":h,"per_arm_query_stats":qs,"query_encoder_invocations":1,"query_onnx_batches":(len(texts)+127)//128,"runtime_seconds":round(time.monotonic()-t,3),"reference_outputs_read":0,"application_io_denials":state["denied"],"mapping_release":0}
  need(state["denied"]==0,"IO_DENIAL");print(json.dumps({**rec,"receipt_sha256":save(qdir/"QueryEmbeddingReceipt.json",rec)}),flush=True);return
 qr=read(qdir/"QueryEmbeddingReceipt.json",args.query_receipt_sha256)
 need(qr["status"]=="PASS_SHARED_QUERY_EMBEDDINGS_FREEZE" and qr["contract_sha256"]==args.contract_sha256 and qr["query_catalog_sha256"]==catalog_sha and qr["slot_index_sha256"]==slot_sha and qr["per_arm_query_stats"]==qs and qr["reference_outputs_read"]==qr["application_io_denials"]==qr["mapping_release"]==0,"QUERY_EMBEDDING_BINDING")
 qmat=load_array(qdir/"PrivateQueryEmbeddings.npy",qr["query_embedding_sha256"]);check_vectors(qmat,len(texts))
 if args.mode=="scope":
  scope=args.scope;need(scope in SCOPES,"SCOPE");sd=DEST/"scopes"/scope;need(not sd.exists(),"SCOPE_EXISTS");sd.mkdir(mode=0o700)
  t=time.monotonic();tt=target_texts(by,scope,parser,key);ts=by[scope]
  print(json.dumps({"scope":scope,"targets":len(ts),"stage":"R0_ENCODING"}),flush=True)
  encoder=enc(MODEL,c["encoder_profile"]);need(encoder.session.get_providers()==["CPUExecutionProvider"],"PROVIDER")
  # Keep the historical Encoder.encode implementation and 128-item batches.
  parts=[]
  for start in range(0,len(tt),128*8):
   parts.append(encoder.encode(tt[start:start+128*8]))
   print(json.dumps({"scope":scope,"targets_encoded":min(start+128*8,len(tt)),"targets":len(tt)}),flush=True)
  tm=np.concatenate(parts,axis=0);check_vectors(tm,len(ts));th=save_array(sd/"PrivateTargetEmbeddings.npy",tm)
  scores=qmat@tm.T;need(np.isfinite(scores).all(),"SCORE_FINITE")
  props=top_proposals(rows,slots,scores,scope,ts);ranks,counts,co=arm_ranks(rows,budget,scope,ts,props)
  need(len(ranks)==306,"SCOPE_RANK_COUNT")
  ph=save(sd/"PrivateSlotProposals.jsonl",b"".join(canon(x) for x in props));rh=save(sd/"PrivateRanks.jsonl",b"".join(canon(x) for x in ranks))
  need(state["denied"]==0,"IO_DENIAL")
  rec={"status":"PASS_P43_SCOPE_RANK_FREEZE","scope":scope,"contract_sha256":args.contract_sha256,"query_receipt_sha256":args.query_receipt_sha256,"targets":len(ts),"target_keys_sha256":sha_bytes(canon(ts)),"r0_texts_sha256":sha_bytes(canon(tt)),"target_embeddings_sha256":th,"target_passages_truncated":sum(len(x.ids)>64 for x in tok.encode_batch(tt)),"target_onnx_batches":(len(tt)+127)//128,"slot_proposals_sha256":ph,"ranks_sha256":rh,"rank_groups":len(ranks),"counts":counts,"cohort_arm_counts":co,"runtime_seconds":round(time.monotonic()-t,3),"reference_outputs_read":0,"historical_rank_outputs_read":0,"application_io_denials":state["denied"],"mapping_release":0}
  print(json.dumps({"scope":scope,"status":rec["status"],"rank_groups":len(ranks),"counts":counts,"seconds":rec["runtime_seconds"],"receipt_sha256":save(sd/"ScopeFreezeReceipt.json",rec)}),flush=True);return
 # Fresh CPU verifier: recompute every proposal and every RRF rank from sealed
 # matrices. No embedding calls; no read of historical ranks/reference answers.
 need(args.mode=="join" and not (DEST/"freeze").exists(),"JOIN_OUTPUT_EXISTS")
 allr=[];scope_receipts={};scope_metrics={};tot=collections.defaultdict(collections.Counter);cot=collections.defaultdict(collections.Counter);t0=time.monotonic()
 for scope in SCOPES:
  sd=DEST/"scopes"/scope;rp=sd/"ScopeFreezeReceipt.json";r=read(rp)
  need(r["status"]=="PASS_P43_SCOPE_RANK_FREEZE" and r["scope"]==scope and r["contract_sha256"]==args.contract_sha256 and r["query_receipt_sha256"]==args.query_receipt_sha256 and r["targets"]==len(by[scope]) and r["rank_groups"]==306 and r["reference_outputs_read"]==r["historical_rank_outputs_read"]==r["application_io_denials"]==r["mapping_release"]==0,"SCOPE_RECEIPT")
  ts=by[scope];need(r["target_keys_sha256"]==sha_bytes(canon(ts)),"TARGET_KEYS")
  tt=target_texts(by,scope,parser,key);need(r["r0_texts_sha256"]==sha_bytes(canon(tt)),"R0_LABEL_DRIFT")
  tm=load_array(sd/"PrivateTargetEmbeddings.npy",r["target_embeddings_sha256"]);check_vectors(tm,len(ts))
  props=load_lines(sd/"PrivateSlotProposals.jsonl",r["slot_proposals_sha256"]);ranks=load_lines(sd/"PrivateRanks.jsonl",r["ranks_sha256"])
  scores=qmat@tm.T;need(np.isfinite(scores).all(),"SCORE_FINITE")
  expected=top_proposals(rows,slots,scores,scope,ts);need(props==expected,"TOP_PROPOSAL_REPLAY_DRIFT")
  z,c1,c2=arm_ranks(rows,budget,scope,ts,expected);need(ranks==z and c1==r["counts"] and c2==r["cohort_arm_counts"],"RRF_REPLAY_DRIFT")
  allr.extend(z)
  for k,v in c1.items():tot[k].update(v)
  for k,v in c2.items():cot[k].update(v)
  scope_receipts[scope]=sha_file(rp);scope_metrics[scope]={k:r[k] for k in ("targets","target_passages_truncated","target_onnx_batches","runtime_seconds","counts")}
  print(json.dumps({"scope":scope,"status":"PASS_INDEPENDENT_PROPOSAL_AND_RANK_REPLAY","rank_groups":306}),flush=True)
 need(len(allr)==len({(x["review_id"],x["scope"],x["arm"]) for x in allr})==1224,"RANK_CLOSURE")
 for a in ARMS:need(tot[a]["rank_groups"]==204 and tot[a]["final_cap_sum"]==6302 and tot[a]["planned_slots"]==51*(40*3+24) and tot[a]["used_slots"]+tot[a]["unspent_slots"]==tot[a]["planned_slots"],"BUDGET_CLOSURE")
 verify_pins(c);need(state["denied"]==0,"IO_DENIAL")
 out=DEST/"freeze";out.mkdir(mode=0o700)
 rh=save(out/"PrivateRanks.jsonl",b"".join(canon(x) for x in allr))
 rec={"version":"A2.8-P4.3-SIX-ARM-CANDIDATE-FREEZE-v0.1","status":"PASS_SIX_ARM_IMMUTABLE_RANK_FREEZE","contract_sha256":args.contract_sha256,"experiment_sha256":c["pins"][c["experiment_path"]],"query_receipt_sha256":args.query_receipt_sha256,"scope_receipt_sha256":scope_receipts,"rank_sha256":rh,"rank_groups":1224,"cases":51,"scope_budgets":204,"target_universe_count":30019,"arm_counts":{k:dict(v) for k,v in tot.items()},"cohort_arm_counts":{k:dict(v) for k,v in cot.items()},"per_arm_query_stats":qs,"unique_query_texts":len(texts),"scope_metrics":scope_metrics,"independent_top_and_rrf_replay":True,"join_new_embedding_calls":0,"join_seconds":round(time.monotonic()-t0,3),"reference_outputs_read":0,"historical_rank_outputs_read":0,"application_io_denials":0,"mapping_release":0,"scientific_reference_qualified":False,"new_confirmation_set":False,"p4_4_scoring_executed":False}
 print(json.dumps({**rec,"receipt_sha256":save(out/"CandidateFreezeReceipt.json",rec)},ensure_ascii=False),flush=True)
if __name__=="__main__":main()
