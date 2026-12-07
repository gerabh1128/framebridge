"""Read-only execution presence from unchanged original producer evidence."""
from __future__ import annotations
import hashlib
import os
from pathlib import Path
from .job_self_management import _private_directory, _read, IDENTITY, DIGEST, MAX_COMMAND

MAX_PROCESSES=16384

def running(root, row):
    """A claim is not Running. Verify the original command receipt and live process.

    No original runner changes, signals, job replay, output reads or state writes.
    Only same-UID processes with the exact timeout executable and private command
    path are examined; PID birth is checked again to reject reuse.
    """
    try:
        job,digest,slot=row["id"],row["digest"],row["slot"]
        if (not isinstance(job,str) or not IDENTITY.fullmatch(job)
                or job in (".","..") or not isinstance(digest,str) or not DIGEST.fullmatch(digest)
                or type(slot) is not int or not 0<=slot<=64):
            return False
        root=Path(root)
        parts=[root]
        if slot:parts.extend((root/"lanes",root/"lanes"/str(slot)))
        parts.extend((parts[-1]/"jobs",parts[-1]/"jobs"/job))
        for p in parts:_private_directory(p)
        d=parts[-1]
        def unfinished():
            return not any((d/n).exists() or (d/n).is_symlink()
                           for n in ("DONE","result.env","dispatch.cancelled"))
        if not unfinished():return False
        started,_=_read(d/"started.at",128)
        if not started.strip():return False
        expected,_=_read(d/"command.sha256",65)
        if expected!=digest.encode("ascii")+b"\n":return False
        actual,_=_read(d/"command.bash",MAX_COMMAND,digest_only=True)
        if actual!=digest:return False
        cmd=os.fsencode(d/"command.bash")
        target=os.path.realpath("/usr/bin/timeout")
        uid=os.getuid()
        with os.scandir("/proc") as entries:
            for index,entry in enumerate(entries):
                if index>=MAX_PROCESSES:return False
                if not entry.name.isdecimal():continue
                try:
                    p=Path(entry.path)
                    if p.stat().st_uid!=uid:continue
                    with (p/"comm").open("rb") as f:
                        if f.read(64).strip()!=b"timeout":continue
                    fields=(p/"stat").read_text().rsplit(") ",1)[1].split()
                    if fields[0] in ("Z","X") or not fields[19].isdigit():continue
                    birth=fields[19]
                    if os.path.realpath(p/"exe")!=target:continue
                    with (p/"cmdline").open("rb") as f:raw=f.read(8193)
                    if len(raw)>8192:continue
                    args=raw.rstrip(b"\0").split(b"\0")
                    if not args or args[-1]!=cmd:continue
                    fields=(p/"stat").read_text().rsplit(") ",1)[1].split()
                    if p.stat().st_uid==uid and fields[0] not in ("Z","X") and fields[19]==birth and unfinished():
                        return True
                except (OSError,ValueError,TypeError,IndexError,UnicodeError):continue
        return False
    except (OSError,ValueError,TypeError,KeyError,IndexError,UnicodeError):
        return False
