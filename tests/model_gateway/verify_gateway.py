#!/usr/bin/env python3
"""Offline tests. No model, network, reference, or external provider calls."""
from pathlib import Path
import sys,json,copy,unittest,tempfile,subprocess,os
from unittest.mock import patch
ROOT=Path.cwd();sys.path.insert(0,str(ROOT/"src/model_gateway"));import gateway as g
class TestGateway(unittest.TestCase):
 def setUp(self):
  self.cs=json.loads((ROOT/"configs/model_gateway/P4SyntheticCases_v0.1.json").read_bytes())
  self.ps=json.loads((ROOT/"configs/model_gateway/Profiles_v0.1.json").read_bytes())
  self.p=g.prepare("TEST-BATCH",self.cs,self.ps);self.pin=g.objhash(self.p);self.ts=g.taskmap(self.p)
  self.t=next(iter(self.ts.values()))
 def test_cross_product_and_equal_inputs(self):
  self.assertEqual(len(self.ts),9)
  for c in self.cs:
   v=[t for t in self.ts.values() if t["case_id"]==c["case_id"]]
   self.assertEqual(len(v),3);self.assertEqual(len({x["messages_sha256"] for x in v}),1);self.assertEqual(len({x["framed_prompt_sha256"] for x in v}),1)
 def test_config_model_selection(self):
  ps=copy.deepcopy(self.ps);ps[0]["model"]="gemini-4-neon-xhigh";q=g.prepare("TEST-ALT",self.cs,ps)
  self.assertEqual(q["tasks"][0]["model_requested"],"gemini-4-neon-xhigh")
  self.assertEqual(q["tasks"][0]["messages_sha256"],self.t["messages_sha256"])
 def test_reject_auto(self):
  ps=copy.deepcopy(self.ps);ps[0]["model"]="auto"
  with self.assertRaises(ValueError):g.prepare("TEST-BATCH",self.cs,ps)
 def test_reserved_provider_cannot_dispatch(self):
  ps=copy.deepcopy(self.ps);ps[-1]["enabled"]=True
  with self.assertRaises(ValueError):g.prepare("TEST-BATCH",self.cs,ps)
 def test_classification_rejected(self):
  cs=copy.deepcopy(self.cs);cs[0]["classification"]="PRIVATE"
  with self.assertRaises(ValueError):g.prepare("TEST-BATCH",cs,self.ps)
 def test_bad_task_hash(self):
  p=copy.deepcopy(self.p);p["tasks"][0]["messages"][0]["content"]="tampered"
  with self.assertRaises(ValueError):g.validate_pack(p)
 def test_cross_model_content_drift_even_resealed(self):
  p=copy.deepcopy(self.p);t=p["tasks"][0];t["messages"][0]["content"]="different"
  t["messages_sha256"]=g.objhash(t["messages"]);t["framed_prompt_sha256"]=g.digest(g.frame(t["messages"]).encode());t["task_sha256"]=g.objhash({k:v for k,v in t.items() if k!="task_sha256"})
  with self.assertRaises(ValueError):g.validate_pack(p)
 def test_no_approval_no_live(self):
  with self.assertRaises(ValueError):g.approval(self.p,self.pin,[self.t["task_id"]],False)
 def test_approval_limited_task_set(self):
  a=g.approval(self.p,self.pin,[self.t["task_id"]],True)
  g.check_approval(self.p,self.pin,a,self.t)
  other=list(self.ts.values())[1]
  with self.assertRaises(ValueError):g.check_approval(self.p,self.pin,a,other)
 def test_approval_tamper(self):
  a=g.approval(self.p,self.pin,[self.t["task_id"]],True);a["owner_no_paid_overages_attested"]=False
  with self.assertRaises(ValueError):g.check_approval(self.p,self.pin,a,self.t)
 def test_mock_batch(self):
  b=g.bundle(self.p,self.pin,"OFFLINE_MOCK",[g.mock(t,self.pin) for t in self.ts.values()]);g.check_bundle(self.p,self.pin,b)
  self.assertEqual(b["response_count"],9);self.assertTrue(all(x["status"]=="MOCK_ONLY" and x["metadata"]["provider_calls"]==0 for x in b["responses"]))
 def test_response_content_tamper(self):
  x=g.mock(self.t,self.pin);x["raw_response"]="tampered"
  with self.assertRaises(ValueError):g.validate_response(self.t,self.pin,x,"OFFLINE_MOCK")
 def test_mock_cannot_masquerade_live(self):
  x=g.mock(self.t,self.pin)
  with self.assertRaises(ValueError):g.validate_response(self.t,self.pin,x,"NATIVE_CLI")
 def test_duplicate_or_incomplete_bundle(self):
  r=[g.mock(t,self.pin) for t in self.ts.values()]
  for rr in (r[:-1],r+[r[0]]):
   with self.assertRaises(ValueError):g.bundle(self.p,self.pin,"OFFLINE_MOCK",rr)
 def test_wrong_approval_import(self):
  a=g.approval(self.p,self.pin,[self.t["task_id"]],True);h=g.objhash(a)
  x=g.response(self.t,self.pin,"NATIVE_CLI","CLI_COMPLETED_UNATTESTED","{}",1,0,{},h);b=g.bundle(self.p,self.pin,"NATIVE_CLI",[x],h)
  with self.assertRaises(ValueError):g.check_bundle(self.p,self.pin,b)
  g.check_bundle(self.p,self.pin,b,a,h)
 def test_cli_arguments(self):
  for t in self.ts.values():
   argv,stdin,mode=g.cli_argv(t,"/mock/client",Path("/isolated"),Path("/final"))
   self.assertIn(t["model_requested"],argv);self.assertNotIn("--force",argv);self.assertNotIn("--dangerously-skip-permissions",argv);self.assertNotIn("--continue",argv)
   if t["provider"]=="codex":
    self.assertEqual(stdin,g.frame(t["messages"]).encode());self.assertIn("read-only",argv);self.assertIn("--ephemeral",argv)
   else:
    self.assertEqual(argv[-1],g.frame(t["messages"]));self.assertIsNone(stdin)
 def test_clean_environment(self):
  with patch.dict(os.environ,{"OPENAI_API_KEY":"SYNTHETIC_SECRET","CURSOR_API_KEY":"SYNTHETIC_SECRET","GEMINI_API_KEY":"SYNTHETIC_SECRET"}):
   v=g.env_for_cli();self.assertTrue(all(k not in v for k in ("OPENAI_API_KEY","CURSOR_API_KEY","GEMINI_API_KEY")))
 def fake_exec(self,provider,outcome):
  t=next(x for x in self.ts.values() if x["provider"]==provider)
  a=g.approval(self.p,self.pin,[t["task_id"]],True);ah=g.objhash(a)
  # Only test-created private temp directories beneath the server data volume.
  tmp=Path(tempfile.mkdtemp(prefix="p45-offline-",dir=ROOT/".runtime/tmp"))
  calls=[]
  def fake(argv,**kw):
   calls.append(list(argv))
   if argv[1:]==["login","status"]:return subprocess.CompletedProcess(argv,0,b"Logged in using ChatGPT",b"")
   if outcome=="timeout":raise subprocess.TimeoutExpired(argv,kw["timeout"])
   if outcome=="failure":return subprocess.CompletedProcess(argv,7,b"",b"synthetic error")
   raw=b'{"identity":[],"state":[],"composition":[],"region":[]}'
   if provider=="codex":
    dest=Path(argv[argv.index("--output-last-message")+1]);dest.write_bytes(raw)
    event={"type":"item.completed","item":{"type":"command_execution" if outcome=="tool" else "agent_message"}}
    return subprocess.CompletedProcess(argv,0,json.dumps(event).encode()+b"\n",b"")
   if provider=="cursor":return subprocess.CompletedProcess(argv,0,json.dumps({"result":raw.decode()}).encode(),b"")
   return subprocess.CompletedProcess(argv,0,raw,b"")
  with patch.object(g,"safe_binary",return_value="/mock/client"),patch.object(g.subprocess,"run",side_effect=fake):
   x=g.live_run(t,self.pin,a,ah,tmp)
   with self.assertRaises(ValueError):g.live_run(t,self.pin,a,ah,tmp)
  self.assertEqual(len(calls),2 if provider=="codex" else 1)
  self.assertEqual(g.read(tmp/t["task_id"]/"ResponseEnvelope.json"),x)
  self.assertTrue((tmp/t["task_id"]/"DispatchIntent.json").is_file())
  return x
 def test_native_argv_parser_kanban(self):
  for p in ("agy","codex","cursor"):
   with self.subTest(p=p):self.assertEqual(self.fake_exec(p,"ok")["status"],"CLI_COMPLETED_UNATTESTED")
 def test_failed_reserved_no_retry(self):self.assertEqual(self.fake_exec("agy","failure")["status"],"CLI_FAILED")
 def test_timeout_reserved_no_retry(self):self.assertEqual(self.fake_exec("cursor","timeout")["status"],"CLI_TIMEOUT")
 def test_observed_tools_held(self):self.assertEqual(self.fake_exec("codex","tool")["status"],"CLI_TOOL_ACTIVITY_HOLD")
if __name__=="__main__":unittest.main()
