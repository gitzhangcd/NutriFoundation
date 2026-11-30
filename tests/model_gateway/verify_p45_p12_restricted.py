#!/usr/bin/env python3
"""Synthetic/offline tests for restricted-only transport."""
import unittest,sys,copy,json
from pathlib import Path
ROOT=Path.cwd();sys.path.insert(0,str(ROOT/"src/model_gateway"));import restricted_codex_v01 as m
g=m.g
C=next(x for x in json.loads((ROOT/"configs/model_gateway/P4SyntheticCases_v0.1.json").read_bytes()) if x["case_id"]=="oat_drink")
S={**C,"case_id":"smoke_oat"}
H="a"*64
class Tests(unittest.TestCase):
 def test_smoke(self):
  p=m.pack(m.SMOKE,[S],m.SYN,0,None,None);h=g.objhash(p);a=m.approval(p,h);m.check_approval(p,h,a,g.objhash(a))
 def test_real_needs_both_hashes(self):
  cs=[{**C,"classification":m.CLASS,"case_id":f"rc_{i:032x}"} for i in range(8)]
  with self.assertRaises(ValueError):m.pack("P45-P12-CODEX-B01",cs,m.CLASS,1,None,H)
  with self.assertRaises(ValueError):m.pack("P45-P12-CODEX-B01",cs,m.CLASS,1,H,None)
  p=m.pack("P45-P12-CODEX-B01",cs,m.CLASS,1,H,H)
  self.assertEqual(m.check_pack(p),p)
  for x in cs:
   with self.assertRaises(ValueError):g.case(x)
 def test_evidence_scope(self):
  e=json.loads(S["messages"][1]["content"]);e["cohort"]="EXPOSED19"
  c=copy.deepcopy(S);c["messages"][1]["content"]=json.dumps(e,separators=(",",":"))
  with self.assertRaises(ValueError):m.check_case(c,m.SYN)
 def test_wrong_hash(self):
  p=m.pack(m.SMOKE,[S],m.SYN,0,None,None);h=g.objhash(p);a=m.approval(p,h)
  with self.assertRaises(ValueError):m.check_approval(p,h,a,"0"*64)
 def test_stdin_and_controls(self):
  argv=m.command("/mock/codex",Path("/empty/LastMessage.txt"));self.assertEqual(argv[-1],"-");self.assertNotIn(m.frame(S["messages"]).decode(),argv)
  self.assertIn("--ephemeral",argv);self.assertIn("read-only",argv);self.assertIn("--ignore-user-config",argv);self.assertIn('web_search="disabled"',argv);self.assertIn("mcp_servers={}",argv);self.assertIn('model_provider="openai"',argv);self.assertIn('model_reasoning_effort="ultra"',argv)
  for f in m.FLAGS:self.assertIn(f,argv)
 def test_event_allowlist(self):
  ev=[{"type":"thread.started"},{"type":"turn.started"},{"type":"item.completed","item":{"type":"reasoning"}},{"type":"item.completed","item":{"type":"agent_message"}},{"type":"turn.completed"}]
  raw=lambda a:("\n".join(json.dumps(x) for x in a)).encode()
  self.assertTrue(m.admitted(m.check_events(raw(ev))))
  for t in ("command_execution","file_change","mcp_tool_call","web_search","unrecognized_tool"):
   self.assertFalse(m.admitted(m.check_events(raw(ev+[{"type":"item.completed","item":{"type":t}}]))))
  self.assertFalse(m.admitted(m.check_events(raw(ev)+b"\nunknown")))
  self.assertFalse(m.admitted(m.check_events(raw(ev[:-1]))))
 def test_no_relabel(self):
  c={**S,"classification":m.CLASS}
  with self.assertRaises(ValueError):m.check_case(c,m.CLASS)
 def test_pack_tamper(self):
  p=m.pack(m.SMOKE,[S],m.SYN,0,None,None);p["model_requested"]="auto"
  with self.assertRaises(ValueError):m.check_pack(p)
 def test_response_binding_and_hold(self):
  p=m.pack(m.SMOKE,[S],m.SYN,0,None,None);ph=g.objhash(p);a=m.approval(p,ph);ah=g.objhash(a);t=p["tasks"][0]
  raw='{"identity":[],"state":[],"composition":[],"region":[]}'
  r={"version":m.V,"case_id":t["case_id"],"task_sha256":t["task_sha256"],"messages_sha256":t["messages_sha256"],"framed_prompt_sha256":t["framed_prompt_sha256"],"pack_sha256":ph,"approval_sha256":ah,"model_requested":m.MODEL,"effort_requested":m.EFFORT,"model_reported":None,"actual_backend_identity_verified":False,"effective_decoding":None,"billing_amount":None,"billing_visibility":"UNAVAILABLE","runtime_seconds":1,"process_returncode":0,"status":m.OK,"raw_response":raw,"raw_response_sha256":g.digest(raw.encode()),"metadata":{"event_summary":{"unadmitted_events":0,"completed_turns":1,"completed_messages":1},"final_file_sha256":g.digest(raw.encode())}}
  b={"version":m.V,"batch_id":m.SMOKE,"pack_sha256":ph,"approval_sha256":ah,"responses":[r],"response_count":1,"feature_overrides":{f:"false" for f in m.FLAGS}}
  m.check_bundle(p,ph,a,ah,b)
  z=copy.deepcopy(b);z["responses"][0]["metadata"]["event_summary"]["unadmitted_events"]=1
  with self.assertRaises(ValueError):m.check_bundle(p,ph,a,ah,z)
  z=copy.deepcopy(b);z["responses"][0]["raw_response"]="tampered"
  with self.assertRaises(ValueError):m.check_bundle(p,ph,a,ah,z)
if __name__=="__main__":unittest.main()
