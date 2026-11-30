#!/usr/bin/env python3
"""Reference-blind A/B/C ranking ablation on the exact B1 cached vectors.
No encoder initialization, model calls, reference or historical rank reads."""
from pathlib import Path
import argparse,collections,json,os
import numpy as np
import a28_p45_p12_b1_retrieve_v01 as b
p=b.p
ROOT=p.ROOT;BASE=ROOT/"runs/model_gateway/P45-P2-ABLATION-001"
CFG=ROOT/"configs/udf/u3r2p2a2/A28P45P2OrthogonalAblation_v0.1.json"
B1=ROOT/"runs/model_gateway/P45-P12-B1-001"
GEN=("I","S","C","R");ORIG=("O0","O1")
A=("A_L01_FIXED","A_L01_RECLAIM_I","A_L11_FIXED","A_L11_RECLAIM_I")
B=("B_I","B_IS","B_IC","B_IR","B_ISC","B_ISR","B_ICR","B_ISCR")
C=("C_W50_K60","C_W25_K60","C_W75_K60","C_W50_K10","C_W50_K120")
BR=("C_BRIDGE_GEN_HALF","C_BRIDGE_ORIG_HALF")
ARMS=A+B+C+BR;need=p.need
def total(s):return 24 if s=="FOODON_EXTENSION" else 40
def plan_for(arm,s,present):
 if arm in A:
  z={k:dict(v) for k,v in p.slot_plan("L01" if "L01" in arm else "L11",s).items()}
  if arm.endswith("RECLAIM_I") and present["I"]:
   for k in GEN[1:]:
    if not present[k]:z["I"]["topk"]+=z[k]["topk"];z[k]["topk"]=0
  return z,60
 if arm in B:
  z={k:dict(v) for k,v in p.slot_plan("L01",s).items()}
  for k in GEN[1:]:
   if k not in arm[2:] or not present[k]:z["I"]["topk"]+=z[k]["topk"];z[k]["topk"]=0
  return z,60
 if arm in C or arm in BR:
  z={k:dict(v) for k,v in p.slot_plan("L11",s).items()};k=60
  if arm in C:
   mass={"C_W25_K60":.25,"C_W75_K60":.75}.get(arm,.5)
   k={"C_W50_K10":10,"C_W50_K120":120}.get(arm,60)
   for slot in z:z[slot]["weight"]=mass/2 if slot in ORIG else (1-mass)/4
  else:z={q:z[q] for q in (GEN if arm==BR[0] else ORIG)}
  return z,k
 raise ValueError("ARM")
def proposals(plan,maxlists):return {s:maxlists[s][:v["topk"]] for s,v in plan.items()}
def fuse(plan,k,lists,targets,cap):
 need(k>0 and set(plan)==set(lists) and cap>=0,"FUSION")
 scores=collections.defaultdict(float)
 for s,v in plan.items():
  seq=lists[s];need(len(seq)<=v["topk"] and len(seq)==len(set(seq)),"SLOTS")
  for j,i in enumerate(seq,1):scores[targets[i]]+=v["weight"]/(k+j)
 return sorted(scores,key=lambda x:(-scores[x],x))[:cap]
def family_scores(plan,k,lists,targets,term):
 out={"original":0.0,"generated":0.0}
 for s,z in plan.items():
  for j,i in enumerate(lists[s],1):
   if targets[i]==term:out["original" if s in ORIG else "generated"]+=z["weight"]/(k+j)
 return out
def factorial_pairs():
 return [(a,c,ch) for ch in "SCR" for c in B for a in B if ch not in c[2:] and set(a[2:])==set(c[2:])|{ch}]
