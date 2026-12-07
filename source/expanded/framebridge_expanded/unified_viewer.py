"""One minimal FBTERM window: read-only history and the Original tmux client.

The local history omits the redundant host name. A bounded, authenticated
fleet metadata strip shows remote activity automatically in the same window.
The VTE terminal remains an explicit read-only local tmux attachment.
No shell, remote command output, job submission, replay, or credential prompt.
"""
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import hashlib
import os
from pathlib import Path
import socket
import sys

from . import __version__, activity_data as data, admission_view

TITLE = ">framebridge_"
LABELS = {"queued": "Queued", "in_flight": "Starting", "running": "Running",
          "completed": "Completed", "not_started": "Not started",
          "expired_before_start": "Expired before start",
          "outcome_unknown": "Outcome unconfirmed", "unverified": "Unverified"}
CSS = b"""
window.fbterm { background-color: #1c1c1c; color: #d0d0d0; }
.fbterm label { color: #d0d0d0; font-family: monospace; font-size: 11pt; font-weight: normal; }
.fbterm .status-header { background-color: #303030; }
.fbterm .history text { background-color: #242424; color: #d0d0d0; }
.fbterm .history { font-family: monospace; font-size: 10pt; font-weight: normal; }
.fbterm separator { background-color: #494949; min-height: 1px; }
.fbterm expander { background-color: #292929; color: #d0d0d0; padding: 5px 7px; }
"""


def profile_id(path):
    return hashlib.sha256(os.fsencode(Path(path))).hexdigest()[:16]


def window_instance(path):
    return "framebridge-fbterm-" + profile_id(path)


def job_state(row):
    status = LABELS.get(row["state"], "Unverified")
    code = row["exit_code"]
    if row["state"] == "completed":
        if code is None:
            status = "Completed (exit code unverified)"
        elif code != "0":
            status = "Completed with error"
    if row.get("owner_cancel_before_exec"):
        return "Cancelled before execution"
    if row.get("owner_cancel_signal_sent"):
        return "Cancel signal sent; command ended"
    if row["state"]=="outcome_unknown":
        reservation=row.get("resource_reservation")
        if reservation=="held":return status+" (reservation held)"
        if reservation=="released_after_review":return status+" (reviewed; released)"
    if row.get("capture_status") == "partial" and row["state"]=="completed":
        return status + " (partial capture)"
    return status


def job_text(row, remote=False):
    state = row["state"]
    code = row["exit_code"]
    if state in ("not_started", "expired_before_start"):
        value = "N/A"
    elif state in ("queued", "in_flight", "running"):
        value = "-"
    elif state in ("outcome_unknown", "unverified"):
        value = "Unconfirmed"
    else:
        value = code if code is not None else "Unconfirmed"
    from .owner_job_menu import duration
    prefix=""
    status=job_state(row)
    if remote:
        actual=data.safe_text(row.get("executed_hostname"),40) if state in ("running","completed") else ""
        label=actual or data.safe_text(row.get("node_label"),40) or "Unverified"
        prefix=label+" | "
        if state=="completed" and not actual:
            status += " (host unverified)"
    return prefix+"JOB: "+row["id"]+" | STATE: "+status+" | DUR: "+duration(row)+" | EXIT: "+value


def job_colour(row):
    if row["state"] == "completed":
        return "success" if row["exit_code"] == "0" else "error" if row["exit_code"] is not None else "warning"
    if row["state"] in ("running", "in_flight"):
        return "active"
    if row["state"] in ("queued", "outcome_unknown", "unverified"):
        return "warning"
    return "neutral"


def history_text(rows, remote=False):
    return "\n".join(job_text(row,remote=remote) for row in rows) or "No recorded jobs."


