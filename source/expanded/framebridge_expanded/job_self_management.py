"""Conservative self-management of local execution receipts.

Never releases an unknown reservation or replays a command. The only automatic
repair is acceptance of a complete authentic producer receipt. The ordinary
scheduler still owns all transitions.
"""
from __future__ import annotations
import hashlib
import json
import os
import re
import stat
import sqlite3
import subprocess
from pathlib import Path

IDENTITY=re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,79}\Z")
DIGEST=re.compile(r"[a-f0-9]{64}\Z")
# A bounded automatic scan must not hold the scheduler for arbitrary output.
MAX_STREAM=16*1024*1024
MAX_COMMAND=262144

def _private_directory(path):
    info=path.lstat()
    if (not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.getuid()
            or stat.S_IMODE(info.st_mode)&0o077):
        raise ValueError("RECOVERY_UNSAFE_DIRECTORY")
    return info.st_dev,info.st_ino

def _read(path, maximum, *, digest_only=False):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        a=os.fstat(f.fileno())
        if (not stat.S_ISREG(a.st_mode) or a.st_uid!=os.getuid()
                or a.st_nlink!=1 or a.st_mode&0o077 or a.st_size>maximum):
            raise ValueError("RECOVERY_UNSAFE_FILE")
        if digest_only:
            # Do not hash until EOF: a concurrent append could otherwise make
            # the scan unbounded while the scheduler owns its transaction.
            digest=hashlib.sha256()
            remaining=a.st_size
            while remaining:
                block=f.read(min(remaining,1024*1024))
                if not block or len(block)>remaining:
                    raise ValueError("RECOVERY_CHANGED_FILE")
                digest.update(block)
                remaining-=len(block)
            if f.read(1):
                raise ValueError("RECOVERY_CHANGED_FILE")
            value=digest.hexdigest()
        else:
            value=f.read(a.st_size+1)
            if len(value)!=a.st_size:raise ValueError("RECOVERY_CHANGED_FILE")
        b=os.fstat(f.fileno())
        c=path.lstat()
        identity=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mode,s.st_uid,s.st_mtime_ns,s.st_ctime_ns)
        if identity(a)!=identity(b) or identity(a)!=identity(c):
            raise ValueError("RECOVERY_CHANGED_FILE")
        return value,a.st_size

def receipt_fields(raw):
    fields={}
    for line in raw.decode("ascii").splitlines():
        key,sep,value=line.partition("=")
        if not sep or not re.fullmatch(r"[A-Z][A-Z0-9_]{0,79}",key) or key in fields:
            raise ValueError("RECOVERY_RECEIPT_FORMAT")
        fields[key]=value
    return fields

def recover_verified(fbroot,row,decode):
    """Return a terminal receipt only when every original byte verifies.

    Absence, incomplete capture, excessive size or identity mismatch retains
    UNKNOWN. No filesystem write, execution, cancellation or owner decision.
    """
    try:
        job_id,digest,slot=row["id"],row["digest"],row["slot"]
        if (not isinstance(job_id,str) or not IDENTITY.fullmatch(job_id)
                or not isinstance(digest,str) or not DIGEST.fullmatch(digest)
                or type(slot) is not int or not 0<=slot<=8):
            return None
        root=Path(fbroot)
        if root.resolve(strict=True)!=root:return None
        dirs=[root]
        if slot:dirs.extend([root/"lanes",root/"lanes"/str(slot)])
        dirs.extend([dirs[-1]/"jobs",dirs[-1]/"jobs"/job_id])
        # Build the leaf using the selected lane, never user-provided path text.
        job=dirs[-1]
        identities=[_private_directory(p) for p in dirs]
        done,_=_read(job/"DONE",16)
        if done!=b"":return None
        raw,_=_read(job/"result.env",8192)
        fields=receipt_fields(raw)
        if fields.get("JOB_ID")!=job_id or fields.get("COMMAND_SHA256")!=digest:return None
        if fields.get("COMMAND_HASH_GATE","PASS")!="PASS":return None
        command_hash,_=_read(job/"command.bash",MAX_COMMAND,digest_only=True)
        marker,_=_read(job/"command.sha256",128)
        if command_hash!=digest or marker!=digest.encode("ascii")+b"\n":return None
        for stream in ("stdout","stderr"):
            prefix=stream.upper()
            count=fields.get(prefix+"_BYTES","")
            checksum=fields.get(prefix+"_SHA256","")
            if (fields.get(prefix+"_TEE_EXIT")!="0" or not re.fullmatch(r"[0-9]{1,20}",count)
                    or not DIGEST.fullmatch(checksum) or int(count)>MAX_STREAM):
                return None
            actual,size=_read(job/(stream+".bin"),MAX_STREAM,digest_only=True)
            if actual!=checksum or size!=int(count):return None
        fields["COMMAND_HASH_GATE"]="PASS"
        result=decode(subprocess.CompletedProcess([],0,json.dumps(fields)),job_id,digest,job)
        if (result.get("job_id")!=job_id or result.get("command_sha256")!=digest
                or result.get("capture_status")!="complete"
                or not (result.get("execution_state")=="completed" or
                        result.get("execution_state")=="not_started" and result.get("owner_cancel_before_exec") is True)):
            return None
        if [_private_directory(p) for p in dirs]!=identities:return None
        if _read(job/"result.env",8192)[0]!=raw or _read(job/"DONE",16)[0]!=done:return None
        # The decoder observes the same immutable, owner-private receipt.
        return dict(result,recovery_kind="verified_original_receipt")
    except (OSError,ValueError,RuntimeError,KeyError,TypeError,UnicodeError):
        return None

