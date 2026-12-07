"""Poll previously admitted durable jobs as the authorized owner of the central profile."""
import hashlib
from pathlib import Path
import uuid
from . import broker, jobs
from .broker_window import Gate

def observe(profile,gate):
    broker.configure(state_dir=Path(profile))
    selected = gate.next_receipt_target()
    if selected is None:
        return
    target, job = selected
    args={"authorized":True,"job_id":"maintenance-status-"+uuid.uuid4().hex,
          "timeout_s":5,"script":jobs.WIRE_SCRIPT,"sha256":hashlib.sha256(jobs.WIRE_SCRIPT.encode()).hexdigest(),
          "request_type":jobs.WIRE_TYPE,"job_action":"status","session_id":"","subject_job_id":job}
    try:
        broker.request(target,"admin.exec",args,timeout_s=3)
    except (broker.BrokerError,OSError):
        pass  # Leave unresolved work in the ledger; next pass starts after this target.

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-dir",required=True,type=Path)
    profile=parser.parse_args().state_dir.resolve(strict=True)
    observe(profile,Gate.for_profile(profile))
