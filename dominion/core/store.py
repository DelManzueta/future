"""Atomic append-only event journal and durable paper runtime state."""
import json
import sqlite3
from pathlib import Path
from .contracts import canonical,digest
from .runtime import initial_state,step,report

SCHEMA="""
CREATE TABLE IF NOT EXISTS metadata(id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS state(id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS journal(
 seq INTEGER PRIMARY KEY, quote_id TEXT NOT NULL UNIQUE, body TEXT NOT NULL,
 previous_hash TEXT NOT NULL, event_hash TEXT NOT NULL, state_hash TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS incidents(id INTEGER PRIMARY KEY, at TEXT NOT NULL, message TEXT NOT NULL);
"""
class RuntimeStore:
    def __init__(self,path,policy,mode):
        if mode not in ("demo","replay","prospective_paper"):
            raise ValueError("Unsupported runtime mode")
        self.policy=policy
        self.mode=mode
        if path!=":memory:":
            Path(path).parent.mkdir(parents=True,exist_ok=True)
        self.db=sqlite3.connect(path,timeout=10,isolation_level=None)
        self.db.row_factory=sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript(SCHEMA)
        self.db.execute("BEGIN IMMEDIATE")
        try:
            meta={"schema":1,"mode":mode,"policy":policy.record(),"policy_hash":policy.fingerprint}
            self.db.execute("INSERT OR IGNORE INTO metadata VALUES(1,?)",(canonical(meta),))
            if json.loads(self.db.execute("SELECT body FROM metadata WHERE id=1").fetchone()[0])!=meta:
                raise ValueError("Database mode or policy differs; choose a new database")
            self.db.execute("INSERT OR IGNORE INTO state VALUES(1,?)",(canonical(initial_state(policy)),))
            self.db.commit()
        except BaseException:
            self.db.rollback()
            self.db.close()
            raise
    def close(self):
        self.db.close()
    def __enter__(self): return self
    def __exit__(self,*args): self.close()
    def state(self):
        return json.loads(self.db.execute("SELECT body FROM state WHERE id=1").fetchone()[0])
    def ingest(self,q):
        if (self.mode=="demo")!=q.synthetic:
            raise ValueError("Demo and external data databases are separate")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            existing=self.db.execute("SELECT body FROM journal WHERE quote_id=?",(q.id,)).fetchone()
            if existing:
                if json.loads(existing[0])["quote"]!=q.record():
                    raise ValueError("Conflicting duplicate quote ID")
                self.db.commit()
                return False
            s=self.state()
            last=self.db.execute("SELECT seq,event_hash,state_hash FROM journal ORDER BY seq DESC LIMIT 1").fetchone()
            if last and last["state_hash"]!=digest(s):
                raise ValueError("State digest mismatch; audit required")
            seq=last["seq"]+1 if last else 1
            prev=last["event_hash"] if last else "GENESIS"
            events=step(s,q,self.policy)
            body={"quote":q.record(),"events":events}
            sh=digest(s)
            eh=digest([seq,prev,body,sh])
            self.db.execute("INSERT INTO journal VALUES(?,?,?,?,?,?)",(seq,q.id,canonical(body),prev,eh,sh))
            self.db.execute("UPDATE state SET body=? WHERE id=1",(canonical(s),))
            self.db.commit()
            return True
        except BaseException:
            self.db.rollback()
            raise
    def incident(self,at,message):
        self.db.execute("INSERT INTO incidents(at,message) VALUES(?,?)",(at,message[:500]))
    def summary(self):
        incidents=[dict(r) for r in self.db.execute("SELECT at,message FROM incidents ORDER BY id DESC LIMIT 20")]
        return report(self.state(),self.policy)|{"run_mode":self.mode,"recent_incidents":incidents}