def summary(result, *, include_admission=True):
    if result is None:
        return "Execution state not verified"
    c = result["counts"]
    running = c.get("running", 0) + c.get("in_flight", 0)
    recovery=result.get("recovery_health")
    recovery_label=(f" | Held: {recovery['held']} | Reviewed: {recovery['reviewed']}"
                    if isinstance(recovery,dict) else "")
    supervision = result.get("autonomy")
    autonomy_label = (" | Autonomy: " + ("attention" if supervision.get("attention") else supervision.get("state","unverified"))
                      if isinstance(supervision,dict) else "")
    admission = admission_view.label(result.get("admission")) + " | " if include_admission else ""
    return (admission + f"Active: {running} | Queued: {c.get('queued', 0)} | "
            f"Unconfirmed outcomes: {c.get('outcome_unknown', 0)} | "
            f"Completed: {c.get('completed', 0)}" + recovery_label + autonomy_label +
            (" | Other states: " + str(result["other"]) if result.get("other") else ""))


def create_window(profile, tmux, terminal_env, observe=None):
    """Create one window; test callers may inject a bounded synthetic observer."""
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("Vte", "2.91")
    from gi.repository import Gtk, Gdk, GLib, Vte, Pango
    from .viewer import SESSION

    if observe is None:
        def observe(offset):
            from . import fleet_activity
            result=data.local_jobs(profile,offset)
            result["fleet_activity"]=fleet_activity.view(profile)
            return result
    css = Gtk.CssProvider()
    css.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    window = Gtk.Window(title=TITLE)
    window.set_wmclass(window_instance(profile.path), "FrameBridgeFBTERM")
    window.set_default_size(1060, 610)
    window.get_style_context().add_class("fbterm")
    root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
    window.add(root)
    header = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
    header.set_border_width(6)
    header.get_style_context().add_class("status-header")
    root.pack_start(header, False, False, 0)
    identity = Gtk.Label(xalign=0, label=f"FrameBridge Expanded | {data.safe_text(socket.gethostname())} | {__version__} | Profile ID: {profile_id(profile.path)}")
    identity.set_ellipsize(Pango.EllipsizeMode.END)
    header.pack_start(identity, False, False, 0)
    admission_status = Gtk.Label(xalign=0, label="Admission unknown")
    admission_status.set_ellipsize(Pango.EllipsizeMode.END)
    header.pack_start(admission_status, False, False, 0)
    counts = Gtk.Label(xalign=0, label="Execution state not verified")
    counts.set_ellipsize(Pango.EllipsizeMode.END)
    header.pack_start(counts, False, False, 0)
    stamp = Gtk.Label(xalign=0, label="Read-only output | Right-click a job for actions | GPL-3.0-only | Copyleft")
    stamp.set_ellipsize(Pango.EllipsizeMode.END)
    header.pack_start(stamp, False, False, 0)
    # Fleet activity belongs to this same window, even when local history is
    # collapsed. Remote metadata is never fed to the local owner action menu.
    fleet_caption=Gtk.Label(xalign=0,label="Remote jobs: observation unavailable")
    fleet_caption.set_ellipsize(Pango.EllipsizeMode.END)
    if profile.role in ("central","node"):
        header.pack_start(fleet_caption,False,False,0)
    fleet_view=Gtk.TextView()
    fleet_view.get_style_context().add_class("history")
    fleet_view.set_editable(False);fleet_view.set_cursor_visible(False)
    fleet_view.set_monospace(True);fleet_view.set_wrap_mode(Gtk.WrapMode.NONE)
    fleet_scroll=Gtk.ScrolledWindow()
    fleet_scroll.set_policy(Gtk.PolicyType.AUTOMATIC,Gtk.PolicyType.AUTOMATIC)
    fleet_scroll.set_overlay_scrolling(False)
    fleet_scroll.set_size_request(-1,86)
    fleet_scroll.add(fleet_view)
    fleet_scroll.set_no_show_all(True)
    if profile.role in ("central","node"):
        root.pack_start(fleet_scroll,False,False,0)
    fleet_buffer=fleet_view.get_buffer()
    fleet_last=None
    def apply_fleet(value):
        nonlocal fleet_last
        if profile.role not in ("central","node"):return
        if not isinstance(value,dict) or value.get("ok") is not True or value.get("enabled") is not True:
            fleet_caption.set_text("Remote jobs: not enabled" if isinstance(value,dict) and value.get("enabled") is False else "Remote jobs: observation unavailable")
            fleet_scroll.hide();fleet_last=None;fleet_buffer.set_text("")
            return
        rows=value.get("rows",[])
        active=sum(r["state"] in ("running","in_flight","queued") for r in rows)
        suffix=" | limited" if value.get("limited") else ""
        if not value.get("local_observed"):suffix+=" | central status unverified"
        fleet_caption.set_text(f"Remote jobs: {active} active | {len(rows)} recent"+suffix)
        text=history_text(rows,remote=True) if rows else ""
        if text!=fleet_last:
            fleet_buffer.set_text(text);fleet_last=text
        if rows:
            fleet_view.show();fleet_scroll.show()
        else:fleet_scroll.hide()
    root.pack_start(Gtk.Separator(), False, False, 0)
    # The original terminal owns all available space by default.
    lower = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
    root.pack_start(lower, True, True, 0)
    root.pack_start(Gtk.Separator(), False, False, 0)
    expander = Gtk.Expander(label="Recorded jobs / history (right-click for actions)")
    expander.set_expanded(False)
    root.pack_start(expander, False, False, 0)
    history = Gtk.TextView()
    history.get_style_context().add_class("history")
    history.set_editable(False)
    history.set_cursor_visible(False)
    history.set_monospace(True)
    buffer = history.get_buffer()
    for name, colour in (("success", "#d0d0d0"), ("active", "#ededed"),
                         ("warning", "#c7b28d"), ("error", "#d79b96"), ("neutral", "#bfbfbf")):
        buffer.create_tag(name, foreground=colour, weight=Pango.Weight.NORMAL)
    history.set_wrap_mode(Gtk.WrapMode.NONE)
    history.set_left_margin(8)
    history.set_right_margin(8)
    history.set_top_margin(7)
    history.set_bottom_margin(7)
    scroll = Gtk.ScrolledWindow()
    scroll.set_overlay_scrolling(False)
    scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
    scroll.set_min_content_height(120)
    scroll.set_size_request(-1, 135)
    scroll.add(history)
    expander.add(scroll)
    terminal = Vte.Terminal()
    terminal.set_input_enabled(False)
    terminal.set_scrollback_lines(10000)
    terminal.set_font(Pango.FontDescription("Monospace 11"))
    terminal.set_scroll_on_output(False)
    terminal.set_scroll_on_keystroke(False)
    bg = Gdk.RGBA(); bg.parse("#1c1c1c")
    fg = Gdk.RGBA(); fg.parse("#d0d0d0")
    terminal.set_color_background(bg)
    terminal.set_color_foreground(fg)
    terminal.set_cursor_blink_mode(Vte.CursorBlinkMode.OFF)
    lower.pack_start(terminal, True, True, 0)
    scrollbar = Gtk.Scrollbar(orientation=Gtk.Orientation.VERTICAL,
                               adjustment=terminal.get_vadjustment())
    lower.pack_start(scrollbar, False, False, 0)
    pool = ThreadPoolExecutor(max_workers=1)
    state = {"closed": False, "pending": False, "rows": [], "offset": 0, "total": 0,
             "source": 0, "first": True, "child": None, "last_page": None}
    adjust = scroll.get_vadjustment()

    def apply(result, older=False):
        if state["closed"]:
            return False
        state["pending"] = False
        if result is None:
            apply_fleet(None)
            admission_status.set_text("Admission unknown")
            counts.set_text("Execution state not verified")
            stamp.set_text("Read-only output | Last observation unavailable | GPL-3.0-only | Copyleft")
            return False
        apply_fleet(result.get("fleet_activity"))
        admission_status.set_text(admission_view.label(result.get("admission")))
        c = result["counts"]
        active = c.get("running", 0) + c.get("in_flight", 0)
        # Retain the classic monochrome palette. Only exceptional states are
        # subtly distinguished; idle and successful work are not coloured green.
        accent = "#c7b28d" if result.get("other") or result.get("recovery_health",{}).get("held",c.get("outcome_unknown",0)) else "#ededed" if active else "#d0d0d0"
        counts.set_markup('<span foreground="' + accent + '">' +
                          GLib.markup_escape_text(summary(result, include_admission=False)) + '</span>')
        updated = datetime.fromtimestamp(result["updated"]).astimezone()
        stamp.set_text(f"Right-click a job for details | Updated {updated:%H:%M:%S %Z} | GPL-3.0-only | Copyleft")
        state["total"] = result["total"]
        position = adjust.get_value()
        if older:
            # Key-based de-duplication protects against concurrent additions.
            seen = {row["id"] for row in state["rows"]}
            state["rows"].extend(row for row in result["jobs"] if row["id"] not in seen)
            state["offset"] = result["offset"]
        else:
            # Do not replace older pages while the operator is reading them.
            if state["offset"] or position > 2:
                return False
            state["rows"] = result["jobs"]
        text = history_text(state["rows"])
        if text != state["last_page"]:
            state["redrawing"] = True
            buffer.set_text("")
            for row in state["rows"]:
                buffer.insert_with_tags_by_name(buffer.get_end_iter(), job_text(row) + "\n", job_colour(row))
            if not state["rows"]:
                buffer.set_text("No recorded jobs.")
            state["last_page"] = text
            state["redrawing"] = False
            def restore():
                adjust.set_value(min(position, max(0, adjust.get_upper() - adjust.get_page_size())))
                return False
            GLib.idle_add(restore)
        return False

    def refresh(older=False):
        if state["closed"] or state["pending"]:
            return not state["closed"]
        if older and not expander.get_expanded():
            return True
        offset = state["offset"] + data.HISTORY_PAGE if older else 0
        if older and offset >= state["total"]:
            return True
        state["pending"] = True
        future = pool.submit(observe, offset)
        def done(future):
            try:
                result = future.result()
            except Exception:
                result = None
            GLib.idle_add(apply, result, older)
        future.add_done_callback(done)
        return True

    def scroll_changed(adjustment):
        if state.get("redrawing") or not expander.get_expanded():
            return
        if (state["rows"] and adjustment.get_value() > 0
                and adjustment.get_value() + adjustment.get_page_size() >= adjustment.get_upper() - 3
                and state["offset"] + data.HISTORY_PAGE < state["total"]):
            refresh(older=True)
        elif adjustment.get_value() <= 2 and state["offset"] and not state["pending"]:
            state["offset"] = 0
            refresh()

    def close(*_):
        state["closed"] = True
        if state["source"]:
            GLib.source_remove(state["source"])
        pool.shutdown(wait=False, cancel_futures=True)
        if Gtk.main_level()>0:Gtk.main_quit()

    def spawned(term, pid, error, *_):
        if error is not None:
            if not state["closed"]:
                window.destroy()
        else:
            state["child"] = pid

    def exited(*_):
        if not state["closed"]:
            window.destroy()

    from . import owner_job_menu
    owner_job_menu.install(window,history,state,profile,Gtk,Gdk,GLib,refresh)
    window.connect("destroy", close)
    terminal.connect("child-exited", exited)
    adjust.connect("value-changed", scroll_changed)
    window.show_all()
    expander.set_expanded(False)
    state["admission_status"] = admission_status
    state["history_expander"] = expander
    state["fleet_view"] = fleet_view
    state["fleet_scroll"] = fleet_scroll
    state["fleet_caption"] = fleet_caption
    argv = [*tmux, "attach-session", "-r", "-t", "=" + SESSION]
    terminal.spawn_async(Vte.PtyFlags.DEFAULT, None, argv,
                         [key + "=" + value for key, value in terminal_env.items()],
                         GLib.SpawnFlags.SEARCH_PATH, None, None, -1, None, spawned, None)
    refresh()
    state["source"] = GLib.timeout_add_seconds(3, refresh)
    return window, terminal, history, state


