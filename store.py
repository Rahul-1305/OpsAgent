"""SQLite incident workspace, optimistic concurrency, and tamper-evident audit chain."""
from contextlib import contextmanager
import hashlib, json, os, sqlite3, time, uuid
from pathlib import Path

DB = Path(os.getenv("OPS_DB", "local_data/opsagent.sqlite3"))
DEMO = [
    ("INC-101","payments","P1","Checkout failures after deployment", "Error rate 18.4%; latency p95 2400 ms; recent release v2.8.1"),
    ("INC-102","search","P2","Indexing backlog above threshold", "Queue depth 12,800; error rate 1.2%; consumer lag 16 min"),
    ("INC-103","notifications","P3","Delayed email delivery", "Delivery success 97.2%; provider latency p95 810 ms"),
    ("INC-104","identity","P1","Authentication unavailable", "Login errors 31%; p95 1900 ms; multiple regions affected"),
    ("INC-105","catalog","P2","Cache hit rate degraded", "Cache hit rate 42%; database CPU 77%; p95 1200 ms"),
    ("INC-106","billing","P3","Scheduled reconciliation overdue", "Batch delay 22 min; no customer-facing errors"),
]
class Conflict(Exception): pass
class Missing(Exception): pass

def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=False)

@contextmanager
def connect():
    DB.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(DB,timeout=15,isolation_level=None)
    db.row_factory=sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA busy_timeout=15000")
    db.execute("PRAGMA journal_mode=WAL")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS incidents(
      id TEXT PRIMARY KEY,service TEXT NOT NULL,severity TEXT NOT NULL CHECK(severity IN ('P1','P2','P3')),
      summary TEXT NOT NULL,telemetry TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'open',
      version INTEGER NOT NULL DEFAULT 1,updated_at REAL NOT NULL);
    CREATE TABLE IF NOT EXISTS runs(
      id TEXT PRIMARY KEY,incident TEXT NOT NULL REFERENCES incidents(id),mode TEXT NOT NULL,
      actor TEXT NOT NULL,created_at REAL NOT NULL,elapsed_ms INTEGER NOT NULL,
      trace TEXT NOT NULL,error TEXT,proposal TEXT);
    CREATE TABLE IF NOT EXISTS proposals(
      id TEXT PRIMARY KEY,incident TEXT NOT NULL REFERENCES incidents(id),incident_version INTEGER NOT NULL,
      action TEXT NOT NULL CHECK(action IN ('escalate','investigate')),reason TEXT NOT NULL,
      state TEXT NOT NULL DEFAULT 'pending',created_at REAL NOT NULL,expires_at REAL NOT NULL,
      actor TEXT NOT NULL,decided_by TEXT,decided_at REAL,run_id TEXT NOT NULL REFERENCES runs(id));
    CREATE UNIQUE INDEX IF NOT EXISTS one_pending ON proposals(incident) WHERE state='pending';
    CREATE TABLE IF NOT EXISTS audit(
      seq INTEGER PRIMARY KEY AUTOINCREMENT,ts REAL NOT NULL,actor TEXT NOT NULL,event TEXT NOT NULL,
      entity TEXT NOT NULL,detail TEXT NOT NULL,prev_hash TEXT NOT NULL,hash TEXT NOT NULL);
    """)
    try: yield db
    finally: db.close()

@contextmanager
def transaction(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.execute("COMMIT")
    except BaseException:
        db.execute("ROLLBACK")
        raise

def append_audit(db,actor,event,entity,detail):
    ts=time.time()
    prior=db.execute("SELECT hash FROM audit ORDER BY seq DESC LIMIT 1").fetchone()
    prev=prior["hash"] if prior else "0"*64
    data={"ts":ts,"actor":actor,"event":event,"entity":entity,"detail":detail,"prev_hash":prev}
    digest=hashlib.sha256(canonical(data).encode()).hexdigest()
    db.execute("INSERT INTO audit(ts,actor,event,entity,detail,prev_hash,hash) VALUES(?,?,?,?,?,?,?)",
        (ts,actor,event,entity,canonical(detail),prev,digest))

def seed(actor="analyst"):
    with connect() as db,transaction(db):
        count=0
        for item in DEMO:
            count+=db.execute("INSERT OR IGNORE INTO incidents(id,service,severity,summary,telemetry,updated_at) VALUES(?,?,?,?,?,?)",
                (*item,time.time())).rowcount
        if count: append_audit(db,actor,"demo_seeded","workspace",{"created":count})
    return count

def lookup(id):
    with connect() as db:
        row=db.execute("SELECT * FROM incidents WHERE id=?",(id,)).fetchone()
        return dict(row) if row else None

def expire(db,now):
    rows=db.execute("SELECT id FROM proposals WHERE state='pending' AND expires_at<=?",(now,)).fetchall()
    for r in rows:
        db.execute("UPDATE proposals SET state='expired' WHERE id=?",(r["id"],))
        append_audit(db,"system","expired",r["id"],{})

def record_failure(id,mode,actor,trace,error,ms):
    rid=uuid.uuid4().hex[:16]
    with connect() as db,transaction(db):
        if not db.execute("SELECT 1 FROM incidents WHERE id=?",(id,)).fetchone(): return None
        db.execute("INSERT INTO runs VALUES(?,?,?,?,?,?,?,?,?)",(rid,id,mode,actor,time.time(),ms,canonical(trace),error,None))
        append_audit(db,actor,"triage_failed",rid,{"incident":id,"error":error})
    return rid

def propose(incident,mode,actor,action,reason,trace,elapsed_ms,ttl=900):
    rid,pid=uuid.uuid4().hex[:16],uuid.uuid4().hex[:16]
    with connect() as db,transaction(db):
        now=time.time(); expire(db,now)
        current=db.execute("SELECT * FROM incidents WHERE id=?",(incident["id"],)).fetchone()
        if not current: raise Missing("Incident not found")
        if current["version"]!=incident["version"] or current["status"]!="open":
            raise Conflict("Incident changed or has already been handled; refresh")
        if current["severity"]=="P1" and action!="escalate":
            raise Conflict("P1 must escalate")
        existing=db.execute("SELECT * FROM proposals WHERE incident=? AND state='pending'",(incident["id"],)).fetchone()
        if existing: raise Conflict("A pending proposal already exists")
        db.execute("INSERT INTO runs VALUES(?,?,?,?,?,?,?,?,?)",(rid,incident["id"],mode,actor,now,elapsed_ms,canonical(trace),None,pid))
        db.execute("INSERT INTO proposals(id,incident,incident_version,action,reason,created_at,expires_at,actor,run_id) VALUES(?,?,?,?,?,?,?,?,?)",
            (pid,incident["id"],incident["version"],action,reason,now,now+ttl,actor,rid))
        append_audit(db,actor,"proposed",pid,{"incident":incident["id"],"action":action,"run_id":rid})
        return dict(db.execute("SELECT * FROM proposals WHERE id=?",(pid,)).fetchone())

def decide(pid, decision, actor):
    if decision not in {"approve","reject"}: raise ValueError("Invalid decision")
    with connect() as db,transaction(db):
        now=time.time();expire(db,now)
        row=db.execute("SELECT * FROM proposals WHERE id=?",(pid,)).fetchone()
        if not row: raise Missing("Proposal not found")
        if row["state"]!="pending":
            return {"proposal":dict(row),"changed":False}
        state="approved" if decision=="approve" else "rejected"
        if decision=="approve":
            target="escalated" if row["action"]=="escalate" else "investigating"
            cur=db.execute("UPDATE incidents SET status=?,version=version+1,updated_at=? WHERE id=? AND version=? AND status='open' AND (severity!='P1' OR ?='escalate')",
                (target,now,row["incident"],row["incident_version"],row["action"]))
            if cur.rowcount!=1: state="stale"
        db.execute("UPDATE proposals SET state=?,decided_by=?,decided_at=? WHERE id=?",(state,actor,now,pid))
        append_audit(db,actor,state,pid,{"incident":row["incident"],"action":row["action"]})
        return {"proposal":dict(db.execute("SELECT * FROM proposals WHERE id=?",(pid,)).fetchone()),"changed":True}

def verify_audit(rows):
    prev="0"*64
    for row in rows:
        try:
            data={k:row[k] for k in ("ts","actor","event","entity","prev_hash")}
            data["detail"]=json.loads(row["detail"])
            expected=hashlib.sha256(canonical(data).encode()).hexdigest()
            if row["prev_hash"]!=prev or row["hash"]!=expected: return False
            prev=row["hash"]
        except (KeyError,ValueError,TypeError):return False
    return True

def snapshot():
    with connect() as db,transaction(db):
        expire(db,time.time())
        incidents=[dict(x) for x in db.execute("SELECT * FROM incidents ORDER BY severity,id")]
        proposals=[dict(x) for x in db.execute("SELECT * FROM proposals ORDER BY created_at DESC LIMIT 100")]
        runs=[dict(x) for x in db.execute("SELECT * FROM runs ORDER BY created_at DESC LIMIT 100")]
        events=[dict(x) for x in db.execute("SELECT * FROM audit ORDER BY seq")]
        valid=verify_audit(events)
        for r in runs:r["trace"]=json.loads(r["trace"])
        audit=events[-100:][::-1]
        for a in audit:a["detail"]=json.loads(a["detail"])
    stats={"open":sum(i["status"]=="open" for i in incidents),"critical":sum(i["severity"]=="P1" and i["status"]=="open" for i in incidents),
           "pending":sum(p["state"]=="pending" for p in proposals),"runs":len(runs),"audit_valid":valid,
           "tool_calls":sum(len(r["trace"]["tools"]) for r in runs),"failed_runs":sum(r["error"] is not None for r in runs)}
    return {"incidents":incidents,"proposals":proposals,"runs":runs,"audit":audit,"stats":stats}
