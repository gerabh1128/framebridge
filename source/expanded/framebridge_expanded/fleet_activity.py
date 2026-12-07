"""Bounded fleet activity metadata over the already authenticated broker.

Only jobs submitted through the broker, and central-local metadata explicitly
enabled by its owner, enter this feed. Never transmit command text or output
to observers. No job is submitted, cancelled or replayed by this channel.
"""
from __future__ import annotations
from collections import OrderedDict
from contextlib import closing
import hashlib
import json
import math
import os
from pathlib import Path
import re
import socket
import sqlite3
import threading
import time
from . import activity_data as data, autostart
from .job_presence import running
from .job_self_management import _private_directory

FEATURE="fleet-activity-v1"
ENDPOINT="/fbpair/v1/node/activity"
POLICY="fleet-activity-v1.json"
CACHE="fleet-activity-cache-v1.json"
MAX_TRACK=256
MAX_ROWS=100
MAX_REPORTS=32
MAX_OBSERVERS=100
FRESH=10
RECENT=600
INTERVAL=3
ID=data.JOB_ID
SHA=re.compile(r"[a-f0-9]{64}\Z")
HOST=re.compile(r"[A-Za-z0-9._-]{1,253}\Z")
TERMINAL={"completed","not_started","expired_before_start","outcome_unknown"}
STATES=TERMINAL|{"queued","in_flight","running","unverified"}
FIELDS={"node_id","node_label","id","state","executed_hostname","created","started","finished","exit_code","observation_age"}
REPORT_FIELDS={"request_id","id","digest","state","host","created","started","finished","exit_code"}

def need(test, reason):
    if not test:raise ValueError(reason)

def host(v):
    return v if isinstance(v,str) and HOST.fullmatch(v) else None

def job_id(v):
    return isinstance(v,str) and bool(ID.fullmatch(v)) and v not in (".","..")

def code(v):
    return str(v) if type(v) in (int,str) and re.fullmatch(r"-?[0-9]{1,6}",str(v)) else None

def cache_path(state):
    # Transient observation belongs in the existing owner runtime (tmpfs),
    # not a persistent high-frequency write stream on NAS storage.
    d=Path("/run/user")/str(os.getuid())
    _private_directory(d)
    suffix=hashlib.sha256(os.fsencode(Path(state).absolute())).hexdigest()[:20]
    return d/("framebridge-activity-"+suffix+".json")

def policy(state, central_id):
    """Missing/invalid policy fails closed. IDs, not aliases, authorize readers."""
    try:
        p=Path(state)/POLICY
        value=json.loads(autostart._read(p,maximum=16384))
        ids=value["observers"]
        need(type(value) is dict and set(value)=={"schema","central_id","observers"}
             and type(value["schema"]) is int and value["schema"]==1
             and value["central_id"]==central_id and data.canonical_id(central_id)
             and isinstance(ids,list) and 0<len(ids)<=MAX_OBSERVERS
             and all(data.canonical_id(x) and x!=central_id for x in ids)
             and len(set(ids))==len(ids),"FLEET_ACTIVITY_POLICY_INVALID")
        return frozenset(ids)
    except (OSError,ValueError,TypeError,KeyError,RuntimeError):
        return frozenset()

def configure(profile, observers):
    """Called only from the explicit interactive central-owner CLI."""
    from . import broker,package_maintenance
    data.check_profile(profile)
    need(os.getuid()!=0 and profile.role=="central","FLEET_ACTIVITY_CENTRAL_OWNER_REQUIRED")
    need(isinstance(observers,list) and len(observers)<=MAX_OBSERVERS
         and len(set(observers))==len(observers) and all(data.canonical_id(x) and x!=profile.node_id for x in observers),
         "FLEET_ACTIVITY_OBSERVER_INVALID")
    broker.configure(state_dir=profile.path)
    known={r["node_id"]:r["alias"] for r in broker.list_confirmed_nodes()}
    need(all(x in known for x in observers),"FLEET_ACTIVITY_OBSERVER_NOT_PAIRED")
    def change(_):
        data.check_profile(profile)
        autostart._json(profile.path/POLICY,{"schema":1,"central_id":profile.node_id,"observers":sorted(observers)},replace=True)
        return {"ok":True,"enabled":bool(observers),"observers":[{"node_id":x,"alias":known[x]} for x in observers]}
    with package_maintenance.runtime_guard():
        return autostart._configuration_action(profile.path,change)

