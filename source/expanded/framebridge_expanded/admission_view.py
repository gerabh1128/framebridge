"""Bounded, read-only admission for the managed local EXEC queue."""
from contextlib import closing
from datetime import datetime, timezone
import math
import sqlite3
import time

FEATURE = "admission-status-v1"
MAX_AGE_SECONDS = 15
REASON = "package_maintenance"


def unknown():
    return {"state": "unknown", "changed_at": None, "reason": None}


def clean(value):
    """Validate the exact non-secret wire schema; never coerce values."""
    if type(value) is not dict or set(value) != {"state", "changed_at", "reason"}:
        return None
    state, moment, reason = (value[k] for k in ("state", "changed_at", "reason"))
    if type(state) is not str or state not in {"open", "paused", "unknown"}:
        return None
    if moment is not None and (type(moment) not in (int, float) or not 0 < moment < 4102444800
                               or not math.isfinite(moment)):
        return None
    if state == "paused":
        if moment is None or reason != REASON:
            return None
    elif reason is not None or (state == "unknown" and moment is not None):
        return None
    return {"state": state, "changed_at": moment, "reason": reason}


def from_gate(gate):
    if gate is None:
        return {"state": "open", "changed_at": None, "reason": None}
    paused, stamp = gate
    if type(paused) is not int or paused not in (0, 1):
        return unknown()
    return clean({"state": "paused" if paused else "open", "changed_at": stamp,
                  "reason": REASON if paused else None}) or unknown()


def query(db):
    try:
        return from_gate(db.execute(
            "SELECT paused,changed_at FROM owner_update_gate WHERE singleton=1").fetchone())
    except sqlite3.Error:
        return unknown()


def read_local(state):
    from . import activity_data as data
    try:
        path = data._database(data.profile_at(state))
        with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True, timeout=.1)) as db:
            db.execute("PRAGMA query_only=ON")
            return query(db)
    except (OSError, ValueError, RuntimeError, sqlite3.Error):
        return unknown()


def fresh(sample, *, now=None):
    if sample is None:
        return unknown()
    observed, value = sample
    elapsed = (time.monotonic() if now is None else now)-observed
    if not 0 <= elapsed < MAX_AGE_SECONDS:
        return unknown()
    return clean(value) or unknown()


def label(value):
    v = clean(value) or unknown()
    if v["state"] == "paused":
        stamp = datetime.fromtimestamp(v["changed_at"], timezone.utc)
        return "Admission paused · package maintenance · since " + stamp.strftime("%Y-%m-%d %H:%M UTC")
    return "Admission open" if v["state"] == "open" else "Admission unknown"
