"""Independent, owner-enabled supervision. Never stop live services or replay jobs."""
from __future__ import annotations
import argparse
from contextlib import closing
import hashlib
import json
import math
import os
import pwd
from pathlib import Path
import re
import socket
import sqlite3
import stat
import struct
import sys
import time
import uuid

from . import activity_data as data, autostart, runtime, jobs
from . import package_maintenance, connection_background, tty_cleanup, console

SCHEMA = 1
INTERVAL = 30
STALE_AFTER = 100
COOLDOWN = 600
WINDOW = 3600
MAX_ATTEMPTS = 2
MAX_NODES = 100
FAILURES = frozenset(("exit-code", "signal", "core-dump", "timeout", "watchdog"))
ISSUE = re.compile(r"[A-Z][A-Z0-9_]{0,79}(?::[a-f0-9-]{36})?\Z")

def need(value, code):
    if not value:
        raise RuntimeError(code)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def read_json(path):
    return json.loads(autostart._read(path, maximum=131072))

def optional_json(path):
    try:
        return read_json(path)
    except FileNotFoundError:
        return None

def profile_for(state):
    need(os.getuid() != 0, "AUTONOMY_LOCAL_OWNER_REQUIRED")
    return data.profile_at(Path(state))

def directory_for(profile, create=False):
    path = profile.path / "autonomy-v1"
    if create:
        path.mkdir(mode=0o700, exist_ok=True)
    if path.exists() or path.is_symlink():
        st = path.lstat()
        need(stat.S_ISDIR(st.st_mode) and st.st_uid == os.getuid()
             and not st.st_mode & 0o077, "AUTONOMY_DIRECTORY_UNSAFE")
    return path

def managed_unit(profile):
    path = profile.path / "autostart"
    need(path.is_dir() and not path.is_symlink(), "AUTONOMY_MANAGED_PROFILE_REQUIRED")
    _, directory, unit = autostart._paths(profile.path)
    record = autostart._manifest(directory)
    need(record and record.get("unit") == unit.name
         and digest(autostart._read(unit)) == record.get("unit_sha256"),
         "AUTONOMY_UNIT_IDENTITY_UNVERIFIED")
    return directory, unit

def properties(unit):
    keys = ("LoadState", "FragmentPath", "DropInPaths", "ActiveState", "SubState",
            "Result", "MainPID", "ControlPID", "Job", "UnitFileState", "ControlGroup", "NeedDaemonReload")
    r = autostart._systemctl("show", unit.name, "--property=" + ",".join(keys), check=False)
    need(r.returncode == 0 and len(r.stdout) <= 16384, "AUTONOMY_SYSTEMD_UNAVAILABLE")
    value = dict(line.split("=", 1) for line in r.stdout.decode().splitlines() if "=" in line)
    need(set(keys) <= value.keys(), "AUTONOMY_SYSTEMD_INCOMPLETE")
    need(value["LoadState"] == "loaded" and value["FragmentPath"] == str(unit)
         and value["DropInPaths"] == "" and value["NeedDaemonReload"] == "no", "AUTONOMY_UNIT_OVERRIDE_UNVERIFIED")
    return value

def unit_paths(profile):
    stem = "framebridge-autonomy-" + digest(str(profile.path).encode())[:16]
    base = Path(pwd.getpwuid(os.getuid()).pw_dir) / ".config/systemd/user"
    return base / (stem + ".service"), base / (stem + ".timer")

def unit_payloads(profile):
    service, _ = unit_paths(profile)
    module_root = Path(__file__).resolve().parents[1]
    q = autostart._quote
    command = ["/usr/bin/python3", "-B", "-m", "framebridge_expanded.autonomy",
               "tick", "--state", str(profile.path), "--node-id", profile.node_id]
    s = "\n".join([
        "# FrameBridge autonomy v1", "[Unit]", "Description=FrameBridge independent health sample",
        "ConditionPathExists=" + q(module_root / "framebridge_expanded/autonomy.py"),
        "", "[Service]", "Type=oneshot", "UMask=0077", "LimitCORE=0",
        "Environment=" + q("PYTHONPATH=" + str(module_root)),
        "ExecStart=" + " ".join(q(x, command=True) for x in command),
        "TimeoutStartSec=50", "StandardInput=null", "StandardOutput=journal",
        "StandardError=journal", ""])
    t = "\n".join([
        "# FrameBridge autonomy v1", "[Unit]", "Description=FrameBridge independent health timer",
        "", "[Timer]", "OnBootSec=45s", "OnUnitInactiveSec=30s", "AccuracySec=2s",
        "Unit=" + service.name, "", "[Install]", "WantedBy=timers.target", ""])
    return (s.encode(), t.encode())

