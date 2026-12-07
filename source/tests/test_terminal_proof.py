from copy import deepcopy
from dataclasses import replace
import unittest
from framebridge_expanded.terminal_proof import Binding,proposed
cua=Binding("node","request","job","cua","","CLICK")
e={"state":"complete","node_id":"node","request_id":"request","job_id":"job","dispatched_at":1.0,"completed_at":2.0,"result":{"job_id":"job","mode":"CUA","action":"CLICK","ok":True,"exit_code":0,"frame_output":"PRIVATE_PIXELS"}}
exe=Binding("node","request","job","exec","c"*64)
x={"state":"complete","node_id":"node","request_id":"request","job_id":"job","dispatched_at":1.0,"completed_at":2.0,"result":{"job_id":"job","origin_request_id":"request","command_sha256":"c"*64,"execution_state":"not_started","ok":False,"started_at":None,"exit_code":None,"execution_may_have_started":False,"do_not_replay":True}}
class Contract(unittest.TestCase):
 def test_legacy_success(self):
  r=proposed(cua,e,signed_ingress=True);self.assertEqual(r["outcome"],"terminal_success");self.assertTrue(r["no_replay"]);self.assertIsNone(r["node_finished_at"]);self.assertNotIn("PRIVATE_PIXELS",str(r))
 def test_legacy_failure_is_not_success(self):
  v=deepcopy(e);v["result"].update(ok=False,exit_code=52);self.assertEqual(proposed(cua,v,signed_ingress=True)["outcome"],"terminal_failure")
 def test_signed_native_invocation_is_required(self):
  self.assertIsNone(proposed(cua,e))
 def test_never_substitute_an_independent_screenshot(self):
  self.assertIsNone(proposed(cua,{"mode":"CUA","screenshot":"fresh"},signed_ingress=True))
 def test_bound_action(self):
  self.assertIsNone(proposed(replace(cua,action="TYPE"),e,signed_ingress=True))
 def test_bound_request(self):
  self.assertIsNone(proposed(replace(cua,request="other"),e,signed_ingress=True))
 def test_bound_peer(self):
  self.assertIsNone(proposed(replace(cua,node="other"),e,signed_ingress=True))
 def test_contradictory_exit(self):
  v=deepcopy(e);v["result"]["exit_code"]=52;self.assertIsNone(proposed(cua,v,signed_ingress=True))
 def test_missing_time(self):
  v=deepcopy(e);v.pop("completed_at");self.assertIsNone(proposed(cua,v,signed_ingress=True))
 def test_unknown_outcomes(self):
  v=deepcopy(e);v["result"]["execution_state"]="outcome_unknown";self.assertIsNone(proposed(cua,v,signed_ingress=True))
 def test_distinct_nonstart(self):
  self.assertEqual(proposed(exe,x,signed_ingress=True)["outcome"],"proven_not_started")
 def test_nonstart_with_unknown_effects(self):
  v=deepcopy(x);v["result"].pop("execution_may_have_started");self.assertIsNone(proposed(exe,v,signed_ingress=True))
 def test_nonstart_conflicting_claim(self):
  v=deepcopy(x);v["result"]["started_at"]=1;self.assertIsNone(proposed(exe,v,signed_ingress=True))
 def test_nonstart_wrong_digest(self):
  self.assertIsNone(proposed(replace(exe,digest="b"*64),x,signed_ingress=True))
