"""SQLite persistence, idempotent jobs, leases and point-in-time reads."""
import json
import sqlite3
import uuid
from datetime import datetime, timedelta
from .providers import stamp

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs(
 id TEXT PRIMARY KEY, role TEXT NOT NULL, due TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'queued', token TEXT, expires TEXT,
 attempts INTEGER NOT NULL DEFAULT 0, error TEXT
);
CREATE TABLE IF NOT EXISTS evidence(
 id TEXT PRIMARY KEY, available_at TEXT NOT NULL, body TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reports(
 job_id TEXT PRIMARY KEY, cutoff TEXT NOT NULL, body TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS inbox(
 recipient TEXT NOT NULL, job_id TEXT NOT NULL, cutoff TEXT NOT NULL,
 PRIMARY KEY(recipient,job_id), FOREIGN KEY(job_id) REFERENCES reports(job_id)
);
CREATE TABLE IF NOT EXISTS coverage(
 job_id TEXT PRIMARY KEY, role TEXT NOT NULL, checked_at TEXT NOT NULL, body TEXT NOT NULL
);
"""

class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path, timeout=10, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript(SCHEMA)
    def close(self):
        self.db.close()
    def enqueue(self, job_id, role, due):
        self.db.execute("INSERT OR IGNORE INTO jobs(id,role,due) VALUES(?,?,?)", (job_id, role, stamp(due)))
    def claim(self, at):
        at = stamp(at)
        self.db.execute("BEGIN IMMEDIATE")
        try:
            self.db.execute("UPDATE jobs SET status='failed',error='lease retries exhausted' WHERE status='running' AND expires<=? AND attempts>=3", (at,))
            row = self.db.execute("""SELECT * FROM jobs WHERE due<=? AND attempts<3 AND
                (status='queued' OR (status='running' AND expires<=?)) ORDER BY due,id LIMIT 1""", (at,at)).fetchone()
            if row is None:
                self.db.commit()
                return None
            token = uuid.uuid4().hex
            expiry = (datetime.fromisoformat(at) + timedelta(minutes=10)).isoformat()
            self.db.execute("UPDATE jobs SET status='running',token=?,expires=?,attempts=attempts+1 WHERE id=?", (token,expiry,row["id"]))
            self.db.commit()
            return dict(row) | {"token":token, "expires":expiry}
        except BaseException:
            self.db.rollback()
            raise
    def finish(self, job, at, rows=(), errors=(), report=None, follow=False):
        at = stamp(at)
        self.db.execute("BEGIN IMMEDIATE")
        try:
            current = self.db.execute("SELECT * FROM jobs WHERE id=?", (job["id"],)).fetchone()
            if current is None or current["status"] != "running" or current["token"] != job["token"] or current["expires"] <= at:
                raise ValueError("Job lease is no longer valid")
            added = 0
            for row in rows:
                available = stamp(row["available_at"])
                received = stamp(row["received_at"])
                published = stamp(row["published_at"]) if row["published_at"] else received
                if not published <= received == available <= at:
                    raise ValueError("Invalid evidence availability")
                cur = self.db.execute("INSERT OR IGNORE INTO evidence VALUES(?,?,?)", (row["id"],available,json.dumps(row,allow_nan=False)))
                added += cur.rowcount
            if report is not None:
                if stamp(report["cutoff"]) > at:
                    raise ValueError("Report cutoff is in the future")
                self.db.execute("INSERT INTO reports VALUES(?,?,?)", (job["id"],report["cutoff"],json.dumps(report,allow_nan=False)))
                if job["role"] == "validator" and not report["synthetic"]:
                    for recipient in ("crypto", "stocks"):
                        self.db.execute("INSERT INTO inbox VALUES(?,?,?)", (recipient,job["id"],report["cutoff"]))
            self.db.execute("INSERT INTO coverage VALUES(?,?,?,?)", (job["id"],job["role"],at,json.dumps({"new_records":added,"records":len(rows),"issues":list(errors)})))
            self.db.execute("UPDATE jobs SET status=?,error=? WHERE id=?", ("failed" if errors and not rows and report is None else "done", "; ".join(errors)[:1000] or None, job["id"]))
            if added and follow:
                self.enqueue("investigate:"+job["id"], "quant", at)
            if report is not None and job["role"] == "quant":
                self.enqueue("validate:"+job["id"], "validator", at)
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise
    def read(self, cutoff, start=None):
        query = "SELECT body FROM evidence WHERE available_at<=?"
        args = [stamp(cutoff)]
        if start is not None:
            query += " AND available_at>=?"
            args.append(stamp(start))
        return [json.loads(r["body"]) for r in self.db.execute(query+" ORDER BY available_at,id",args)]
    def coverage(self, cutoff):
        result = {}
        for row in self.db.execute("SELECT * FROM coverage WHERE checked_at<=? ORDER BY checked_at,job_id",(stamp(cutoff),)):
            result[row["role"]] = {"checked_at":row["checked_at"], **json.loads(row["body"])}
        return result
    def latest_report(self):
        row = self.db.execute("SELECT body FROM reports WHERE job_id IN (SELECT id FROM jobs WHERE role='validator') ORDER BY cutoff DESC,job_id DESC LIMIT 1").fetchone()
        return json.loads(row["body"]) if row else None

    def inbox(self, recipient, cutoff):
        if recipient not in ("crypto","stocks"):
            raise ValueError("Unknown department")
        return [dict(job_id=r["job_id"], report=json.loads(r["body"])) for r in self.db.execute(
            "SELECT i.job_id,r.body FROM inbox i JOIN reports r ON r.job_id=i.job_id WHERE i.recipient=? AND i.cutoff<=? ORDER BY i.cutoff DESC,i.job_id DESC LIMIT 20",
            (recipient,stamp(cutoff)))]