def binding(request):
    """Ignore every control/status/health request; track actual EXEC submissions."""
    if not isinstance(request,dict) or request.get("operation")!="admin.exec":return None
    p=request.get("payload")
    if not isinstance(p,dict):return None
    kind=p.get("request_type","exec")
    if kind=="exec":ident,digest=p.get("job_id"),p.get("sha256")
    elif kind=="fbterm_jobs_v2" and p.get("job_action")=="submit":
        ident,digest=p.get("subject_job_id"),p.get("job_sha256")
    else:return None
    rid,nid=request.get("request_id"),request.get("node_id")
    if not (job_id(ident) and job_id(rid) and data.canonical_id(nid)
            and isinstance(digest,str) and SHA.fullmatch(digest)):return None
    return rid,nid,ident,digest

def clean_row(row):
    need(type(row) is dict and set(row)==FIELDS,"FLEET_ACTIVITY_ROW_INVALID")
    need(data.canonical_id(row["node_id"]) and job_id(row["node_label"]) and job_id(row["id"])
         and row["state"] in STATES,"FLEET_ACTIVITY_ROW_IDENTITY")
    actual=host(row["executed_hostname"])
    need(row["executed_hostname"] is None or actual,"FLEET_ACTIVITY_HOST_INVALID")
    if row["state"]=="running":need(actual is not None,"FLEET_ACTIVITY_RUNNING_HOST_MISSING")
    age=row["observation_age"]
    need(type(age) in (int,float) and math.isfinite(age) and 0<=age<=10**9,"FLEET_ACTIVITY_AGE_INVALID")
    need(row["state"]!="running" or age<=FRESH,"FLEET_ACTIVITY_RUNNING_STALE")
    result=dict(row,executed_hostname=actual if row["state"] in ("running","completed") else None,
                exit_code=code(row["exit_code"]) if row["state"]=="completed" else None)
    for k in ("created","started","finished"):result[k]=data.timestamp(row[k])
    return result

def project(nid,label,ident,state,actual=None,created=None,started=None,finished=None,exit_code=None,observation_age=0):
    return clean_row(dict(node_id=nid,node_label=label,id=ident,state=state,
                          executed_hostname=actual,created=created,started=started,finished=finished,exit_code=exit_code,
                          observation_age=observation_age))

def order(rows):
    return sorted(rows,key=lambda r:(r["state"] in ("running","in_flight","queued"),r["finished"] or r["created"] or 0),reverse=True)

