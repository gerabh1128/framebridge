"""Actual GTK/VTE render in an isolated Xvfb desktop and private tmux."""
import os
from pathlib import Path
import subprocess
import tempfile
import time
import unittest
from framebridge_expanded import activity_data as data, fleet_activity as f, unified_viewer as u

@unittest.skipUnless(os.environ.get("DISPLAY"),"Requires an isolated Xvfb display")
class FleetGTK(unittest.TestCase):
    def test_remote_activity_visible_without_local_history_or_repeated_hostname(self):
        import gi
        gi.require_version("Gtk","3.0")
        from gi.repository import Gtk,GLib
        from framebridge_expanded.viewer import SESSION
        with tempfile.TemporaryDirectory(prefix="fbgtk-",dir="/tmp") as d:
            root=Path(d);tmux=["/usr/bin/tmux","-S",str(root/"qa.sock")]
            subprocess.run([*tmux,"-f","/dev/null","new-session","-d","-s",SESSION,"/usr/bin/sleep 40"],check=True,timeout=5)
            nid="11111111-1111-4111-8111-111111111111"
            remote_id="22222222-2222-4222-8222-222222222222"
            profile=data.Profile(root,nid,"NODE-A","node")
            local={"id":"local-job","state":"completed","node_label":"NODE-A","executed_hostname":"NODE-A",
                   "created":100,"started":101,"finished":102,"exit_code":"0"}
            activity={"ok":True,"enabled":True,"observer_id":nid,
                      "rows":[f.project(remote_id,"NODE-B","remote-job","running","worker-real",100,101)],
                      "limited":False,"local_observed":True}
            result={"counts":{"completed":1},"other":0,"total":1,"offset":0,"jobs":[local],
                    "updated":time.time(),"fleet_activity":activity,
                    "admission":{"state":"paused","changed_at":1796212800,"reason":"package_maintenance"}}
            window=None
            try:
                window,terminal,history,state=u.create_window(profile,tmux,dict(os.environ),observe=lambda _:result)
                def wait_for(fn,seconds=6):
                    end=time.monotonic()+seconds
                    while time.monotonic()<end:
                        while Gtk.events_pending():Gtk.main_iteration_do(False)
                        if fn():return True
                        time.sleep(.03)
                    return False
                def txt(v):
                    b=v.get_buffer()
                    return b.get_text(b.get_start_iter(),b.get_end_iter(),True)
                self.assertTrue(wait_for(lambda:"worker-real | JOB: remote-job" in txt(state["fleet_view"])))
                self.assertTrue(state["fleet_scroll"].get_visible())
                self.assertTrue(state["admission_status"].get_visible())
                self.assertIn("Admission paused",state["admission_status"].get_text())
                self.assertIn("package maintenance",state["admission_status"].get_text())
                self.assertFalse(state["history_expander"].get_expanded())
                self.assertIn("STATE: Running",txt(state["fleet_view"]))
                self.assertIn("JOB: local-job",txt(history))
                self.assertNotIn("NODE-A",txt(history))
                activity["rows"]=[f.project(remote_id,"NODE-B","remote-job","completed","worker-real",100,101,107,"0")]
                self.assertTrue(wait_for(lambda:"STATE: Completed" in txt(state["fleet_view"])))
                self.assertIn("EXIT: 0",txt(state["fleet_view"]))
                result["fleet_activity"]=None
                self.assertTrue(wait_for(lambda:not state["fleet_scroll"].get_visible()))
                self.assertNotIn("remote-job",txt(state["fleet_view"]))
            finally:
                if window is not None:window.destroy()
                subprocess.run([*tmux,"kill-server"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5)

if __name__=="__main__":unittest.main()