def unknown_status(released):
    if released:
        return {"state":"reviewed_unknown","reservation":"released_after_review",
                "next_action":"none","do_not_replay":True}
    return {"state":"blocked_unknown","reservation":"held",
            "next_action":"verify_original_receipt_or_owner_review","do_not_replay":True}

def recovery_counts(db, fbroot):
    """Read the same reservation predicate used by the scheduler."""
    from . import job_reconciliation as r
    table=db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(r.TABLE,)).fetchone()
    total=db.execute("SELECT count(*) FROM jobs WHERE state='outcome_unknown'").fetchone()[0]
    if not table:return {"unknown":total,"held":total,"reviewed":0,"verified_decisions":False}
    # Only registers read-only SQLite functions; does not create/modify tables.
    r.install_sql_guards(db,Path(fbroot))
    held=db.execute(f"SELECT count(*) FROM jobs AS j WHERE state='outcome_unknown' AND {r.HELD}").fetchone()[0]
    return {"unknown":total,"held":held,"reviewed":total-held,"verified_decisions":True}

def diagnosis(db,fbroot,row,released=False):
    value=unknown_status(released)
    if released:return value
    try:
        jid=row["id"];slot=row["slot"]
        if not isinstance(jid,str) or not IDENTITY.fullmatch(jid) or type(slot) is not int or not 0<=slot<=8:
            return dict(value,receipt_evidence="identity_unverified")
        root=Path(fbroot);job=(root/"lanes"/str(slot) if slot else root)/"jobs"/jid
        try:
            _private_directory(job)
        except FileNotFoundError:
            evidence="original_directory_missing"
        except (OSError,ValueError):
            evidence="original_directory_unverified"
        else:
            evidence="original_receipt_present_or_incomplete"
        # A historical ledger digest match is a lead only. It never certifies
        # the historical command bytes, effects, or the missing job's outcome.
        candidates=db.execute("SELECT id,slot FROM jobs WHERE digest=? AND state='completed' ORDER BY created DESC LIMIT 5",(row["digest"],)).fetchall()
        for old_id,old_slot in candidates:
            if (not isinstance(old_id,str) or not IDENTITY.fullmatch(old_id)
                    or type(old_slot) is not int or not 0<=old_slot<=8):
                continue
            value.setdefault("historical_digest_candidate_job_id",old_id)
            candidate=(root/"lanes"/str(old_slot) if old_slot else root)/"jobs"/old_id
            try:
                if candidate.resolve(strict=True)!=candidate:continue
                _private_directory(candidate)
                observed,_=_read(candidate/"command.bash",MAX_COMMAND,digest_only=True)
            except (OSError,ValueError):continue
            if observed==row["digest"]:
                value["historical_command_match_job_id"]=old_id
                value["historical_command_sha256_verified"]=True
                break
        value["receipt_evidence"]=evidence
        value["owner_review_required_if_unrecoverable"]=True
        return value
    except (OSError,ValueError,KeyError,TypeError,sqlite3.Error):
        return dict(value,receipt_evidence="observation_unavailable")