class Feed:
    def __init__(self,state,central_id,central_label):
        self.state=Path(state);self.central_id=central_id;self.central_label=central_label
        self.lock=threading.RLock();self.events=OrderedDict();self.limited=False
        self.local_cache=None;self.local_time=0
    def enabled(self):
        return bool(policy(self.state,self.central_id))
    def submitted(self,request):
        b=binding(request)
        if b is None:return
        rid,nid,ident,digest=b
        with self.lock:
            if rid in self.events:return
            if len(self.events)>=MAX_TRACK:
                now=time.time()
                oldest=next((k for k,v in self.events.items() if v["state"] in TERMINAL or
                             (v["expires"] is not None and now-v["expires"]>RECENT and now-v["seen"]>RECENT)),None)
                if oldest is None:self.limited=True;return
                self.events.pop(oldest);self.limited=True
            self.events[rid]={"node_id":nid,"id":ident,"digest":digest,"state":"queued",
                              "host":None,"created":data.timestamp(request.get("created_at")),
                              "started":None,"finished":None,"exit_code":None,
                              "expires":data.timestamp(request.get("expires_at")),"seen":time.time(),"dispatched":False}
    def dispatched(self,request):
        rid=request.get("request_id")
        with self.lock:
            row=self.events.get(rid)
            if row and row["state"]=="queued":
                row.update(state="in_flight",seen=time.time(),dispatched=True)
    def result(self,node_id,rid,value):
        """Receipt accepted by broker first. A transport ACK is not command completion."""
        if type(value) is not dict:return
        with self.lock:
            row=self.events.get(rid)
            if not row or row["node_id"]!=node_id:return
            if value.get("job_id")!=row["id"] and value.get("mcp_job_id")!=row["id"]:return
            digest=value.get("command_sha256")
            if digest is not None and digest!=row["digest"]:return
            if value.get("origin_request_id") not in (None,rid):return
            state=value.get("execution_state")
            if not isinstance(state,str) or state not in TERMINAL|{"queued","in_flight"}:return
            if row["state"] in TERMINAL and row["state"]!="outcome_unknown":return
            if row["state"]=="running" and state in ("queued","in_flight"):return
            if row["state"]=="outcome_unknown" and state not in TERMINAL:return
            actual=host(value.get("executed_hostname")) if state=="completed" else None
            row.update(state=state,host=actual,seen=time.time(),
                       started=data.timestamp(value.get("started_at")),
                       finished=data.timestamp(value.get("finished_at")),
                       exit_code=code(value.get("exit_code")) if state=="completed" else None)
    def report(self,node_id,reports):
        """Only the authenticated, exact executing node may update its request."""
        now=time.time()
        with self.lock:
            for r in reports:
                row=self.events.get(r["request_id"])
                if (not row or row["node_id"]!=node_id or row["id"]!=r["id"] or
                    row["digest"]!=r["digest"] or not row["dispatched"]):continue
                state=r["state"]
                if row["state"] in TERMINAL and row["state"]!="outcome_unknown":continue
                if row["state"]=="outcome_unknown" and state not in TERMINAL:continue
                if row["state"]=="running" and state=="queued":continue
                row.update(state=state,host=r["host"] if state in ("running","completed") else None,
                           started=r["started"],finished=r["finished"],exit_code=r["exit_code"],seen=now)
    def snapshot(self,observer,paired):
        now=time.time()
        allowed=policy(self.state,self.central_id)
        if observer!=self.central_id and observer not in allowed:
            return {"ok":True,"enabled":False,"observer_id":observer,"rows":[],"limited":False,"local_observed":False}
        labels={n["node_id"]:n["node_label"] for n in paired if n.get("state")=="paired"
                and data.canonical_id(n.get("node_id")) and job_id(n.get("node_label"))}
        if observer!=self.central_id and observer not in labels:
            return {"ok":True,"enabled":False,"observer_id":observer,"rows":[],"limited":False,"local_observed":False}
        with self.lock:
            events=[dict(r) for r in self.events.values()];limited=self.limited
        rows=[]
        for r in events:
            nid=r["node_id"]
            if nid==observer or nid not in labels:continue
            st=r["state"]
            if st=="queued" and not r["dispatched"] and r["expires"] is not None and now>=r["expires"]:st="expired_before_start"
            if (st in ("running","in_flight") or st=="queued" and r["dispatched"]) and now-r["seen"]>FRESH:st="unverified"
            if st in TERMINAL|{"unverified"} and now-max(r["seen"],r["finished"] or 0)>RECENT:continue
            rows.append(project(nid,labels[nid],r["id"],st,
                                r["host"] if st in ("running","completed") else None,
                                r["created"],r["started"],r["finished"],r["exit_code"],
                                max(0,now-r["seen"])))
        local_ok=observer==self.central_id
        if observer!=self.central_id:
            # A short shared cache avoids repeated central DB reads for every observer.
            with self.lock:
                fresh=self.local_cache is not None and 0<=now-self.local_time<=INTERVAL
                local=self.local_cache if fresh else None
            if not fresh:
                try:local=local_rows(data.profile_at(self.state))
                except Exception:local=None
                with self.lock:self.local_cache=local;self.local_time=now
            local_ok=local is not None
            if local:
                with self.lock:age=max(0,now-self.local_time)
                rows.extend(dict(r,observation_age=age) for r in local)
        distinct={}
        for r in order(rows):
            key=(r["node_id"],r["id"])
            if key not in distinct or (distinct[key]["state"] not in TERMINAL and r["state"] in TERMINAL):
                distinct[key]=r
        rows=order(list(distinct.values()))
        return {"ok":True,"enabled":True,"observer_id":observer,"rows":rows[:MAX_ROWS],
                "limited":limited or len(rows)>MAX_ROWS,"local_observed":local_ok}

