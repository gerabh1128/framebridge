"""Broker-side admission and accounting for the offline maintenance pilot."""
import json
from contextlib import closing
import fcntl
import hashlib
import math
from pathlib import Path
import sqlite3

from framebridge_expanded import jobs, package_maintenance
import os
import stat
import uuid

PAUSED = "BROKER_MAINTENANCE"
UNAVAILABLE = "BROKER_MAINTENANCE_STATE_UNAVAILABLE"
TABLE = """CREATE TABLE broker_work(
    rid TEXT PRIMARY KEY, origin TEXT NOT NULL, node TEXT NOT NULL, kind TEXT NOT NULL,
    subject TEXT NOT NULL, digest TEXT NOT NULL)"""

def classify(item):
    p = item.get("payload", {})
    operation = item.get("operation")
    if not operation:
        return "read",item["capability"],""
    kind = "cua" if operation=="admin.cua" else "exec"
    if operation=="admin.exec" and p.get("request_type")==jobs.WIRE_TYPE and p.get("script")==jobs.WIRE_SCRIPT and p.get("sha256")==hashlib.sha256(jobs.WIRE_SCRIPT.encode()).hexdigest():
        action = p.get("job_action")
        if action=="submit":
            return "submit",p.get("subject_job_id",""),p.get("job_sha256","")
        if action=="status" and not any(k in p for k in ("job_script","job_sha256","cua")):
            return "status",p.get("subject_job_id",""),""
        if action in ("list","health","feedback_ack","feedback_list"):
            return "control",p.get("subject_job_id",""),""
        return "unrecognized",p.get("subject_job_id",""),""
    return kind,p.get("job_id",""),p.get("sha256","")

def verified_end(result):
    stamp=result.get("finished_at")
    code=result.get("exit_code")
    return (result.get("execution_state")=="completed" and type(stamp) is not bool
            and type(stamp) in (int,float) and 0<stamp<4102444800
            and type(code) in (int,str)
            and str(code).isascii() and str(code).isdigit())