def fleet_history_dialog(window, profile, Gtk, GLib):
    """Owner-initiated, bounded, read-only remote observation in a separate view."""
    d=Gtk.Dialog(title="Fleet jobs — read-only",transient_for=window,modal=True)
    d.set_default_size(930,400);d.add_button("Close",Gtk.ResponseType.CLOSE)
    content=d.get_content_area()
    controls=Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,spacing=8)
    controls.set_border_width(8)
    target=Gtk.Entry();target.set_placeholder_text("Enrolled node alias or node ID")
    button=Gtk.Button(label="Read latest jobs")
    controls.pack_start(target,True,True,0);controls.pack_start(button,False,False,0)
    content.pack_start(controls,False,False,0)
    note=Gtk.Label(xalign=0,label="Choose one enrolled remote node. No command is submitted.")
    content.pack_start(note,False,False,4)
    view=Gtk.TextView();view.set_editable(False);view.set_monospace(True)
    view.set_wrap_mode(Gtk.WrapMode.NONE)
    sc=Gtk.ScrolledWindow();sc.add(view);content.pack_start(sc,True,True,0)
    executor=ThreadPoolExecutor(max_workers=1)
    life={"closed":False,"busy":False}
    def read(*_):
        if life["closed"] or life["busy"]:return
        alias=target.get_text().strip()
        if not data.JOB_ID.fullmatch(alias) or alias=="LOCAL":
            note.set_text("Enter an enrolled remote node alias or ID.");return
        life["busy"]=True;button.set_sensitive(False);target.set_sensitive(False)
        note.set_text("Reading authenticated node history…")
        view.get_buffer().set_text("")
        f=executor.submit(data.remote_jobs,profile,alias)
        def complete():
            if life["closed"]:return False
            life["busy"]=False;button.set_sensitive(True);target.set_sensitive(True)
            try:r=f.result()
            except Exception:
                note.set_text("Node history unavailable or unverified. No jobs changed.")
                return False
            note.set_text("Node "+r["node_label"]+" | Latest "+str(len(r["jobs"]))+
                          " recorded jobs (maximum 100; no full fleet total)")
            view.get_buffer().set_text(history_text(r["jobs"],remote=True))
            return False
        f.add_done_callback(lambda _:GLib.idle_add(complete))
    button.connect("clicked",read)
    target.connect("activate",read)
    def close(*_):
        life["closed"]=True;executor.shutdown(wait=False,cancel_futures=True)
    d.connect("destroy",close)
    d.show_all();d.run();d.destroy()

def main():
    """Launched only by the existing local viewer supervisor."""
    from . import viewer
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk
    if os.getuid() == 0 or sys.argv[1:2] != ["--profile"] or len(sys.argv) != 3:
        return 2
    env = dict(os.environ)
    try:
        path, root, _, identity = viewer._profile(env)
        if str(path) != sys.argv[2]:
            return 2
        desktop = viewer.desktop_environment(env)
        if desktop is None:
            return 2
        with viewer._lock(root / "unified-viewer.lock"):
            profile = data.profile_at(path)
            if viewer._profile(env)[3] != identity or viewer._paused(root):
                return 2
            tmux = viewer._tmux(env)
            if not viewer._session(tmux, env) or not viewer._worker_present(root, tmux, env):
                return 2
            ready, _ = Gtk.init_check([])
            if not ready:
                return 2
            # Explicit socket/session; no shell and no editable terminal.
            # Set the embedded presentation before VTE attaches. Prevent the
            # transient second tmux header when the supervisor starts the window.
            viewer.configure_header(root, viewer.SESSION, env, tmux, embedded=True)
            create_window(profile, tmux, desktop)
            Gtk.main()
        return 0
    except Exception:
        # A UI failure must never stop or replay an execution job.
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