def local_rows(profile):
    """Only compact current/recent metadata; use indexed state/created queries."""
    db=data._database(profile);root=db.parent.parent
    fields="""id,state,created,started,finished,slot,digest,request,
         CASE WHEN json_valid(result) THEN json_extract(result,'$.exit_code') END AS exit_code,
         CASE WHEN json_valid(result) THEN json_extract(result,'$.executed_hostname') END AS executed_hostname"""
    rows=[];now=time.time()
    with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True,timeout=.4)) as c:
        c.row_factory=sqlite3.Row;c.execute("pragma query_only=ON")
        for st in ("queued","in_flight","running","completed","not_started","expired_before_start","outcome_unknown"):
            raw=c.execute("select "+fields+" from jobs where state=? and (created>=? or state in ('queued','in_flight','running')) order by created desc limit 24",(st,now-RECENT))
            for x in raw:
                r=dict(x);state=r["state"];actual=None
                if state in ("in_flight","running"):
                    if running(root,r):state="running";actual=socket.gethostname()
                    else:state="in_flight"
                elif state=="completed":actual=host(r["executed_hostname"])
                rows.append(project(profile.node_id,profile.name,r["id"],state,actual,r["created"],r["started"],r["finished"],r["exit_code"]))
    return order(rows)[:MAX_ROWS]

def validate_reports(reports):
    need(type(reports) is list and len(reports)<=MAX_REPORTS,"FLEET_ACTIVITY_REPORT_LIMIT")
    clean=[];seen=set()
    for r in reports:
        need(type(r) is dict and set(r)==REPORT_FIELDS and job_id(r["request_id"]) and job_id(r["id"])
             and isinstance(r["digest"],str) and SHA.fullmatch(r["digest"])
             and r["state"] in STATES and r["request_id"] not in seen,"FLEET_ACTIVITY_REPORT_INVALID")
        seen.add(r["request_id"])
        v=dict(r)
        v["host"]=host(r["host"]) if r["state"] in ("running","completed") else None
        need(r["state"]!="running" or v["host"],"FLEET_ACTIVITY_RUNNING_HOST_MISSING")
        v["exit_code"]=code(r["exit_code"]) if r["state"]=="completed" else None
        for k in ("created","started","finished"):v[k]=data.timestamp(r[k])
        clean.append(v)
    return clean

def message(store,body):
    """Separate signed endpoint: cannot dequeue, submit or acknowledge jobs."""
    try:
        need(type(body) is dict and set(body)=={"schema","kind","node_id","node_host_id","timestamp","nonce","payload","node_proof"}
             and type(body["schema"]) is int and body["schema"]==1 and body["kind"]=="node.activity"
             and data.canonical_id(body["node_id"]) and type(body["timestamp"]) in (int,float)
             and math.isfinite(body["timestamp"]) and abs(time.time()-body["timestamp"])<=15
             and type(body["payload"]) is dict and set(body["payload"])=={"reports"},"FLEET_ACTIVITY_ENVELOPE_INVALID")
        reports=validate_reports(body["payload"]["reports"])
    except (ValueError,TypeError,KeyError):
        return 400,{"ok":False,"error":"FLEET_ACTIVITY_INVALID"}
    try:
        ok,_=store.verify_node_envelope(body,refresh_last_seen=False)
        if not ok or store._paired_node(body["node_id"]) is None:
            return 403,{"ok":False,"error":"FLEET_ACTIVITY_AUTH_REQUIRED"}
        feed=store.activity_feed
        if feed.enabled():feed.report(body["node_id"],reports)
        return 200,feed.snapshot(body["node_id"],store._discovery_records())
    except Exception:
        return 503,{"ok":False,"error":"FLEET_ACTIVITY_UNAVAILABLE"}

