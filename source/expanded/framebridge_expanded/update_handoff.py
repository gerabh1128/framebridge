"""Validate an upgrade coordinator handoff, never authorize an upgrade by itself."""
from __future__ import annotations

import re

MAX_READY_AGE_NS = 15_000_000_000
_FIELDS = frozenset(("epoch", "version", "package_sha256", "started_ns",
                     "ready_ns", "pending", "admission_paused"))

def validate_handoff(doc, *, epoch, version, package_sha256, mono_ns):
    """Check one frame from a trusted child for the exact upgrade operation.

    This does not prove that the caller still holds the gate. The parent must
    hold or verify the live admission lock independently through dpkg.
    """
    if type(doc) is not dict or doc.keys() != _FIELDS:
        return False
    identity = {"epoch": epoch, "version": version, "package_sha256": package_sha256}
    if any(type(doc[key]) is not str or type(value) is not str or doc[key] != value
           for key, value in identity.items()):
        return False
    if not re.fullmatch(r"[a-f0-9]{32}", epoch) or not re.fullmatch(r"[a-f0-9]{64}", package_sha256):
        return False
    if not re.fullmatch(r"[0-9][0-9A-Za-z.+:~\-]{0,127}", version):
        return False
    if type(doc["pending"]) is not int or doc["pending"] != 0 or doc["admission_paused"] is not True:
        return False
    start, ready = doc["started_ns"], doc["ready_ns"]
    if any(type(value) is not int for value in (start, ready, mono_ns)):
        return False
    return 0 < start <= ready <= mono_ns and mono_ns - ready <= MAX_READY_AGE_NS

import array
from contextlib import contextmanager
import fcntl
import json
import os
import socket
import stat
import time

_MAX_FRAME = 2048
class HandoffError(RuntimeError):
    pass

def pack_handoff(channel, frame, lease_fd):
    raw = json.dumps(frame, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")
    if not raw or len(raw) > _MAX_FRAME:
        raise HandoffError("HANDOFF_FRAME_SIZE")
    transfer = array.array("i", [lease_fd])
    if channel.sendmsg([raw], [(socket.SOL_SOCKET, socket.SCM_RIGHTS, transfer)]) != len(raw):
        raise HandoffError("HANDOFF_SEND_FAILED")

def _locked_entry(fd, path, owner):
    info = os.fstat(fd)
    expected = os.stat(path, follow_symlinks=False)
    if (not stat.S_ISREG(info.st_mode) or not stat.S_ISREG(expected.st_mode)
            or info.st_uid != owner or info.st_nlink != 1 or info.st_mode & 0o022
            or (info.st_dev, info.st_ino) != (expected.st_dev, expected.st_ino)):
        return False
    # Linux exposes the exact open file description's flock here. Do not
    # try acquiring a new lock: a descriptor with no lock is invalid.
    with open(f"/proc/self/fdinfo/{fd}", encoding="ascii") as status:
        for line in status:
            words = line.split()
            if words[:1] == ["lock:"] and words[2:5] == ["FLOCK", "ADVISORY", "WRITE"]:
                return True
    return False

def _pairs(pairs):
    doc = {}
    for key,value in pairs:
        if key in doc:
            raise HandoffError("HANDOFF_DUPLICATE_KEY")
        doc[key] = value
    return doc

@contextmanager
def receive_handoff(channel, *, path, owner, epoch, version, package_sha256, clock=time.monotonic_ns):
    """Receive only on the private seqpacket socket inherited by the trusted helper."""
    if channel.getsockopt(socket.SOL_SOCKET, socket.SO_TYPE) != socket.SOCK_SEQPACKET:
        raise HandoffError("HANDOFF_SOCKET_TYPE")
    ints = array.array("i")
    raw, messages, flags, _ = channel.recvmsg(
        _MAX_FRAME, socket.CMSG_SPACE(ints.itemsize*4), socket.MSG_CMSG_CLOEXEC,
    )
    try:
        for level,kind,data in messages:
            if level == socket.SOL_SOCKET and kind == socket.SCM_RIGHTS:
                ints.frombytes(data[:len(data)-(len(data)%ints.itemsize)])
        if flags & (socket.MSG_TRUNC | socket.MSG_CTRUNC) or len(ints) != 1:
            raise HandoffError("HANDOFF_FD_COUNT")
        try:
            doc = json.loads(raw.decode("ascii"), object_pairs_hook=_pairs)
        except (ValueError, RecursionError):
            raise HandoffError("HANDOFF_INVALID_JSON") from None
        if not validate_handoff(doc,epoch=epoch,version=version,package_sha256=package_sha256,mono_ns=clock()):
            raise HandoffError("HANDOFF_IDENTITY_OR_STATE")
        if not _locked_entry(ints[0],path,owner):
            raise HandoffError("HANDOFF_LOCK_NOT_HELD")
        yield ints[0]
    finally:
        for fd in ints:
            os.close(fd)
