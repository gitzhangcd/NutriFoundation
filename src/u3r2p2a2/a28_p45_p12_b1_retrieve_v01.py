#!/usr/bin/env python3
"""Reference-blind matched replay. Reuse only hash-verified P43 embeddings.
New query texts are encoded by the identical P43 Encoder; identical texts
reuse their old vectors and scores. No historical rank payload is read.
The old Qwen ranks must be reproduced byte-for-byte from the pinned matrices.
"""
from pathlib import Path
import os,sys,socket,json,hashlib,collections,argparse,time
import importlib.metadata as md
import numpy as np,onnxruntime as ort,tokenizers
from tokenizers import Tokenizer
import a28_p4_six_arm_retrieve_v03 as p
ROOT=p.ROOT
OUT=ROOT/"runs/model_gateway/P45-P12-B1-001"
OLD=p.DEST
SRC=ROOT/"runs/model_gateway/P45-P12-RECOVERY-001"
SOL=SRC/"audits/through_recovery_05/PrivateLLMChannelViews51.json"
SOLHASH="3932fe5a6b874476ff5f9cdf4c862e11f0a851539856375ba58cdd8e7f96f81f"
AUDIT=SRC/"audits/through_recovery_05/AuditReceipt.json"
AUDITHASH="9732a2d03a1f7df33e75621b10cb1547b47428d8ef6b8de15c614b21c1fb3e90"
A1=SRC/"A1R1FinalVerificationReceipt.json"
A1HASH="053629b2d7051865ce3412c126af014acaeeca6179efbfd7472ba75e8d1e1cd7"
P43=p.RUNTIME/"A28P43FinalVerificationReceipt.json"
P43HASH="3e83dbdd3b152ffca0832a45156b96bda3707713d42351127788ccc5b5c04995"
OLD_CONTRACT="616d685f3215185d61ab774963339dc8a447fb3b63cd1ba9229bac4a87c8c1a1"
OLD_RANK="19830193f89d97938fa3793a4f3e664c2921ff647c73143fa2f512ecb9f2830f"
CONTRACT=ROOT/"configs/udf/u3r2p2a2/A28P45P12B1MatchedReplay_v0.1.json"
need=p.need
def digest(x):return p.sha_bytes(p.canon(x))
def guard():
 need(socket.gethostname()=="node01" and str(ROOT)=="/data/home/zcd/projects/NutriFoundation" and os.environ.get("CUDA_VISIBLE_DEVICES")=="","HOST_CPU_ONLY")
 need(np.__version__=="2.0.2" and ort.__version__=="1.19.2" and tokenizers.__version__=="0.21.4","RUNTIME_VERSION")
 for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"):need(os.environ.get(k)=="1","BLAS_THREADS")
def scope_fence(allowed,write):
 allowed={Path(x).resolve() for x in allowed};env=ROOT/".runtime/envs/p4-retrieval-cpu-v01";state={"denied":0}
 def deny():state["denied"]+=1;raise PermissionError("B1_REFERENCE_BLIND_IO_DENIED")
 def hook(event,args):
  if event in ("subprocess.Popen","os.system","os.exec","os.posix_spawn","socket.connect","socket.bind","socket.getaddrinfo"):deny()
  if event!="open" or isinstance(args[0],int):return
  z=Path(os.fsdecode(args[0])).resolve();mode=args[1] or "";fl=args[2] or 0
  w=any(x in mode for x in "wax+") or fl&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND)
  if z.is_relative_to(ROOT):
   if w and z.is_relative_to(write):return
   if not w and (z in allowed or z.is_relative_to(env) or z.is_relative_to(write)):return
   deny()
  elif w:deny()
  elif not any(z.is_relative_to(Path(x)) for x in ("/usr","/lib","/lib64","/etc","/proc","/sys","/dev")):deny()
 sys.addaudithook(hook);return state