class Reporter:
    def __init__(self,state,node_id,url,ctx,outbound):
        self.state=Path(state);self.node_id=node_id;self.url=url
        self.ctx=ctx;self.outbound=outbound;self.enabled=False
        self.tracked=OrderedDict();self.last=0
    def note(self,req):
        b=binding(req)
        if b and b[1]==self.node_id:
            rid,nid,ident,digest=b
            self.tracked[rid]=(ident,digest)
            self.tracked.move_to_end(rid)
            while len(self.tracked)>MAX_TRACK:self.tracked.popitem(last=False)
    def reports(self):
        # Only exact requests actually received on this worker's authenticated
        # route are considered. Never send unrelated node-local history.
        if not self.tracked:return []
        p=data.profile_at(self.state)
        need(p.node_id==self.node_id,"FLEET_ACTIVITY_PROFILE_CHANGED")
        db=data._database(p);root=db.parent.parent;rows=[]
        fields="""id,state,digest,request,slot,created,started,finished,
             CASE WHEN json_valid(result) THEN json_extract(result,'$.exit_code') END AS exit_code,
             CASE WHEN json_valid(result) THEN json_extract(result,'$.executed_hostname') END AS executed_hostname"""
        with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True,timeout=.35)) as c:
            c.row_factory=sqlite3.Row;c.execute("pragma query_only=ON")
            for rid,(ident,digest) in reversed(self.tracked.items()):
                r=c.execute("select "+fields+" from jobs where id=? and request=? and digest=?",(ident,rid,digest)).fetchone()
                if r is None:continue
                r=dict(r);state=r["state"];actual=None
                if state in ("in_flight","running"):
                    if running(root,r):state="running";actual=socket.gethostname()
                    else:state="in_flight"
                elif state=="completed":actual=host(r["executed_hostname"])
                if state not in STATES:continue
                rows.append({"request_id":rid,"id":ident,"digest":digest,"state":state,
                             "host":actual,"created":r["created"],"started":r["started"],"finished":r["finished"],
                             "exit_code":code(r["exit_code"]) if state=="completed" else None})
        rows.sort(key=lambda r:(r["state"] in ("running","in_flight","queued"),r["finished"] or r["created"] or 0),reverse=True)
        return validate_reports(rows[:MAX_REPORTS])
    def exchange(self):
        if not self.enabled or time.monotonic()-self.last<INTERVAL:return
        self.last=time.monotonic()
        try:
            from . import broker
            payload={"reports":self.reports()}
            envelope=self.outbound._signed_envelope(self.ctx,"node.activity",payload)
            reply=broker.post_json(self.url+ENDPOINT,envelope,state_dir=self.state,timeout=1.5)
            value=validate_reply(reply,self.node_id)
            value["received_at"]=time.time()
            autostart._json(cache_path(self.state),value,replace=True)
        except Exception:
            # Never influence job dispatch or retry a signature on observation failure.
            return

def validate_reply(value,observer):
    need(type(value) is dict and set(value)=={"ok","enabled","observer_id","rows","limited","local_observed"}
         and value["ok"] is True and value["observer_id"]==observer and type(value["enabled"]) is bool
         and type(value["limited"]) is bool and type(value["local_observed"]) is bool
         and type(value["rows"]) is list and len(value["rows"])<=MAX_ROWS,"FLEET_ACTIVITY_REPLY_INVALID")
    rows=[clean_row(r) for r in value["rows"]]
    need(all(r["node_id"]!=observer for r in rows) and len({(r["node_id"],r["id"]) for r in rows})==len(rows)
         and (value["enabled"] or not rows),"FLEET_ACTIVITY_REPLY_SCOPE")
    return dict(value,rows=rows)

def view(profile):
    """Local cached observation for a node; authenticated loopback for central."""
    try:
        data.check_profile(profile)
        if profile.role=="central":
            from . import broker
            broker.configure(state_dir=profile.path)
            return validate_reply(broker._control("fleet-activity",{},timeout=2),profile.node_id)
        if profile.role!="node":return None
        value=json.loads(autostart._read(cache_path(profile.path),maximum=131072))
        stamp=value.pop("received_at")
        need(type(stamp) in (int,float) and math.isfinite(stamp) and 0<=time.time()-stamp<=FRESH,"FLEET_ACTIVITY_STALE")
        result=validate_reply(value,profile.node_id)
        # The server's observation age plus local cache age is the true age.
        # A delayed or disconnected observer cannot keep displaying Running.
        elapsed=max(0,time.time()-stamp)
        for row in result["rows"]:
            age=row["observation_age"]+elapsed
            if row["state"] in ("running","in_flight") and age>FRESH:
                row.update(state="unverified",executed_hostname=None,exit_code=None)
            row["observation_age"]=age
        return result
    except Exception:return None
