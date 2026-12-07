from contextlib import closing
import sqlite3
import unittest
from unittest.mock import Mock, patch
from framebridge_expanded import broker, node, update_control, unified_viewer

PAUSED = {"state": "paused", "changed_at": 1796212800, "reason": "package_maintenance"}
PATH = "/fbpair/v1/node/poll"

class AdmissionVisibility(unittest.TestCase):
    def test_gate_metadata_contains_no_job_or_user_fields(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute(update_control.SCHEMA)
            db.execute("CREATE TABLE jobs (id,state,created)")
            db.execute("INSERT INTO owner_update_gate VALUES(1,1,?)", (PAUSED["changed_at"],))
            self.assertEqual(update_control.snapshot(db)["admission"], PAUSED)

    def test_local_header_distinguishes_pause_from_transport(self):
        value = unified_viewer.summary({"counts": {}, "admission": PAUSED})
        self.assertIn("Admission paused", value)
        self.assertIn("package maintenance", value)
        self.assertIn("2026", value)
        self.assertIn("Admission unknown", unified_viewer.summary({"counts": {}}))

    def test_mixed_version_poll_is_legacy_until_feature_seen(self):
        with patch("framebridge_expanded.admission_view.read_local", return_value=PAUSED):
            self.assertEqual(node._admission_poll_payload("/not-accessed", []), {})
            self.assertEqual(node._admission_poll_payload("/not-accessed", ["admission-status-v1"]), {"admission":PAUSED})

    def test_only_authenticated_and_valid_payload_updates_admission(self):
        s = Mock()
        s.next_read.return_value = None
        s.activity_feed = None
        body = {"kind":"node.poll", "schema":1, "node_id":"n", "timestamp":1, "node_proof":{},
                "payload":{"admission":PAUSED}}
        s.verify_node_envelope.return_value = (False, "signature_invalid")
        self.assertEqual(broker._node_message_response(s, PATH, body)[0], 403)
        s.note_admission.assert_not_called()
        s.verify_node_envelope.return_value = (True, {})
        invalid=dict(body,payload={"admission": dict(PAUSED, note="arbitrary text")})
        self.assertEqual(broker._node_message_response(s,PATH,invalid)[0],400)
        s.note_admission.assert_not_called()
        status, reply = broker._node_message_response(s,PATH,body)
        self.assertEqual(status,200)
        self.assertIn("admission-status-v1",reply["protocol_features"])
        s.note_admission.assert_called_once_with("n",PAUSED)
        s.next_read.assert_called_once_with("n")

    def test_remote_observation_expires_without_becoming_open(self):
        from framebridge_expanded import admission_view
        self.assertEqual(admission_view.fresh((10, PAUSED), now=12), PAUSED)
        self.assertEqual(admission_view.fresh((10, PAUSED), now=30)["state"], "unknown")
        self.assertEqual(admission_view.fresh(None, now=12)["state"], "unknown")

    def test_explicitly_rejected_admission_recovers_legacy_poll_but_not_unknown_errors(self):
        opts = {"ctx": None, "state": "/unused", "outbound": None, "recover": False}
        payload = {"admission": PAUSED}
        with patch.object(node, "_post_with_recovery", side_effect=[
                broker.BrokerError("BROKER_NODE_POLL_PAYLOAD_INVALID"), {"ok": True}]) as post:
            self.assertEqual(node._poll_admission("https://broker.example", payload, **opts), {"ok": True})
            self.assertEqual([c.args[2] for c in post.call_args_list], [payload, {}])
        with patch.object(node, "_post_with_recovery", side_effect=broker.BrokerError("BROKER_TRANSPORT_FAILED")) as post:
            with self.assertRaises(broker.BrokerError):
                node._poll_admission("https://broker.example", payload, **opts)
            self.assertEqual(post.call_count, 1)