def make_sol(old,sol,budget):
 ix={x["review_id"]:x for x in sol["rows"]}
 need(len(ix)==len(sol["rows"])==len(old)==51 and set(ix)=={x["review_id"] for x in old},"MATCH_CASES")
 need({(x["review_id"],x["scope"]):x["pool_budget"] for x in sol["budgets"]}==budget and len(sol["budgets"])==204,"MATCH_BUDGET")
 need(sol["reference_outputs_included"] is False and sol["mapping_release"] is False,"SOURCE_ONLY")
 rows=[]
 for q in old:
  x=ix[q["review_id"]];v=x["views"];ab=x["view_stats"]["identity_abstain"]
  need(x["cohort"]==q["cohort"] and set(v)==set(p.SLOTS_ALL)-{"D0","D1"} and all(v[k]==q["views"][k] for k in ("O0","O1")),"MATCH_CONTROLS")
  need(all(t is None or isinstance(t,str) and t.startswith("query: ") for t in v.values()),"QUERY_SHAPE")
  if ab:need(all(v[k] is None for k in ("M0","M1","I","S","C","R")),"ABSTENTION")
  rows.append({"review_id":q["review_id"],"cohort":q["cohort"],"identity_abstain":ab,"views":{**v,"D0":q["views"]["D0"],"D1":q["views"]["D1"]}})
 need(sum(x["identity_abstain"] for x in rows)==4 and sum(x["structure_valid"] for x in sol["rows"])==50,"SOL_FAILURE_RETAINED")
 return rows
def catalog_hash(rows,texts,slots):
 return digest(texts),digest([{"review_id":x["review_id"],"slots":{k:slots[x["review_id"],k] for k in p.SLOTS_ALL}} for x in rows])
