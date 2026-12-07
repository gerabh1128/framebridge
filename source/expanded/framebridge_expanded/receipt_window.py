"""Hold a verified paused broker window through the caller's cold transition.

Evidence covers the broker ledger, not whole-host quiescence. The caller
still needs authorization and the package's separate cold guard.
"""
from contextlib import closing, contextmanager
import fcntl
import re
import time

from . import broker_drain


def _pending(gate, epoch):
    with closing(gate.open_db()) as db:
        db.execute("BEGIN")
        if gate._window(db) != epoch:
            raise RuntimeError("BROKER_MAINTENANCE_EPOCH_CHANGED")
        return db.execute("SELECT count(*) FROM broker_work").fetchone()[0]


def _wait(profile, gate, epoch, deadline, interval, observe, clock, sleep):
    while True:
        if clock() >= deadline:
            raise TimeoutError()
        count = _pending(gate, epoch)
        if clock() >= deadline:
            raise TimeoutError()
        if count == 0:
            return
        observe(profile, gate)
        remaining = deadline - clock()
        if remaining <= 0:
            raise TimeoutError()
        sleep(min(interval, remaining))


@contextmanager
def sealed_drain(profile, gate, epoch, *, timeout=30.0, interval=0.1,
                 observe=None, clock=None, sleep=None):
    if type(epoch) is not str or re.fullmatch(r"[0-9a-f]{32}", epoch) is None:
        raise ValueError("BROKER_MAINTENANCE_INVALID_EPOCH")
    if type(timeout) not in (int, float) or not 0 < timeout <= 300:
        raise ValueError("BROKER_MAINTENANCE_INVALID_TIMEOUT")
    if type(interval) not in (int, float) or not 0 < interval <= 5:
        raise ValueError("BROKER_MAINTENANCE_INVALID_INTERVAL")
    observe = broker_drain.observe if observe is None else observe
    clock = time.monotonic if clock is None else clock
    sleep = time.sleep if sleep is None else sleep
    deadline = clock() + timeout
    with gate.entry.open("rb") as entry:
        fcntl.flock(entry, fcntl.LOCK_EX | fcntl.LOCK_NB)
        _wait(profile, gate, epoch, deadline, interval, observe, clock, sleep)
        if clock() >= deadline:
            raise TimeoutError("BROKER_MAINTENANCE_DRAIN_DEADLINE")
        yield entry.fileno()