def policy_for(profile):
    directory = directory_for(profile)
    value = optional_json(directory / "policy.json")
    if value is None:
        return None
    need(type(value) is dict and set(value) == {"schema", "node_id", "enabled", "service_hash", "timer_hash"}
         and value["schema"] == SCHEMA and value["node_id"] == profile.node_id
         and type(value["enabled"]) is bool
         and all(isinstance(value[k], str) and re.fullmatch(r"[a-f0-9]{64}", value[k])
                 for k in ("service_hash", "timer_hash")), "AUTONOMY_POLICY_INVALID")
    for unit, key in zip(unit_paths(profile), ("service_hash", "timer_hash")):
        need(digest(autostart._read(unit)) == value[key], "AUTONOMY_UNIT_CHANGED")
    return value

def configure(state, enabled):
    profile = profile_for(state)
    need(type(enabled) is bool, "AUTONOMY_POLICY_INVALID")
    need(Path.home() == Path(pwd.getpwuid(os.getuid()).pw_dir), "AUTONOMY_REAL_OWNER_HOME_REQUIRED")
    def action(_):
        data.check_profile(profile)
        managed_unit(profile)
        previous = policy_for(profile)
        if not enabled and previous is None:
            return {"ok": True, "enabled": False, "configured": False}
        service, timer = unit_paths(profile)
        if previous is None:
            payloads = unit_payloads(profile)
            autostart._check_unit_directory(service)
            need(not any(p.exists() or p.is_symlink() for p in (service, timer)),
                 "AUTONOMY_UNIT_ALREADY_EXISTS")
            directory = directory_for(profile, create=True)
            # Interrupted setup does not grant authority: policy is initially disabled.
            for path, content in zip((service, timer), payloads):
                autostart._write(path, content)
            previous = {"schema": SCHEMA, "node_id": profile.node_id, "enabled": False,
                        "service_hash": digest(payloads[0]), "timer_hash": digest(payloads[1])}
            autostart._json(directory / "policy.json", previous)
        directory = directory_for(profile)
        record = dict(previous, enabled=enabled)
        autostart._json(directory / "policy.json", record, replace=True)
        try:
            autostart._systemctl("daemon-reload")
            autostart._systemctl("enable" if enabled else "disable", "--now", timer.name)
        except BaseException:
            autostart._json(directory / "policy.json", dict(record, enabled=False), replace=True)
            raise
        return {"ok": True, "configured": True, "enabled": enabled,
                "scope": "owner-managed-profile", "starts_failed_quiescent_service_only": True}
    with package_maintenance.runtime_guard():
        return autostart._configuration_action(profile.path, action)

def count(value):
    return type(value) is int and 0 <= value <= 10**9

def valid_health(h):
    return (type(h) is dict and set(h) == {"paused", "queued", "running", "held", "reviewed", "unknown", "other"}
            and type(h["paused"]) is bool and all(count(h[k]) for k in h if k != "paused")
            and h["held"] + h["reviewed"] == h["unknown"])

def queue_sample(profile):
    db = data._database(profile)
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True, timeout=.5)) as c:
        c.execute("PRAGMA query_only=ON")
        c.execute("BEGIN")
        value = jobs.health_snapshot(c, db.parent.parent)
        c.rollback()
    return value