class Gate:
    def __init__(self,database,entry):
        self.database=Path(database)
        self.entry=Path(entry)

    def open_db(self):
        return sqlite3.connect(self.database.as_uri()+"?mode=rw",uri=True,timeout=3)

    @classmethod
    def for_profile(cls,profile):
        directory=Path(profile)/"broker-maintenance"
        directory.mkdir(mode=0o700,exist_ok=True)
        info=directory.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode&0o077:
            raise RuntimeError("BROKER_MAINTENANCE_PRIVATE_DIRECTORY_REQUIRED")
        gate=cls(directory/"work.sqlite",directory/"entry")
        # All initialization is serialized. Once established, a missing component is an error.
        with (directory/"init.lock").open("a") as init_lock:
            fcntl.flock(init_lock,fcntl.LOCK_EX)
            marker=directory/"initialized"
            if marker.exists():
                if not gate.entry.is_file() or not gate.database.is_file():
                    raise RuntimeError("BROKER_MAINTENANCE_STATE_INCOMPLETE")
                with closing(gate.open_db()) as db:
                    gate._window(db)
                gate.count()
                return gate
            if gate.entry.exists() or gate.database.exists():
                raise RuntimeError("BROKER_MAINTENANCE_STATE_INCOMPLETE")
            gate.entry.touch(mode=0o600,exist_ok=False)
            with closing(sqlite3.connect(gate.database)) as db,db:
                cls.create_schema(db)
            marker.touch(mode=0o600,exist_ok=False)
        return gate

    @staticmethod
    def create_schema(db):
        db.execute(TABLE)
        db.execute("CREATE TABLE maintenance_window (id INTEGER PRIMARY KEY CHECK(id=1), epoch TEXT)")
        db.execute("INSERT INTO maintenance_window VALUES (1, NULL)")
        db.execute("CREATE TABLE receipt_poll_cursor (id INTEGER PRIMARY KEY CHECK(id=1), node TEXT NOT NULL, subject TEXT NOT NULL)")
        db.execute("INSERT INTO receipt_poll_cursor VALUES (1, '', '')")
        db.execute("CREATE INDEX broker_subject ON broker_work(node,subject,kind)")
        db.execute("CREATE INDEX broker_origin ON broker_work(node,origin)")

    @staticmethod
    def _window(db):
        try:
            row = db.execute("SELECT epoch FROM maintenance_window WHERE id=1").fetchone()
        except sqlite3.DatabaseError:
            raise RuntimeError("BROKER_MAINTENANCE_STATE_INCOMPLETE") from None
        if row is None or (row[0] is not None and (not isinstance(row[0], str)
                or len(row[0]) != 32 or any(c not in "0123456789abcdef" for c in row[0]))):
            raise RuntimeError("BROKER_MAINTENANCE_STATE_INCOMPLETE")
        return row[0]

    def pause(self):
        """Persist closure. Serialize with admission before acknowledging the pause."""
        with closing(self.open_db()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            epoch = self._window(db)
            if epoch is None:
                epoch = uuid.uuid4().hex
                db.execute("UPDATE maintenance_window SET epoch=? WHERE id=1", (epoch,))
            return epoch

    def resume(self, epoch):
        """An explicit recovery step after the package is ready and the ledger drains."""
        try:
            with self.entry.open() as entry, package_maintenance.runtime_lease():
                fcntl.flock(entry, fcntl.LOCK_SH | fcntl.LOCK_NB)
                with closing(self.open_db()) as db, db:
                    db.execute("BEGIN IMMEDIATE")
                    if not epoch or self._window(db) != epoch:
                        return False
                    if db.execute("SELECT 1 FROM broker_work LIMIT 1").fetchone():
                        return False
                    db.execute("UPDATE maintenance_window SET epoch=NULL WHERE id=1")
                    return True
        except (RuntimeError, OSError, sqlite3.Error):
            return False

    def admit(self,item):
        kind, subject, digest = classify(item)
        try:
            with self.entry.open() as entry, closing(self.open_db()) as db, db:
                try:
                    fcntl.flock(entry,fcntl.LOCK_SH|fcntl.LOCK_NB)
                    closed = False
                except BlockingIOError:
                    closed = True
                db.execute("BEGIN IMMEDIATE")
                if self._window(db) is not None or closed:
                    if kind!="status":
                        return PAUSED
                    match=db.execute("SELECT 1 FROM broker_work WHERE node=? AND subject=? AND kind IN ('exec','submit')",(item["node_id"],subject)).fetchone()
                    if not match:
                        return PAUSED
                with package_maintenance.runtime_lease():
                    db.execute("INSERT INTO broker_work VALUES(?,?,?,?,?,?)",(item["request_id"],item["request_id"],item["node_id"],kind,subject,digest))
                # Commit before dropping the entry lock or exposing the queue item.
                db.commit()
        except package_maintenance.MaintenanceError:
            return PAUSED
        except (sqlite3.Error,OSError,RuntimeError,ValueError):
            return UNAVAILABLE
        return None

    def next_receipt_target(self):
        """Choose one status target. Persist its position before making the RPC."""
        with closing(self.open_db()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            cursor = db.execute("SELECT node,subject FROM receipt_poll_cursor WHERE id=1").fetchone()
            if cursor is None:
                raise RuntimeError("BROKER_MAINTENANCE_POLL_STATE_INCOMPLETE")
            query = ("SELECT node,subject FROM broker_work WHERE kind IN ('submit','exec') "
                     "AND subject<>'' ")
            order = " ORDER BY node,subject LIMIT 1"
            target = db.execute(query+"AND (node,subject)>(?,?)"+order,cursor).fetchone()
            if target is None:
                target = db.execute(query+order).fetchone()
            if target is not None:
                db.execute("UPDATE receipt_poll_cursor SET node=?,subject=? WHERE id=1",target)
            return target

    def before_dispatch_end(self,rid):
        # The caller holds Store.lock and has proved the request never left pending.
        with closing(self.open_db()) as db, db:
            db.execute("DELETE FROM broker_work WHERE rid=?",(rid,))

    @staticmethod
    def _retire_redundant_observers(db, node, subject):
        # Observers are strictly read-only. A lost observation reply need not
        # block after all tracked effects of its exact subject were verified.
        db.execute("DELETE FROM broker_work WHERE node=? AND subject=? AND kind='status' "
                   "AND NOT EXISTS (SELECT 1 FROM broker_work "
                   "WHERE node=? AND subject=? AND kind IN ('exec','submit'))",
                   (node,subject,node,subject))

    def settle(self,node, rid, result, *, authenticated_observation=None):
        # Called only after the native signed result is bound to this dispatch.
        with closing(self.open_db()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT kind,subject,digest FROM broker_work WHERE rid=? AND node=?",(rid,node)).fetchone()
            if not row:return
            kind,subject,digest=row
            if authenticated_observation is not None and kind in ("exec","cua"):
                from .terminal_proof import Binding, proposed
                action, envelope = authenticated_observation
                check = Binding(node,rid,subject,kind,digest,action)
                proposal = proposed(check,envelope,signed_ingress=True)
                if proposal is not None:
                    witness=json.dumps(proposal,sort_keys=True,separators=(",",":"))
                    db.execute("""CREATE TABLE IF NOT EXISTS terminal_evidence_audit_v1(
                        rid TEXT PRIMARY KEY NOT NULL, node TEXT NOT NULL, job TEXT NOT NULL,
                        evidence_json TEXT NOT NULL)""")
                    db.execute("INSERT INTO terminal_evidence_audit_v1 VALUES(?,?,?,?)",
                               (rid,node,subject,witness))
                    removed=db.execute("""DELETE FROM broker_work
                        WHERE rid=? AND node=? AND origin=? AND subject=? AND kind=? AND digest=?""",
                        (rid,node,rid,subject,kind,digest)).rowcount
                    if removed!=1:
                        raise RuntimeError("TERMINAL_EVIDENCE_BINDING_CHANGED")
                    return
            if (kind=="submit" and result.get("job_protocol")==2 and result.get("job_id")==subject
                    and result.get("command_sha256")==digest and isinstance(result.get("origin_request_id"),str)
                    and jobs.ID.fullmatch(result["origin_request_id"])):
                # A fresh transport can acknowledge the same durable job. Keep the node's original identity.
                db.execute("UPDATE broker_work SET origin=? WHERE rid=?",(result["origin_request_id"],rid))
                if verified_end(result):
                    db.execute("DELETE FROM broker_work WHERE node=? AND origin=? AND subject=? AND digest=? AND kind='submit'",
                               (node,result["origin_request_id"],subject,digest))
                    self._retire_redundant_observers(db,node,subject)
                return
            if kind=="status":
                if result.get("job_protocol")==2 and result.get("job_id")==subject and verified_end(result):
                    retired = db.execute("DELETE FROM broker_work WHERE node=? AND origin=? AND subject=? AND digest=? AND kind IN ('exec','submit')",
                                         (node,result.get("origin_request_id"),subject,result.get("command_sha256"))).rowcount
                    if retired:
                        self._retire_redundant_observers(db,node,subject)
                finished=True  # The status query itself has received its authenticated reply.
            elif kind=="exec":
                finished=(verified_end(result) and result.get("job_id")==subject
                          and result.get("origin_request_id")==rid and result.get("command_sha256")==digest)
            elif kind=="read":
                finished=result.get("ok") is True and result.get("capability")==subject
            elif kind=="cua":
                finished=result.get("ok") is True and result.get("execution_state")=="completed"
            else:
                finished=kind=="control"
            if finished:
                db.execute("DELETE FROM broker_work WHERE node=? AND rid=?",(node,rid))
                if kind == "exec":
                    self._retire_redundant_observers(db,node,subject)

    def count(self):
        with closing(self.open_db()) as db:
            return db.execute("SELECT count(*) FROM broker_work").fetchone()[0]