def lines_bytes(rows):return b"".join(p.canon(x) for x in rows)
def main():
 ap=argparse.ArgumentParser();ap.add_argument("mode",choices=("retrieve","verify"));ap.add_argument("--contract-sha256",required=True);a=ap.parse_args();guard()
 c=p.read(CONTRACT,a.contract_sha256);need(c["runner_sha256"]==p.sha_file(Path(__file__)) and c["status"]=="FROZEN_B1_MATCHED_REFERENCE_BLIND","NEW_CONTRACT")
 old=p.read(p.CONFIG,OLD_CONTRACT);need(old["runner_sha256"]==p.sha_file(Path(p.__file__)),"OLD_RUNNER")
 f=p.read(P43,P43HASH);bind=f["bindings"];need(bind["rank_file"]["sha256"]==OLD_RANK,"OLD_FREEZE")
 qrp=ROOT/bind["query_receipt"]["path"];qr=p.read(qrp,bind["query_receipt"]["sha256"])
 sr={s:p.read(ROOT/bind["scope_"+s]["path"],bind["scope_"+s]["sha256"]) for s in p.SCOPES}
 allowed={ROOT/x for x in old["pins"]}|{CONTRACT,p.CONFIG,Path(__file__),Path(p.__file__),P43,qrp,SOL,AUDIT,A1,OUT/"Phase0Receipt.json",OLD/"query/PrivateQueryEmbeddings.npy"}
 for s in p.SCOPES:allowed|={ROOT/bind["scope_"+s]["path"],OLD/"scopes"/s/"PrivateTargetEmbeddings.npy"}
 # No rank file, old evaluation, or reference payload in this allowlist.
 state=scope_fence(allowed,OUT)
 phase=p.read(OUT/"Phase0Receipt.json",c["phase0_sha256"]);need(phase["decision"]=="PASS_WITH_WARNINGS","PHASE0_GATE")
 p.verify_pins(old);p.read(P43,P43HASH);p.read(A1,A1HASH)
 ar=p.read(AUDIT,AUDITHASH);need(ar["profile_complete"] and ar["cases"]==51 and ar["unattempted_cases"]==0 and ar["private_views_sha256"]==SOLHASH and not ar["reference_evaluation_executed"],"SOL_GATE")
 env=p.read(p.RUNTIME/"EnvironmentReceipt.json",old["pins"][str((p.RUNTIME/"EnvironmentReceipt.json").relative_to(ROOT))]);need(env["status"]=="PASS_PINNED_CPU_RETRIEVAL_ENV" and {x.metadata["Name"]:x.version for x in md.distributions()}==env["packages"],"PACKAGE_DRIFT")
 enc,parser,key=p.implementations();ct,qw,budget,by=p.inputs(old);sol=make_sol(qw,p.read(SOL,SOLHASH),budget)
 qt,qs=p.query_catalog(qw);st,ss=p.query_catalog(sol);need(catalog_hash(qw,qt,qs)==(qr["query_catalog_sha256"],qr["slot_index_sha256"]),"OLD_QUERY_CATALOG")
 oq=p.load_array(OLD/"query/PrivateQueryEmbeddings.npy",qr["query_embedding_sha256"]);p.check_vectors(oq,len(qt))
 oi={x:i for i,x in enumerate(qt)};novel=[x for x in st if x not in oi];ni={x:i for i,x in enumerate(novel)}
 tok=Tokenizer.from_file(str(p.MODEL/"tokenizer.json"));tok.no_padding();tok.no_truncation()
 need(all(len(tok.encode(x["views"][k]).ids)<=64 for x in sol for k in ("I","S","C","R") if x["views"][k] is not None),"SEGMENT_CAP")
 d=OUT/"retrieval"
 if a.mode=="retrieve":
  need(not d.exists(),"OUTPUT_EXISTS");d.mkdir(mode=0o700)
  e=enc(p.MODEL,old["encoder_profile"]);need(e.session.get_providers()==["CPUExecutionProvider"],"PROVIDER")
  nv=e.encode(novel);p.check_vectors(nv,len(novel));nh=p.save_array(d/"PrivateNovelQueryEmbeddings.npy",nv)
  qrec={"status":"PASS_MATCHED_QUERY_CACHE_FREEZE","contract_sha256":a.contract_sha256,"qwen_catalog_sha256":digest(qt),"sol_catalog_sha256":digest(st),"novel_catalog_sha256":digest(novel),"novel_embedding_sha256":nh,"qwen_unique":len(qt),"sol_unique":len(st),"shared_exact_texts":len(st)-len(novel),"new_query_texts":len(novel),"new_query_onnx_batches":(len(novel)+127)//128,"sol_query_stats":p.query_stats(sol,st,ss,tok),"qwen_query_stats":p.query_stats(qw,qt,qs,tok),"target_embedding_calls":0}
  p.save(d/"QueryEmbeddingReceipt.json",qrec)
 else:
  qrec=p.read(d/"QueryEmbeddingReceipt.json");need(qrec["contract_sha256"]==a.contract_sha256 and qrec["novel_catalog_sha256"]==digest(novel),"QUERY_RECEIPT");nv=p.load_array(d/"PrivateNovelQueryEmbeddings.npy",qrec["novel_embedding_sha256"]);p.check_vectors(nv,len(novel))
 allq=[];alls=[];scope_info={};t0=time.monotonic()
 for s in p.SCOPES:
  targets=by[s];rec=sr[s]
  need(rec["target_keys_sha256"]==digest(targets) and rec["targets"]==len(targets) and rec["query_receipt_sha256"]==bind["query_receipt"]["sha256"],"TARGET_KEYS")
  labels=p.target_texts(by,s,parser,key);need(digest(labels)==rec["r0_texts_sha256"],"R0_TEXT_DRIFT")
  tm=p.load_array(OLD/"scopes"/s/"PrivateTargetEmbeddings.npy",rec["target_embeddings_sha256"]);p.check_vectors(tm,len(targets))
  # Exact original matrix operation, original Qwen row order, original cache.
  oscores=oq@tm.T;nscores=nv@tm.T
  newscores=np.stack([oscores[oi[x]] if x in oi else nscores[ni[x]] for x in st])
  need(np.isfinite(oscores).all() and np.isfinite(newscores).all(),"SCORE_FINITE")
  qp=p.top_proposals(qw,qs,oscores,s,targets);qrank,qcounts,qco=p.arm_ranks(qw,budget,s,targets,qp)
  need(p.sha_bytes(lines_bytes(qp))==rec["slot_proposals_sha256"] and p.sha_bytes(lines_bytes(qrank))==rec["ranks_sha256"],"QWEN_HISTORICAL_RANK_BRIDGE")
  sp=p.top_proposals(sol,ss,newscores,s,targets);srank,scounts,sco=p.arm_ranks(sol,budget,s,targets,sp)
  need(len(qrank)==len(srank)==306,"RANK_SCOPE_CLOSURE")
  need([x for x in qrank if x["arm"] in ("C0","D0")]==[x for x in srank if x["arm"] in ("C0","D0")],"MATCHED_CONTROL_RANKS")
  allq.extend(qrank);alls.extend(srank)
  scope_info[s]={"targets":len(targets),"target_vector_sha256":rec["target_embeddings_sha256"],"target_keys_sha256":rec["target_keys_sha256"],"r0_texts_sha256":rec["r0_texts_sha256"],"qwen_scope_rank_reproduced":True,"control_groups_identical":102,"sol_slot_proposals_sha256":p.sha_bytes(lines_bytes(sp)),"sol_rank_sha256":p.sha_bytes(lines_bytes(srank)),"qwen_counts":qcounts,"sol_counts":scounts,"qwen_cohort_counts":qco,"sol_cohort_counts":sco}
  if a.mode=="retrieve":p.save(d/(s+"_SolSlotProposals.jsonl"),lines_bytes(sp));p.save(d/(s+"_SolRanks.jsonl"),lines_bytes(srank))
  else:
   need(p.sha_file(d/(s+"_SolSlotProposals.jsonl"))==scope_info[s]["sol_slot_proposals_sha256"] and p.sha_file(d/(s+"_SolRanks.jsonl"))==scope_info[s]["sol_rank_sha256"],"SOL_REPLAY")
  print(json.dumps({"scope":s,"status":"PASS_QWEN_BYTE_BRIDGE_AND_MATCHED_CONTROLS","sol_groups":306,"target_count":len(targets)}),flush=True)
 need(p.sha_bytes(lines_bytes(allq))==OLD_RANK,"JOINED_QWEN_BRIDGE")
 need(len(alls)==len({(x["review_id"],x["scope"],x["arm"]) for x in alls})==1224,"RANK_CLOSURE")
 for arm in p.ARMS:
  z=[x for x in alls if x["arm"]==arm];need(len(z)==204 and sum(x["pool_budget"] for x in z)==6302,"ARM_BUDGET")
 need(state["denied"]==0,"IO_DENIED")
 rh=p.sha_bytes(lines_bytes(alls));rec={"status":"PASS_B1_MATCHED_RANK_FREEZE","contract_sha256":a.contract_sha256,"phase0_sha256":c["phase0_sha256"],"sol_views_sha256":SOLHASH,"qwen_ranks_reproduced_sha256":OLD_RANK,"sol_ranks_sha256":rh,"qwen_groups":1224,"sol_groups":1224,"identical_control_groups":408,"cases":51,"scopes":4,"scope_budgets":204,"target_universe_count":30019,"per_arm_final_cap":6302,"per_scope":scope_info,"query_receipt_sha256":p.sha_file(d/"QueryEmbeddingReceipt.json"),"new_query_onnx_batches":qrec["new_query_onnx_batches"],"target_embedding_calls":0,"new_llm_calls":0,"reference_payload_reads":0,"historical_rank_payload_reads":0,"application_io_denials":0,"mapping_release":0}
 if a.mode=="retrieve":
  p.save(d/"SolPrivateRanks.jsonl",lines_bytes(alls));h=p.save(d/"CandidateFreezeReceipt.json",rec)
 else:
  prev=p.read(d/"CandidateFreezeReceipt.json");need(prev==rec and p.sha_file(d/"SolPrivateRanks.jsonl")==rh,"FINAL_REPLAY")
  h=p.save(d/"IndependentRankVerificationReceipt.json",{"status":"PASS_INDEPENDENT_FULL_B1_REPLAY","candidate_freeze_sha256":p.sha_file(d/"CandidateFreezeReceipt.json"),"qwen_rank_groups":1224,"sol_rank_groups":1224,"identical_control_groups":408,"reference_payload_reads":0,"new_embedding_calls":0,"new_llm_calls":0})
 print(json.dumps({"status":rec["status"] if a.mode=="retrieve" else "PASS_INDEPENDENT_FULL_B1_REPLAY","receipt_sha256":h,"sol_rank_sha256":rh,"query":{k:qrec[k] for k in ("qwen_unique","sol_unique","shared_exact_texts","new_query_texts","new_query_onnx_batches")},"scope_counts":{s:{k:scope_info[s]["sol_counts"][k]["candidate_edges"] for k in p.ARMS} for s in p.SCOPES},"seconds":round(time.monotonic()-t0,3)}),flush=True)
if __name__=="__main__":main()