def adapter_probe(profile, observed):
    """Health-only protocol roundtrip, with peer PID and UID binding."""
    workers = [r for r in observed.get("processes", []) if isinstance(r, dict)
               and r.get("role") == "adapter" and r.get("alive") is True]
    need(len(workers) == 1 and type(workers[0].get("pid")) is int, "ADAPTER_IDENTITY_UNVERIFIED")
    worker = workers[0]
    env = runtime.environment(profile.path)
    path = Path(env["FRAMEBRIDGE_TOOL_ROOT"]) / "adapter.sock"
    for parent in (path.parent, path.parent.parent):
        st = parent.lstat()
        need(stat.S_ISDIR(st.st_mode) and st.st_uid == os.getuid() and not st.st_mode & 0o077,
             "ADAPTER_DIRECTORY_UNSAFE")
    st = path.lstat()
    need(stat.S_ISSOCK(st.st_mode) and st.st_uid == os.getuid() and stat.S_IMODE(st.st_mode) == 0o600,
         "ADAPTER_SOCKET_UNSAFE")
    ident = "autonomy-" + uuid.uuid4().hex
    payload = {"version": 1, "authorized": True, "mode": "EXEC",
               "job_id": ident, "request_type": jobs.WIRE_TYPE, "job_action": "health",
               "script": jobs.WIRE_SCRIPT, "sha256": digest(jobs.WIRE_SCRIPT.encode()),
               "timeout_s": 2, "include_stdout": False}
    deadline = time.monotonic() + 3
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
        def bounded():
            left = deadline - time.monotonic()
            need(left > 0, "ADAPTER_HEALTH_DEADLINE")
            sock.settimeout(left)
        bounded()
        sock.connect(str(path))
        pid, uid, _ = struct.unpack("3i", sock.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i")))
        need(pid == worker["pid"] and uid == os.getuid() and runtime._alive(worker), "ADAPTER_PEER_MISMATCH")
        bounded()
        sock.sendall((json.dumps(payload) + "\n").encode())
        sock.shutdown(socket.SHUT_WR)
        raw = bytearray()
        while True:
            bounded()
            b = sock.recv(4096)
            if not b:
                break
            raw.extend(b)
            need(len(raw) <= 32768, "ADAPTER_HEALTH_OVERSIZE")
    response = json.loads(raw)
    need(type(response) is dict and response.get("ok") is True and response.get("job_protocol") == 2
         and response.get("job_action") == "health" and response.get("probe_id") == ident,
         "ADAPTER_HEALTH_UNVERIFIED")
    health = response.get("health")
    need(valid_health(health), "ADAPTER_HEALTH_INVALID")
    return health

def fleet_sample(profile):
    from . import broker
    broker.configure(state_dir=profile.path)
    nodes = broker.list_confirmed_nodes()
    need(type(nodes) is list and len(nodes) <= MAX_NODES, "FLEET_INVENTORY_LIMIT")
    rows, seen = [], set()
    for item in nodes:
        ident = data.canonical_id(item.get("node_id"))
        alias = item.get("alias")
        need(ident and ident != profile.node_id and ident not in seen
             and isinstance(alias, str) and data.JOB_ID.fullmatch(alias), "FLEET_IDENTITY_INVALID")
        seen.add(ident)
        fresh = item.get("heartbeat_fresh") is True and item.get("ready") is True
        age = item.get("last_seen_age_seconds")
        age = round(age, 1) if type(age) in (int, float) and math.isfinite(age) and 0 <= age <= 10**9 else None
        rows.append({"node_id": ident, "alias": alias, "contact": "fresh" if fresh else "unverified",
                     "activity": ("busy" if item.get("busy") is True else "idle") if fresh else "unverified",
                     "age_seconds": age})
    return sorted(rows, key=lambda row: row["node_id"])

def remote_queue_probe(node_id):
    """Authenticated read-only health envelope, without job script or output."""
    from . import broker
    ident = "autonomy-" + uuid.uuid4().hex
    payload = {"version":1, "authorized":True, "mode":"EXEC",
               "job_id":ident, "request_type":jobs.WIRE_TYPE, "job_action":"health",
               "script":jobs.WIRE_SCRIPT, "sha256":digest(jobs.WIRE_SCRIPT.encode()),
               "timeout_s":2, "include_stdout":False}
    result = broker.request(node_id, "admin.exec", payload, timeout_s=2)
    need(type(result) is dict and result.get("node_id") == node_id, "REMOTE_HEALTH_NODE_MISMATCH")
    if result.get("ok") is False and result.get("error") == "INVALID_JOB_ACTION":
        return {"state":"unsupported", "health":None, "sampled_at":time.time()}
    need(result.get("ok") is True and result.get("job_protocol") == 2
         and result.get("job_action") == "health" and result.get("probe_id") == ident
         and valid_health(result.get("health")), "REMOTE_HEALTH_UNVERIFIED")
    return {"state":"verified", "health":result["health"], "sampled_at":time.time()}

def fleet_queue_samples(rows, previous):
    """Carry recent results by exact identity; probe at most one fresh node."""
    now = time.time()
    previous = previous if isinstance(previous,dict) else {}
    old = {r.get("node_id"):r for r in (previous.get("fleet") or []) if isinstance(r,dict)}
    cursor = previous.get("remote_cursor")
    for row in rows:
        cached = old.get(row["node_id"], {})
        value = cached.get("job_health")
        if (isinstance(value,dict) and value.get("state") in ("verified","unsupported","unverified")
                and type(value.get("sampled_at")) in (int,float)
                and 0 <= now-value["sampled_at"] <= 300
                and (value["state"] != "verified" or valid_health(value.get("health")))
                and row["contact"] == "fresh"):
            row["job_health"] = dict(value)
        else:
            row["job_health"] = {"state":"unverified","health":None,"sampled_at":None}
    eligible = [r for r in rows if r["contact"] == "fresh"]
    if not eligible:
        return None
    ordered = sorted(eligible,key=lambda r:r["node_id"])
    selected = next((r for r in ordered if not isinstance(cursor,str) or r["node_id"] > cursor),ordered[0])
    try:
        selected["job_health"] = remote_queue_probe(selected["node_id"])
    except Exception:
        selected["job_health"] = {"state":"unverified","health":None,"sampled_at":time.time()}
    return selected["node_id"]

def process_records_gone(profile):
    for name in ("manager.json", "manager-children.json", "worker.json"):
        record = read_json(profile.path / name)
        items = [record] if name == "manager.json" else record.get("processes")
        need(type(items) is list and 0 < len(items) <= 32, "RUNTIME_PROCESS_EVIDENCE_MISSING")
        for item in items:
            need(type(item) is dict and type(item.get("pid")) is int and item["pid"] > 0
                 and item.get("uid") == os.getuid() and type(item.get("birth")) is str
                 and item["birth"].isdigit(), "RUNTIME_PROCESS_EVIDENCE_INVALID")
            need(tty_cleanup._gone(item["pid"], item["birth"], item["uid"]), "RUNTIME_PROCESS_REMAINS")

def empty_control_group(value):
    group = value["ControlGroup"]
    if not group:
        return True
    need(group.startswith("/") and ".." not in Path(group).parts, "UNIT_CGROUP_INVALID")
    directory = Path("/sys/fs/cgroup") / group.lstrip("/")
    try:
        events = (directory / "cgroup.events").read_text()
    except FileNotFoundError:
        return not directory.exists()
    return "populated 0" in events.splitlines()

def recoverable(profile, directory, value, observed, health):
    """No restart, no forced cleanup. Start only a failed and quiet owned unit."""
    if not (value["ActiveState"] == "failed" and value["Result"] in FAILURES
            and value["MainPID"] == value["ControlPID"] == "0" and not value["Job"]
            and value["UnitFileState"] == "enabled"):
        return False
    if autostart.manual_stop_requested(profile.path) or autostart.boot_requested(profile.path) is False:
        return False
    if profile.role == "node" and autostart._node_failure_gate(directory):
        return False
    if not (observed.get("ok") is True and observed.get("node_id") == profile.node_id
            and observed.get("running") is False
            and observed.get("ready") is False and all(r.get("alive") is False for r in observed.get("processes", []))
            and valid_health(health) and not health["paused"]
            and not any(health[k] for k in ("queued", "running", "held", "other"))):
        return False
    need(empty_control_group(value), "UNIT_CGROUP_NOT_EMPTY")
    process_records_gone(profile)
    tty_cleanup.require_prior_cleanup(profile.path)
    conn = connection_background.status(profile.path)
    need(conn.get("ok") is True and conn.get("alive") is False, "CONNECTION_STILL_ACTIVE")
    pane = console.status(profile.path)
    need(pane.get("ok") is True and pane.get("exists") is False, "CONSOLE_NOT_QUIESCENT")
    return True

def observe(profile, previous=None):
    result = {"node_id": profile.node_id, "label": profile.name, "role": profile.role,
              "hostname": socket.gethostname(), "observed_at": time.time(),
              "service": "unverified", "runtime": "unverified", "adapter": "unverified",
              "connection": "unverified", "queue": None, "fleet": None,
              "eligible": False, "issues": []}
    issues = result["issues"]
    try:
        directory, unit = managed_unit(profile)
        unit_state = properties(unit)
        result["service"] = unit_state["ActiveState"] if unit_state["ActiveState"] in (
            "active", "failed", "inactive", "activating", "deactivating", "reloading") else "unverified"
        manual = autostart.manual_stop_requested(profile.path)
        result["manual_stop"] = manual
        if manual or autostart.boot_requested(profile.path) is False or unit_state["UnitFileState"] != "enabled":
            result["intent"] = "paused"
            return result
        result["intent"] = "managed"
        r = runtime.status(profile.path)
        need(r.get("ok") is True and r.get("node_id") == profile.node_id, "RUNTIME_BINDING_UNVERIFIED")
        result["runtime"] = "ready" if r.get("ready") is True and r.get("running") is True else (
            "stopped" if r.get("running") is False else "not_ready")
        try:
            health = queue_sample(profile)
            need(valid_health(health), "QUEUE_HEALTH_INVALID")
            result["queue"] = health
        except Exception:
            health = None
            issues.append("QUEUE_UNVERIFIED")
        if health and health["paused"]:
            result["intent"] = "maintenance"
            return result
        if health and health["held"]:
            issues.append("UNKNOWN_RESERVATION_HELD")
        if health and health["other"]:
            issues.append("QUEUE_STATE_UNVERIFIED")
        if result["runtime"] == "ready":
            try:
                live = adapter_probe(profile, r)
                result["adapter"] = "verified"
                result["queue"] = live
                if live["paused"]:
                    result["intent"] = "maintenance"
                    return result
                if live["held"]: issues.append("UNKNOWN_RESERVATION_HELD")
                if live["other"]: issues.append("QUEUE_STATE_UNVERIFIED")
            except Exception:
                issues.append("ADAPTER_UNVERIFIED")
        elif result["service"] not in ("activating", "deactivating", "reloading"):
            issues.append("RUNTIME_NOT_READY")
        if profile.role == "node":
            fresh = (r.get("node_connection") or {}).get("broker_acceptance_fresh") is True
            result["connection"] = "fresh" if fresh else "unverified"
            if not fresh: issues.append("BROKER_CONTACT_UNVERIFIED")
        else:
            conn = connection_background.status(profile.path)
            if not autostart.connection_requested(profile.path):
                result["connection"] = "paused"
                if conn.get("alive"): issues.append("CONNECTION_INTENT_MISMATCH")
            else:
                fresh = conn.get("alive") is True and conn.get("verified") is True
                result["connection"] = "fresh" if fresh else "unverified"
                if not fresh: issues.append("CONNECTION_UNVERIFIED")
        if profile.role == "central":
            try:
                result["fleet"] = fleet_sample(profile)
                result["remote_cursor"] = fleet_queue_samples(result["fleet"], previous)
                for row in result["fleet"]:
                    if row["contact"] != "fresh":
                        issues.append("NODE_CONTACT_UNVERIFIED:" + row["node_id"])
                    job_health = row["job_health"]
                    if job_health.get("state") == "verified" and job_health["health"]["held"]:
                        issues.append("NODE_RESERVATION_HELD:" + row["node_id"])
            except Exception:
                issues.append("FLEET_INVENTORY_UNVERIFIED")
        if result["service"] == "failed":
            issues.append("MANAGED_SERVICE_FAILED")
            try:
                result["eligible"] = recoverable(profile, directory, unit_state, r, health)
            except Exception:
                result["eligible"] = False
            if not result["eligible"]: issues.append("AUTO_START_SAFETY_UNVERIFIED")
        elif result["service"] == "inactive":
            issues.append("MANAGED_SERVICE_INACTIVE")
    except Exception:
        issues.append("PROFILE_OBSERVATION_UNVERIFIED")
    result["issues"] = sorted(set(issues))
    return result

def initial_record(profile):
    return {"schema": SCHEMA, "node_id": profile.node_id, "attempts": [],
            "pending": None, "streak": 0, "incidents": {}, "snapshot": None,
            "last_recovery": None, "updated_at": None}

def record_for(profile):
    r = optional_json(directory_for(profile) / "state.json")
    if r is None:
        return initial_record(profile)
    need(type(r) is dict and set(r) == set(initial_record(profile))
         and r["schema"] == SCHEMA and r["node_id"] == profile.node_id
         and type(r["attempts"]) is list and len(r["attempts"]) <= MAX_ATTEMPTS
         and all(type(x) in (int, float) and math.isfinite(x) and x >= 0 for x in r["attempts"])
         and type(r["streak"]) is int and 0 <= r["streak"] <= 2
         and type(r["incidents"]) is dict and len(r["incidents"]) <= 2*MAX_NODES + 20,
         "AUTONOMY_STATE_INVALID")
    return r

def evaluate(record, sample, now):
    """Deterministic decision; no OS effects. Persist before requesting a start."""
    need(type(now) in (int, float) and math.isfinite(now) and now >= 0, "CLOCK_INVALID")
    previous = record["updated_at"]
    need(previous is None or (type(previous) in (int, float) and math.isfinite(previous) and previous <= now),
         "CLOCK_REGRESSED")
    need(all(x <= now for x in record["attempts"]), "CLOCK_REGRESSED")
    if previous is not None and now - previous < INTERVAL/2:
        return False, []
    if previous is None or now - previous > STALE_AFTER:
        record["streak"] = 0
    record["attempts"] = [x for x in record["attempts"] if now - x < WINDOW]
    record["updated_at"] = now
    record["snapshot"] = sample
    issues = set(sample["issues"])
    need(all(ISSUE.fullmatch(x) for x in issues) and len(issues) <= 2*MAX_NODES + 18, "INCIDENT_SET_INVALID")
    pending = record["pending"]
    if pending is not None:
        need(type(pending) in (int, float) and math.isfinite(pending) and pending <= now, "RECOVERY_PENDING_INVALID")
        if sample.get("runtime") == "ready" and sample.get("adapter") == "verified":
            record["last_recovery"] = {"state": "verified", "requested_at": pending, "observed_at": now}
            record["pending"] = None
        elif now - pending >= 90:
            record["last_recovery"] = {"state": "not_verified", "requested_at": pending, "observed_at": now}
            record["pending"] = None
    if (record["last_recovery"] or {}).get("state") == "not_verified":
        if sample.get("runtime") == "ready" and sample.get("adapter") == "verified":
            record["last_recovery"]["state"] = "later_verified"
        else:
            issues.add("AUTO_START_NOT_VERIFIED")
    eligible = sample.get("eligible") is True and sample.get("intent") == "managed"
    record["streak"] = min(record["streak"] + 1, 2) if eligible else 0
    budget = len(record["attempts"]) < MAX_ATTEMPTS and (
        not record["attempts"] or now - record["attempts"][-1] >= COOLDOWN)
    if eligible and not budget: issues.add("AUTO_START_BUDGET_EXHAUSTED")
    incidents, escalated = {}, []
    for code in sorted(issues):
        old = record["incidents"].get(code)
        samples = min(old.get("samples", 0) + 1, 10**9) if isinstance(old, dict) else 1
        first = old.get("first_seen", now) if isinstance(old, dict) else now
        already = isinstance(old, dict) and old.get("escalated") is True
        incidents[code] = {"first_seen": first, "last_seen": now, "samples": samples,
                           "escalated": bool(already or samples >= 2)}
        if samples >= 2 and not already: escalated.append(code)
    record["incidents"] = incidents
    return eligible and record["streak"] >= 2 and budget and record["pending"] is None, escalated

def notify_owner(number):
    """Optional local desktop notification; no remote delivery or raw data."""
    if not number or not Path("/usr/bin/notify-send").is_file() or not Path("/usr/bin/gdbus").is_file():
        return False
    try:
        import subprocess
        home = pwd.getpwuid(os.getuid()).pw_dir
        root = Path("/run/user") / str(os.getuid())
        for path, expected in ((root, stat.S_ISDIR), (root / "bus", stat.S_ISSOCK)):
            info = path.lstat()
            if not expected(info.st_mode) or info.st_uid != os.getuid():
                return False
        env = {"PATH":"/usr/bin:/bin","HOME":home,"XDG_RUNTIME_DIR":str(root),
               "DBUS_SESSION_BUS_ADDRESS":"unix:path="+str(root/"bus"),"LC_ALL":"C.UTF-8"}
        r = subprocess.run(["/usr/bin/gdbus","call","--session","--dest","org.freedesktop.DBus",
            "--object-path","/org/freedesktop/DBus","--method","org.freedesktop.DBus.NameHasOwner",
            "org.freedesktop.Notifications"], env=env, capture_output=True, timeout=2)
        if r.returncode or r.stdout.strip() != b"(true,)":
            return False
        r = subprocess.run(["/usr/bin/notify-send","--app-name=FrameBridge",
            "FrameBridge: autonomy needs attention",
            str(number)+" persistent incident(s). Inspect fb autonomy status."],
            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3)
        return r.returncode == 0
    except Exception:
        return False

def persist_record(directory, record):
    """Persist the attempt budget before an autonomous start is requested."""
    autostart._json(directory / "state.json", record, replace=True)
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def tick(state, node_id):
    profile = profile_for(state)
    need(profile.node_id == node_id, "AUTONOMY_PROFILE_CHANGED")
    directory = directory_for(profile)
    policy = policy_for(profile)
    if not policy or not policy["enabled"]:
        return {"ok": True, "state": "disabled"}
    def action(_):
        data.check_profile(profile)
        policy = policy_for(profile)
        if not policy or not policy["enabled"]:
            return {"ok": True, "state": "disabled"}
        record = record_for(profile)
        now = time.time()
        request, escalated = evaluate(record, sample, now)
        if request:
            directory_, unit = managed_unit(profile)
            value = properties(unit)
            local = runtime.status(profile.path)
            health = queue_sample(profile)
            if not recoverable(profile, directory_, value, local, health):
                record["streak"] = 0
                record["snapshot"]["eligible"] = False
                record["snapshot"]["issues"].append("AUTO_START_RECHECK_REFUSED")
                persist_record(directory, record)
                return {"ok":False,"state":"recheck_refused","start_requested":False}
            record["attempts"].append(now)
            record["pending"] = now
            record["last_recovery"] = {"state": "requested", "requested_at": now}
            persist_record(directory, record)
            try:
                autostart._systemctl("start", "--no-block", "--job-mode=fail", unit.name)
            except Exception:
                record["last_recovery"] = {"state": "request_unconfirmed", "requested_at": now}
        persist_record(directory, record)
        for code in escalated:
            print(json.dumps({"event": "AUTONOMY_OWNER_ATTENTION", "node_id": profile.node_id,
                              "issue": code, "observed_at": now}), flush=True)
        return {"ok": True, "state": "sampled", "start_requested": bool(request), "escalations": len(escalated)}
    try:
        with package_maintenance.runtime_guard():
            # Sampling may include bounded broker I/O; do not hold the owner
            # lifecycle lock during observation or desktop notification.
            sample = observe(profile, record_for(profile)["snapshot"])
            outcome = autostart._configuration_action(profile.path, action)
        if outcome.get("escalations"):
            notify_owner(outcome["escalations"])
        return outcome
    except package_maintenance.MaintenanceError:
        return {"ok": True, "state": "package_maintenance_paused"}
    except Exception:
        print(json.dumps({"event": "AUTONOMY_SAMPLE_UNVERIFIED"}), flush=True)
        return {"ok": False, "state": "sample_unverified"}

def status(state):
    profile = profile_for(state)
    policy = policy_for(profile)
    if not policy or not policy["enabled"]:
        return {"ok": True, "enabled": False, "state": "disabled"}
    r = record_for(profile)
    stamp = r["updated_at"]
    fresh = type(stamp) in (int, float) and math.isfinite(stamp) and 0 <= time.time() - stamp <= STALE_AFTER
    return {"ok": True, "enabled": True, "state": "fresh" if fresh else "stale",
            "updated_at": stamp, "snapshot": r["snapshot"], "incidents": r["incidents"],
            "last_recovery": r["last_recovery"], "pending": r["pending"],
            "attempt_count_last_hour": sum(0 <= time.time() - x < WINDOW for x in r["attempts"])}

def ui_status(profile):
    try:
        r = status(profile.path)
        if not r["enabled"]:
            return None
        return {"state": r["state"], "attention": sum(x.get("escalated") is True for x in r["incidents"].values())}
    except Exception:
        return {"state": "unverified", "attention": 0}

def main():
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=("tick",))
    p.add_argument("--state", required=True)
    p.add_argument("--node-id", required=True)
    a = p.parse_args()
    try:
        r = tick(a.state, a.node_id)
    except Exception:
        print(json.dumps({"event":"AUTONOMY_SAMPLE_UNVERIFIED"}),flush=True)
        return 1
    return 0 if r.get("ok") is True else 1

if __name__ == "__main__":
    bundled = autostart._bundled_python()
    if Path(__file__).resolve().is_relative_to(package_maintenance.PREFIX) and bundled.is_file() and Path(sys.executable).resolve() != bundled.resolve():
        os.execv(str(bundled), [str(bundled), "-B", "-m", "framebridge_expanded.autonomy", *sys.argv[1:]])
    raise SystemExit(main())
