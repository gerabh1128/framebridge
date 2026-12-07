"""Local, owner-only coordination for planned central package maintenance."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import stat
import sqlite3

from . import broker, broker_drain
from .broker_window import Gate

def controlled_profile(path):
    profile = path.resolve(strict=True)
    config = profile / "config.json"
    for path, expected in ((profile, stat.S_ISDIR), (config, stat.S_ISREG)):
        info = path.lstat()
        if not expected(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o022:
            raise RuntimeError("MAINTENANCE_REQUIRES_PROFILE_OWNER")
    if broker._config(profile).get("role") != "central":
        raise RuntimeError("MAINTENANCE_REQUIRES_CENTRAL_PROFILE")
    return profile

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-dir", type=Path, required=True)
    parser.add_argument("action", choices=("status", "pause", "poll", "resume"))
    parser.add_argument("--epoch")
    args = parser.parse_args(argv)
    if (args.action == "resume") != bool(args.epoch):
        parser.error("--epoch is required only for explicit resume")
    try:
        profile = controlled_profile(args.state_dir)
        path = profile / "broker-maintenance"
        if args.action != "pause" and not (path / "initialized").is_file():
            raise RuntimeError("MAINTENANCE_LEDGER_NOT_INITIALIZED")
        gate = Gate.for_profile(profile)
        if args.action == "pause":
            gate.pause()
        elif args.action == "poll":
            broker_drain.observe(profile, gate)
        elif args.action == "resume" and not gate.resume(args.epoch):
            raise RuntimeError("MAINTENANCE_RESUME_REFUSED")
        with closing(gate.open_db()) as db:
            db.execute("BEGIN")
            epoch = gate._window(db)
            pending = db.execute("SELECT count(*) FROM broker_work").fetchone()[0]
        print(json.dumps({"ok":True,"state":"paused" if epoch else "open","epoch":epoch,"pending":pending}))
        return 0
    except (RuntimeError, OSError, ValueError, sqlite3.Error):
        print(json.dumps({"ok":False,"error":"BROKER_MAINTENANCE_REFUSED_OR_UNAVAILABLE"}))
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