CONTRASTS=[(A[1],A[0],"A_L01"),(A[3],A[2],"A_L11"),*[(x,y,"B_"+ch+"_MARGINAL") for x,y,ch in factorial_pairs()],(B[-1],B[0],"B_FULL_vs_I"),(C[1],C[0],"C_WEIGHT_25"),(C[2],C[0],"C_WEIGHT_75"),(C[3],C[0],"C_K10"),(C[4],C[0],"C_K120"),(BR[0],A[0],"C_BRIDGE_QUOTA_SPLIT"),(C[0],BR[0],"C_BRIDGE_ADD_ORIGINAL")]
def check_design(s,present,plans,lists,ranks,ks,cap):
 T=total(s)
 for a,z in plans.items():
  need(sum(v["topk"] for v in z.values())==(T//2 if a in BR else T),"PLANNED_QUOTA")
  need(all(len(lists[a][q])==(v["topk"] if present[q] else 0) for q,v in z.items()),"ACTUAL_QUOTA")
  need(len(ranks[a])==len(set(ranks[a]))<=cap,"CAP")
 for fixed,new in ((A[0],A[1]),(A[2],A[3])):
  need({q:v["weight"] for q,v in plans[fixed].items()}=={q:v["weight"] for q,v in plans[new].items()} and ks[fixed]==ks[new]==60,"A_WEIGHT_K_DRIFT")
  need(all(plans[fixed][q]["topk"]==plans[new][q]["topk"] for q in plans[fixed] if q in ORIG or (q in GEN[1:] and present[q])),"A_ACTIVE_OTHER_QUOTA")
  need(sum(map(len,lists[new].values()))==(T if present["I"] else (T//2 if "L11" in fixed else 0)),"A_FAMILY_CLOSURE")
 for a in B:
  need(sum(map(len,lists[a].values()))==(T if present["I"] else 0) and ks[a]==60 and all(z["weight"]==.25 for z in plans[a].values()),"B_BUDGET_WEIGHT_K")
  for q in GEN[1:]:
   if q not in a[2:] or not present[q]:need(not lists[a][q],"B_EXCLUDED")
 need(ranks[B[-1]]==ranks[A[1]],"B_FULL_CONTROL")
 for a,c,ch in factorial_pairs():
  if not present[ch]:need(lists[a]==lists[c] and ranks[a]==ranks[c],"B_ABSENT_INVARIANCE")
 for a in C:
  need(lists[a]==lists[C[0]],"C_FIXED_LISTS")
  need({q:v["topk"] for q,v in plans[a].items()}=={q:v["topk"] for q,v in plans[C[0]].items()},"C_QUOTAS")
  if a in (C[3],C[4]):need(plans[a]==plans[C[0]],"C_K_WEIGHT_DRIFT")
  else:need(ks[a]==60,"C_WEIGHT_K_DRIFT")
 need(ranks[C[0]]==ranks[A[2]],"C_BASELINE")
 need(lists[BR[0]]=={q:lists[C[0]][q] for q in GEN} and lists[BR[1]]=={q:lists[C[0]][q] for q in ORIG},"BRIDGE_PREFIX")
def main():
 ap=argparse.ArgumentParser();ap.add_argument("mode",choices=("freeze","verify"));ap.add_argument("--contract-sha256",required=True);args=ap.parse_args();b.guard()
 c=p.read(CFG,args.contract_sha256);need(c["runner_sha256"]==p.sha_file(Path(__file__)) and c["status"]=="FROZEN_P2_0_ORTHOGONAL_REFERENCE_BLIND" and c["arms"]==list(ARMS) and c["contrasts"]==[list(x) for x in CONTRASTS],"CONTRACT")
 old=p.read(p.CONFIG,b.OLD_CONTRACT);f=p.read(b.P43,b.P43HASH);bind=f["bindings"]
 qrpath=ROOT/bind["query_receipt"]["path"];qr=p.read(qrpath,bind["query_receipt"]["sha256"])
 sr={s:p.read(ROOT/bind["scope_"+s]["path"],bind["scope_"+s]["sha256"]) for s in p.SCOPES}
 allowed={ROOT/x for x in old["pins"]}|{ROOT/x for x in c["pins"]}|{CFG,p.CONFIG,Path(__file__),Path(p.__file__),Path(b.__file__),qrpath,b.P43,b.SOL,B1/"retrieval/QueryEmbeddingReceipt.json",B1/"retrieval/PrivateNovelQueryEmbeddings.npy",p.DEST/"query/PrivateQueryEmbeddings.npy"}
 for s in p.SCOPES:allowed|={ROOT/bind["scope_"+s]["path"],p.DEST/"scopes"/s/"PrivateTargetEmbeddings.npy"}
 state=b.scope_fence(allowed,BASE)
 for x,h in c["pins"].items():need(p.sha_file(ROOT/x)==h,"PIN_DRIFT")
 p.verify_pins(old)
 bf=p.read(B1/"B1FinalVerificationReceipt.json",c["pins"][str((B1/"B1FinalVerificationReceipt.json").relative_to(ROOT))]);cf=p.read(B1/"retrieval/CandidateFreezeReceipt.json",bf["candidate_freeze_sha256"])
 need(bf["old_qwen_ranks_byte_reproduced"] and bf["control_groups_identical"]==408 and cf["sol_groups"]==1224,"B1_GATE")
 ct,qw,budget,by=p.inputs(old);sol=b.make_sol(qw,p.read(b.SOL,b.SOLHASH),budget)
 qt,qs=p.query_catalog(qw);st,ss=p.query_catalog(sol);oi={x:i for i,x in enumerate(qt)};novel=[x for x in st if x not in oi];ni={x:i for i,x in enumerate(novel)}
 nq=p.read(B1/"retrieval/QueryEmbeddingReceipt.json",cf["query_receipt_sha256"])
 need(b.catalog_hash(qw,qt,qs)==(qr["query_catalog_sha256"],qr["slot_index_sha256"]) and b.digest(qt)==nq["qwen_catalog_sha256"] and b.digest(st)==nq["sol_catalog_sha256"] and b.digest(novel)==nq["novel_catalog_sha256"],"CATALOG")
 oq=p.load_array(p.DEST/"query/PrivateQueryEmbeddings.npy",qr["query_embedding_sha256"]);nv=p.load_array(B1/"retrieval/PrivateNovelQueryEmbeddings.npy",nq["novel_embedding_sha256"]);p.check_vectors(oq,len(qt));p.check_vectors(nv,len(novel));need(len(st)==373 and len(novel)==166,"QUERY_COUNTS")
 d=BASE/"rank_freeze"
 if args.mode=="freeze":need(not d.exists(),"FREEZE_EXISTS");d.mkdir(mode=0o700)
 allr=[];allp=[];allm=[];alld=[];branks=[];tot=collections.defaultdict(collections.Counter);co=collections.defaultdict(collections.Counter);diff=collections.defaultdict(collections.Counter);scope_pins={}
 for s in p.SCOPES:
  ts=by[s];rr=sr[s];need(b.digest(ts)==rr["target_keys_sha256"] and len(ts)==rr["targets"],"TARGET_KEYS")
  tm=p.load_array(p.DEST/"scopes"/s/"PrivateTargetEmbeddings.npy",rr["target_embeddings_sha256"]);p.check_vectors(tm,len(ts))
  oscores=oq@tm.T;nscores=nv@tm.T;newscores=np.stack([oscores[oi[x]] if x in oi else nscores[ni[x]] for x in st]);need(np.isfinite(newscores).all(),"SCORES")
  bp=p.top_proposals(sol,ss,newscores,s,ts);br,bc,bco=p.arm_ranks(sol,budget,s,ts,bp);ex=cf["per_scope"][s]
  need(p.sha_bytes(b.lines_bytes(bp))==ex["sol_slot_proposals_sha256"] and p.sha_bytes(b.lines_bytes(br))==ex["sol_rank_sha256"],"B1_BYTE_BRIDGE")
  branks.extend(br);bi={(x["review_id"],x["arm"]):[tuple(t) for t in x["targets"]] for x in br}
  maxk=total(s);cache={i:list(map(int,np.argsort(-newscores[i],kind="stable")[:maxk])) for i in sorted(set(x for x in ss.values() if x is not None))}
  for row in sol:
   i=row["review_id"];cohort=row["cohort"];cap=budget[i,s];present={q:ss[i,q] is not None for q in p.SLOTS_ALL};need(present["I"] or not any(present[q] for q in GEN),"IDENTITY_SCOPE")
   ml={q:cache[ss[i,q]] if present[q] else [] for q in p.SLOTS_ALL};allp.append({"review_id":i,"scope":s,"target_keys_sha256":rr["target_keys_sha256"],"max_depth":maxk,"slots":ml})
   plans={};lists={};ranks={};ks={}
   for arm in ARMS:
    z,k=plan_for(arm,s,present);seq=proposals(z,ml);rank=fuse(z,k,seq,ts,cap);plans[arm]=z;lists[arm]=seq;ranks[arm]=rank;ks[arm]=k
    union={j for v in seq.values() for j in v};used=sum(map(len,seq.values()));planned=sum(v["topk"] for v in z.values());m={"groups":1,"planned_slots":planned,"used_slots":used,"unspent_slots":planned-used,"unique_proposals":len(union),"candidate_edges":len(rank),"empty_groups":int(not rank)}
    tot[arm].update(m);co[cohort+"|"+arm].update(m)
    allr.append({"review_id":i,"scope":s,"arm":arm,"pool_budget":cap,"targets":[list(x) for x in rank]})
    allm.append({"review_id":i,"scope":s,"arm":arm,"k":k,"plan":z,"slot_lengths":{q:len(v) for q,v in seq.items()},"proposal_union_sha256":b.digest(sorted(union)),**m})
   check_design(s,present,plans,lists,ranks,ks,cap);need(ranks[A[0]]==bi[i,"L01"] and ranks[A[2]]==bi[i,"L11"],"BASE_EQUIVALENCE")
   for ta,cb,name in CONTRASTS:
    x=ranks[ta];y=ranks[cb];diff[ta+"__vs__"+cb].update({"groups":1,"rank_sequence_changed":int(x!=y),"candidate_set_changed":int(set(x)!=set(y)),"top1_changed":int(x[:1]!=y[:1]),"top3_set_changed":int(set(x[:3])!=set(y[:3])),"top12_set_changed":int(set(x[:12])!=set(y[:12])),"used_slots_delta":sum(map(len,lists[ta].values()))-sum(map(len,lists[cb].values()))})
   x=ranks[A[0]];y=ranks[C[0]];half=ranks[BR[0]]
   if x:
    t=x[0];ti=ts.index(t);alld.append({"review_id":i,"scope":s,"l01_winner":list(t),"in_generated_half_proposals":ti in {j for v in lists[BR[0]].values() for j in v},"in_l11_proposals":ti in {j for v in lists[C[0]].values() for j in v},"rank_gen_half":half.index(t)+1 if t in half else None,"rank_l11":y.index(t)+1 if t in y else None,"winner_family_scores_at_l11":family_scores(plans[C[0]],60,lists[C[0]],ts,t),"l11_top1_family_scores":family_scores(plans[C[0]],60,lists[C[0]],ts,y[0]) if y else None})
  scope_pins[s]=rr["target_embeddings_sha256"];print(json.dumps({"scope":s,"status":"PASS_B1_BYTE_BRIDGE_AND_ORTHOGONALITY","arms":len(ARMS),"rank_groups":51*len(ARMS)}),flush=True)
 need(p.sha_bytes(b.lines_bytes(branks))==cf["sol_ranks_sha256"],"JOIN_BRIDGE")
 need(len(allr)==len(allm)==len({(x["review_id"],x["scope"],x["arm"]) for x in allr})==204*len(ARMS) and len(allp)==204 and state["denied"]==0,"CLOSURE")
 for a in ARMS:need(tot[a]["groups"]==204 and tot[a]["used_slots"]+tot[a]["unspent_slots"]==tot[a]["planned_slots"],"BUDGET")
 outputs={}
 for n,rows in {"PrivateAblationRanks.jsonl":allr,"PrivateMaxDepthProposals.jsonl":allp,"PrivateRankPlans.jsonl":allm,"PrivateWinnerDiagnostics.jsonl":alld}.items():
  data=b.lines_bytes(rows);h=p.sha_bytes(data);outputs[n]=h
  if args.mode=="freeze":need(p.save(d/n,data)==h,"WRITE")
  else:need(p.sha_file(d/n)==h,"REPLAY")
 rec={"status":"PASS_P2_0_ORTHOGONAL_RANK_FREEZE","contract_sha256":args.contract_sha256,"B1_rank_sha256_reproduced":cf["sol_ranks_sha256"],"cases":51,"scope_budgets":204,"target_concepts":30019,"arms":list(ARMS),"rank_groups":len(allr),"proposal_groups":len(allp),"winner_diagnostic_groups":len(alld),"target_matrix_pins":scope_pins,"outputs":outputs,"arm_counts":{k:dict(v) for k,v in tot.items()},"cohort_arm_counts":{k:dict(v) for k,v in co.items()},"reference_blind_rank_changes":{k:dict(v) for k,v in diff.items()},"new_llm_calls":0,"new_embedding_calls":0,"new_provider_calls":0,"reference_payload_reads":0,"historical_rank_payload_reads":0,"application_io_denials":0,"mapping_release":0}
 if args.mode=="freeze":h=p.save(d/"AblationRankFreezeReceipt.json",rec)
 else:
  need(p.read(d/"AblationRankFreezeReceipt.json")==rec,"RECEIPT_REPLAY")
  h=p.save(d/"IndependentRankVerificationReceipt.json",{"status":"PASS_P2_0_INDEPENDENT_ALL_ARM_REPLAY","rank_freeze_sha256":p.sha_file(d/"AblationRankFreezeReceipt.json"),"rank_groups":len(allr),"proposal_groups":len(allp),"outputs":outputs,"new_llm_calls":0,"new_embedding_calls":0,"reference_payload_reads":0})
 print(json.dumps({"status":rec["status"] if args.mode=="freeze" else "PASS_P2_0_INDEPENDENT_ALL_ARM_REPLAY","receipt_sha256":h,"rank_groups":len(allr),"arms":len(ARMS),"arm_counts":rec["arm_counts"],"selected_changes":{k:v for k,v in rec["reference_blind_rank_changes"].items() if k.startswith(("A_","C_"))}},ensure_ascii=False),flush=True)
if __name__=="__main__":main()
