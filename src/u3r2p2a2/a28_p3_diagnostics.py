#!/usr/bin/env python3
"""Retrospective A2.8 P3 output validation and subgroup diagnosis. Local only.
No new retrieval, no tuning, no new confirmation set; original scorer unchanged.
"""
from pathlib import Path
import hashlib,json,collections,stat,os
from tokenizers import Tokenizer
B=Path("runs/B2/U3-B/C2/R2/P2/A2");P=B.parent
E=B/"candidate_recovery_evaluation_001";D=B/"candidate_recovery_001";OUT=B/"candidate_recovery_p3_validation_001"
ARMS=("H0","G0","G1","G2","G3");SCOPES=("FoodOn","FDC_SR_Legacy","FNDDS","FOODON_EXTENSION")
def sha(raw):return hashlib.sha256(raw).hexdigest()
def pin(p,h):
 p=Path(p);assert p.is_file() and not p.is_symlink()
 raw=p.read_bytes();assert sha(raw)==h,"PIN_DRIFT";return raw
def j(p,h):return json.loads(pin(p,h))
def save(p,x):
 raw=(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 return sha(raw)
def support(x):return x["relation"] in {"EXACT","CLOSE","BROADER_TARGET","NARROWER_TARGET","RELATED","CONDITIONAL"} and x["applicability"]!="UNRESOLVED"
def main():
 assert not OUT.exists()
 er="d527b983c669aa5422bccd13a2737d9d38b390e61fb478193f02e093966d5656"
 r=j(E/"EvaluationReceipt.json",er)
 a=j(E/"AggregateComparison.json",r["aggregate_sha256"])
 pc=[json.loads(x) for x in pin(E/"PrivateCaseComparison.jsonl",r["private_case_sha256"]).splitlines()]
 for p,h in r["input_sha256"].items():pin(p,h)
 assert len(pc)==6700 and len(a["metrics"])==250 and len(a["paired"])==100 and len(a["factorial"])==20
 ag={(x["cohort"],x["report"],x["domain"],x["arm"],x["k"]):x for x in a["metrics"]}
 grouped=collections.defaultdict(list)
 def mk(x):return tuple(x[k] for k in ("cohort","report","domain","arm","k"))
 for x in pc:grouped[mk(x)].append(x)
 assert set(ag)==set(grouped) and len(grouped)==250
 hit={};den={}
 for k,x in ag.items():
  g=grouped[k];h={t["review_id"] for t in g if t["hit"]};z={t["review_id"] for t in g if t["has_reference"]}
  assert len(g)==len({t["review_id"] for t in g})==x["cases"] and h<=z
  assert (len(h),len(z))==(x["hit_cases"],x["reference_cases"])
  assert x["reference_hit_fraction"]==(len(h)/len(z) if z else None)
  for a1,b1 in (("reference_edges","reference_edges"),("reference_edges_hit","reference_hits"),("negative_overlap","negative_overlap"),("candidate_edges","candidate_edges")):assert x[a1]==sum(t[b1] for t in g)
  assert x["cases_with_candidates"]==sum(t["candidate_edges"]>0 for t in g)
  assert x["candidate_edges"]==sum(x[k2] for k2 in ("reference_edges_hit","negative_overlap","unreviewed_edges","reviewed_neither"))
  hit[k]=h;den[k]=z
 for x in a["paired"]:
  def k(arm):return (x["cohort"],x["report"],x["domain"],arm,x["k"])
  h1,h0=hit[k(x["treatment"])],hit[k(x["control"])];z=den[k(x["control"])]
  assert z==den[k(x["treatment"])]
  assert (len(h1&h0),len(h1-h0),len(h0-h1),len(z-(h1|h0)))==(x["both"],x["treatment_only"],x["control_only"],x["neither"])
 for x in a["factorial"]:
  def k(arm):return (x["cohort"],x["report"],x["domain"],arm,x["k"])
  v0,v1,v2,v3=[len(hit[k(arm)]) for arm in ARMS[1:]]
  assert x["denominator"]==len(den[k("G0")])
  assert [x[k2] for k2 in ("query_only_delta_cases","target_only_delta_cases","query_delta_with_multisurface","target_delta_with_reconstructed_query","joint_delta_cases","interaction_delta_cases")]==[v1-v0,v2-v0,v3-v2,v3-v1,v3-v0,v3-v2-v1+v0]
 series=0
 for k in ag:
  if k[-1]!=1:continue
  sets=[hit[k[:-1]+(x,)] for x in (1,3,5,12,"POOL")]
  assert all(x<=y for x,y in zip(sets,sets[1:]));series+=1
 assert series==50
 fr=j(D/"CandidateFreezeReceipt.json",r["candidate_receipt_sha256"])
 qr=j(B/"query_reconstruction_001/QueryFreezeReceipt.json",fr["query_receipt_sha256"])
 q=j(B/"query_reconstruction_001/PrivateQueryViews51.json",qr["private_query_views_sha256"])
 qs={x["review_id"]:x for x in q["queries"]};assert len(qs)==51
 model=Path("runs/B2/U3-B/inputs/e5-small-xenova")
 tokpath=model/"tokenizer.json";pin(tokpath,"0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39")
 tok=Tokenizer.from_file(str(tokpath));tok.no_truncation();tok.no_padding()
 features={}
 for i,x in qs.items():
  views=tok.encode_batch(x["q1"])
  features[i]={"kind":x["native_kind"],"label_hypothesis":"PRESENT" if any(z["field"]=="source_native_label" for z in x["hypotheses"]) else "ABSENT","truncation":"TRUNCATED" if any(len(z.ids)>64 for z in views) else "NOT_TRUNCATED","truncated_views":sum(len(z.ids)>64 for z in views)}
 assert sum(x["truncated_views"] for x in features.values())==16
 # Subgroup diagnostics are exploratory, no case identities are output.
 sub=[]
 for c in ("EXPOSED19","EXPOSED32"):
  ids={i for i,x in qs.items() if x["cohort"]==c}
  for dim in ("kind","label_hypothesis","truncation"):
   for g in sorted({features[i][dim] for i in ids}):
    subset={i for i in ids if features[i][dim]==g}
    for k in (12,"POOL"):
     row={"cohort":c,"dimension":dim,"group":g,"cases":len(subset),"k":k,"arms":{}}
     for arm in ARMS:
      v=[x for x in grouped[c,"RAW_PRIMARY","ORIGINAL",arm,k] if x["review_id"] in subset]
      assert len(v)==len(subset)
      row["reference_cases"]=sum(x["has_reference"] for x in v)
      row["reference_edges"]=sum(x["reference_edges"] for x in v)
      row["arms"][arm]={"hit_cases":sum(x["hit"] for x in v),"hit_edges":sum(x["reference_hits"] for x in v),"marked_negative_overlap":sum(x["negative_overlap"] for x in v),"candidate_edges":sum(x["candidate_edges"] for x in v)}
     sub.append(row)
 # Supplemental scope diagnostics using the already-frozen rank/AI reference artifacts, no scoring code rerun.
 ranks=[json.loads(x) for x in pin(D/"PrivateRanks.jsonl",fr["rank_sha256"]).splitlines()]
 ir=j(B/"comparison_import_001/ImportReceipt.json","2a3309d40fe9b18d9d96a7999e43241253abee7fdb0939ae08beda36434220b8")
 bun=j(B/"comparison_import_001/PrivateComparisonInputBundle.json",ir["private_bundle_sha256"])
 drec=j(P/"A1/retrieval_replay_001/RetrievalReplayReceipt.json","0de511fe7b673810ec3f8042c2511827e0f1313608cdb05fd9dcc64e30b3dba2")
 old=[json.loads(x) for x in pin(P/"A1/retrieval_replay_001/Ranks.jsonl",drec["output_sha256"]["Ranks.jsonl"]).splitlines()]
 ranks += [{**x,"arm":"H0"} for x in old+bun["ranks"] if x["arm"]=="BASELINE_FUSION"]
 ri={(x["review_id"],x["scope"],x["arm"]):x for x in ranks};assert len(ri)==len(ranks)==1020
 p1=P.parent/"P1/real_001";f=j(p1/"P1FreezeReceipt.json","4f8a6402bc4a34e5e1058670c735bbf78aabef26c949b3e6dc6a53c9fc630ae5")
 cp=P.parent/"Reference44_Gemini_001";cr=j(cp/"CriticFreezeReceipt.json",f["critic_receipt_sha256"])
 refs={x["review_id"]:x for x in (json.loads(y) for y in pin(cp/"ReviewRecords.jsonl",cr["output_file_hashes"]["ReviewRecords.jsonl"]).splitlines()) if x["review_id"] in qs}
 refs.update({x["review_id"]:x for x in bun["references"]});assert set(refs)==set(qs)
 u=j("runs/B2/U3-B/C2/R2/real_001/controller_private/FrozenTargetUniverse.json","311ce55e814aae9ea473609811b9be621f42d52bf2eedf68fcca610adb6f8163")
 o=set(map(tuple,u["original"]));e=set(map(tuple,u["extension"]))
 by={s:{x for x in o if x[0]==s} for s in SCOPES[:3]};by[SCOPES[3]]=e
 result=[];pair_effects=[]
 for c in ("EXPOSED19","EXPOSED32"):
  ids={i for i,x in qs.items() if x["cohort"]==c}
  for k in (12,"POOL"):
   for sc in SCOPES:
    z=by[sc]
    pos={i:{tuple(x["target_key"]) for x in refs[i]["independent_candidates"] if support(x)}&z for i in ids}
    neg={i:{tuple(x["target_key"]) for x in refs[i]["hard_negatives"]}&z for i in ids}
    row={"cohort":c,"k":k,"scope":sc,"reference_cases":sum(bool(v) for v in pos.values()),"reference_edges":sum(map(len,pos.values())),"arms":{}}
    for arm in ARMS:
     ca={i:{tuple(x) for x in (ri[i,sc,arm]["targets"] if k=="POOL" else ri[i,sc,arm]["targets"][:k])} for i in ids}
     assert all(ca[i]<=z for i in ids)
     row["arms"][arm]={"hit_cases":sum(bool(ca[i]&pos[i]) for i in ids),"hit_edges":sum(len(ca[i]&pos[i]) for i in ids),"marked_negative_overlap":sum(len(ca[i]&neg[i]) for i in ids),"candidate_edges":sum(map(len,ca.values()))}
    result.append(row)
   sc_rows=[x for x in result if x["cohort"]==c and x["k"]==k and x["scope"]!="FOODON_EXTENSION"]
   for arm in ARMS:
    m=ag[c,"RAW_PRIMARY","ORIGINAL",arm,k]
    assert sum(x["reference_edges"] for x in sc_rows)==m["reference_edges"]
    for field,aggfield in (("hit_edges","reference_edges_hit"),("marked_negative_overlap","negative_overlap"),("candidate_edges","candidate_edges")):assert sum(x["arms"][arm][field] for x in sc_rows)==m[aggfield]
   for x,y in (("G1","G0"),("G2","G0"),("G3","G0"),("G3","G1"),("G3","G2")):
    v=hit[c,"RAW_PRIMARY","ORIGINAL",x,k];w=hit[c,"RAW_PRIMARY","ORIGINAL",y,k];n=den[c,"RAW_PRIMARY","ORIGINAL",y,k]
    pair_effects.append({"cohort":c,"k":k,"treatment":x,"control":y,"denominator":len(n),"gain":len(v-w),"loss":len(w-v),"difference":len(v)-len(w)})
 assert all(stat.S_IMODE(p.stat().st_mode)==0o600 for p in E.iterdir())
 out={"version":"A2.8-P3-EXPLORATORY-DIAGNOSTICS-v0.1","status":"PASS_OUTPUT_RECONCILIATION_AND_EXPLORATORY_STRATIFICATION","evaluation_receipt_sha256":er,"checks":{"aggregate_groups":250,"paired_groups":100,"factorial_groups":20,"private_case_rows":6700,"monotone_series":50,"input_pins_verified":len(r["input_sha256"]),"output_hashes_verified":2},"subgroups":sub,"scopes":result,"case_effects":pair_effects,"truncated_views":16,"limitations":["Exploratory, exposed development cohorts; subgroup differences not causal or confirmatory.","Query reconstruction uses deterministic source-grounded role/lexicon hypotheses; no generative LLM.","H0 and matched G0 are distinct executions; historical bridge drift not explained by this diagnostic.","AI references incomplete and not expert Gold. Negative labels are marked overlaps, not demonstrated errors. No mapping release."],"mapping_release":0}
 OUT.mkdir(mode=0o700)
 h=save(OUT/"A28P3SupplementaryDiagnostics.json",out)
 # Freeze output validation and local-only derived outputs; no repeat of original scoring.
 receipt={"version":"A2.8-P3-POST-EVALUATION-RECEIPT-v0.1","status":out["status"],"evaluation_receipt_sha256":er,"aggregate_comparison_sha256":r["aggregate_sha256"],"supplement_sha256":h,"checks":out["checks"],"diagnostic_script_sha256":sha(Path(__file__).read_bytes()),"new_embedding_calls":0,"frozen_evaluation_rerun":False,"new_confirmation_set":False,"scientific_reference_qualified":False,"mapping_release":0}
 rh=save(OUT/"A28P3ValidationReceipt.json",receipt)
 # Compact summary for the research lead; no private case identifiers, native labels or targets.
 print(json.dumps({"status":out["status"],"validation_sha256":rh,"supplement_sha256":h,"checks":out["checks"],"subgroup_top12":[[x["cohort"],x["dimension"],x["group"],x["cases"],x["reference_cases"],*[x["arms"][a]["hit_cases"] for a in ARMS]] for x in sub if x["k"]==12],"scope_top12":[[x["cohort"],x["scope"],x["reference_cases"],x["reference_edges"],*[x["arms"][a]["hit_edges"] for a in ARMS]] for x in result if x["k"]==12],"scope_pool":[[x["cohort"],x["scope"],x["reference_cases"],x["reference_edges"],*[x["arms"][a]["hit_edges"] for a in ARMS]] for x in result if x["k"]=="POOL"]},ensure_ascii=False,separators=(",",":")))
if __name__=="__main__":main()
