"""Isolated contract for evidence-lined settlement. No access to production."""
from dataclasses import dataclass,asdict
from math import isfinite
from hashlib import sha256
import json,re

@dataclass(frozen=True)
class Binding:
    node: str
    request: str
    job: str
    kind: str
    digest: str
    action: str=""
SUPPORTED_CUA={"OBSERVE","CLICK","DOUBLE_CLICK","RIGHT_CLICK","MOVE","KEY","TYPE","SCROLL","DRAG","SCREENSHOT","WAIT","FOCUS","LAUNCH","RESIZE"}
def positive(x):return type(x) in (int,float) and isfinite(x) and x>0
def valid_code(x):
    return type(x) in (int,str) and re.fullmatch(r"[0-9]{1,10}",str(x)) and int(x)<=2**32-1
def proposed(b,envelope, *, signed_ingress=False):
    """Caller supplies proof only from existing authenticated broker ingress.
    No automatically settled result; caller must preserve separate audit state."""
    if not signed_ingress or not isinstance(envelope,dict):return None
    if envelope.get("state")!="complete" or (envelope.get("node_id"),envelope.get("request_id"),envelope.get("job_id"))!=(b.node,b.request,b.job):return None
    x=envelope.get("result")
    if not isinstance(x,dict) or x.get("job_id")!=b.job:return None
    t,u=envelope.get("dispatched_at"),envelope.get("completed_at")
    if not positive(t) or not positive(u) or t>u:return None
    code=x.get("exit_code")
    if b.kind=="cua":
        if b.digest or b.action not in SUPPORTED_CUA or x.get("action")!=b.action:return None
        if x.get("execution_state") not in (None,"completed"):return None
        if x.get("mode")=="EXEC" and x.get("request_type")=="cua":
            if x.get("mcp_job_id")!=b.job or x.get("ok") is not True or x.get("do_not_replay") is not True:return None
            if x.get("synthetic") is not False or x.get("authentic_pixels") is not True or x.get("pixel_source_verified") is not True:return None
            if b.action=="OBSERVE" and x.get("performed") is False and x.get("input_events_sent") is False:
                outcome="authenticated_observation_returned"
            elif b.action=="TYPE" and x.get("performed") is True and x.get("input_events_sent") is True and x.get("effect_verified") is True:
                outcome="authenticated_input_effect_verified"
            else:return None
        elif x.get("mode")=="CUA" and valid_code(code):
            if x.get("ok") is True and int(code)==0: outcome="terminal_success"
            elif x.get("ok") is False and int(code)>0: outcome="terminal_failure"
            else:return None
        else:return None
    elif b.kind=="exec":
        if not re.fullmatch(r"[0-9a-f]{64}",b.digest):return None
        if (x.get("command_sha256"),x.get("origin_request_id"))!=(b.digest,b.request):return None
        state=x.get("execution_state")
        if state not in ("not_started","expired_before_start"):return None
        if x.get("ok") is not False or x.get("started_at") is not None or x.get("exit_code") is not None:return None
        if x.get("execution_may_have_started") is not False or x.get("do_not_replay") is not True:return None
        outcome="proven_not_started"
    else:return None
    # Never take a screenshot, command body, typed value, or stdout into the audit journal.
    nonsecret={"binding":asdict(b),"outcome":outcome,"broker_received_at":u,
               "node_finished_at":x.get("finished_at") if positive(x.get("finished_at")) else None,
               "exit_code":code}
    nonsecret["metadata_sha256"]=sha256(json.dumps(nonsecret,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
    nonsecret["no_replay"]=True
    return nonsecret
