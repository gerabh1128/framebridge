"""Unprivileged half of the broker-to-package maintenance handoff."""
import argparse
import os
from pathlib import Path
import socket
import time

from .broker_maintenance import controlled_profile
from .broker_window import Gate
from .receipt_window import sealed_drain
from .update_handoff import HandoffError, pack_handoff, validate_handoff

def pass_ready(profile, gate, expected, channel, *, timeout=25.0):
    if channel.getsockopt(socket.SOL_SOCKET, socket.SO_TYPE) != socket.SOCK_SEQPACKET:
        raise HandoffError("HANDOFF_SOCKET_TYPE")
    start = time.monotonic_ns()
    with sealed_drain(profile,gate,expected["epoch"],timeout=timeout) as lease_fd:
        doc = dict(expected, started_ns=start, ready_ns=time.monotonic_ns(),
                   admission_paused=True, pending=0)
        if not validate_handoff(doc,**expected,mono_ns=time.monotonic_ns()):
            raise HandoffError("HANDOFF_STATE_NOT_VALID")
        pack_handoff(channel,doc,lease_fd)
    # Closing without LOCK_UN leaves the parent with the same locked
    # file description until it closes; no automatic resume.
    return 0

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile",required=True,type=Path)
    parser.add_argument("--epoch",required=True)
    parser.add_argument("--version",required=True)
    parser.add_argument("--package-sha256",required=True)
    parser.add_argument("--fd",required=True,type=int)
    args=parser.parse_args(argv)
    if os.geteuid()==0 or args.fd<3:
        parser.error("HANDOFF_REQUIRES_UNPRIVILEGED_PROFILE_OWNER_AND_PRIVATE_SOCKET")
    profile=controlled_profile(args.profile)
    formatted=dict(epoch=args.epoch,version=args.version,package_sha256=args.package_sha256)
    with socket.socket(fileno=args.fd) as channel:
        channel.settimeout(8)
        return pass_ready(profile, Gate.for_profile(profile), formatted, channel)
if __name__=="__main__":
    raise SystemExit(main())
