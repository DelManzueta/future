"""Dominion integrated local paper runtime and operator controls."""
import argparse
import json
import sys
import time
from decimal import Decimal
from pathlib import Path
from .core.contracts import Policy, Quote, UNIVERSE, utc
from .core.store import RuntimeStore
from .core.fixtures import quotes as fixtures
from .departments.audit.service import verify
from .departments.operations.service import doctor
from .departments.operations.feeds import fetch_quote
from .departments.quant_rd.service import evaluate
from .departments.stocks.service import status as stocks_status

HOME=Path.home()/".dominion"

def output(x):
    print(json.dumps(x,indent=2,default=str),flush=True)

def read_quotes(path):
    with path.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                if len(line)>65536:
                    raise ValueError("Oversized quote line")
                yield Quote.parse(json.loads(line))

def run_replay(quotes,policy):
    quotes=list(quotes)
    mode="demo" if quotes and quotes[0].synthetic else "replay"
    with RuntimeStore(":memory:",policy,mode) as s:
        for q in quotes: s.ingest(q)
        return s.summary()|{"audit":verify(s)}

def inbox(path):
    if not path.exists():
        return {"status":"research_not_started","crypto_reports":0,"stocks_reports":0}
    import sqlite3
    # Read only; do not create or change a research database from this runtime.
    with sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True) as db:
        counts=dict(db.execute("SELECT recipient,count(*) FROM inbox WHERE cutoff<=? GROUP BY recipient",(utc(),)))
    return {"status":"available","crypto_reports":counts.get("crypto",0),"stocks_reports":counts.get("stocks",0)}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("command",choices=("doctor","demo","replay","quant","worker","report","audit","status"))
    p.add_argument("--db",type=Path)
    p.add_argument("--input",type=Path)
    p.add_argument("--research-db",type=Path,default=HOME/"research.sqlite")
    p.add_argument("--mode",choices=("replay","prospective_paper"),default="replay")
    p.add_argument("--cycles",type=int,default=0,help="Worker cycles; 0 runs until Ctrl+C")
    p.add_argument("--interval",type=int,default=30,help="Seconds between worker cycles, minimum 15")
    args=p.parse_args()
    if args.cycles<0 or args.interval<15:
        p.error("Invalid cycles or interval")
    policy=Policy()
    mode="prospective_paper" if args.command=="worker" else args.mode
    path=args.db or HOME/("paper.sqlite" if mode=="prospective_paper" else "replay.sqlite")
    if args.command=="doctor":
        output(doctor(path)); return
    if args.command=="demo":
        output(run_replay(fixtures(),policy)); return
    if args.command=="status":
        research=inbox(args.research_db)
        output({"research":research,"stocks":stocks_status(research["stocks_reports"]),
                "crypto":{"mode":"experimental_paper_only","provider":"coinbase_exchange_l1"},
                "operations":doctor(path)}); return
    if args.command in ("replay","quant") and args.input is None:
        p.error("--input JSONL required; use demo for synthetic example")
    if args.command=="quant":
        rows=list(read_quotes(args.input))
        if any(q.at>utc() for q in rows):
            raise ValueError("Future observations not permitted")
        output(evaluate(rows,run_replay)); return
    if args.command in ("report","audit") and not path.exists():
        p.error("Database does not exist; run replay or worker first")
    with RuntimeStore(path,policy,mode) as store:
        if args.command=="report":
            output(store.summary())
        elif args.command=="audit":
            output(verify(store))
        elif args.command=="replay":
            if mode!="replay": p.error("Replay requires replay mode")
            for q in read_quotes(args.input):
                if q.at>utc(): raise ValueError("Future observations not permitted")
                store.ingest(q)
            output(store.summary()|{"audit":verify(store)})
        elif args.command=="worker":
            cycles=0
            while not args.cycles or cycles<args.cycles:
                for s in UNIVERSE:
                    try:
                        q=fetch_quote(s)
                    except (OSError,ValueError,KeyError,IndexError,TypeError,ArithmeticError) as exc:
                        store.incident(utc(),f"{s}: {type(exc).__name__}: feed unavailable or invalid")
                        time.sleep(1)
                        continue
                    # Never suppress accounting, ordering or database errors as a feed outage.
                    store.ingest(q)
                    time.sleep(1)
                cycles+=1
                state=store.summary()
                output({"cycle":cycles,"as_of":state["as_of"],"quotes":state["quotes"],"fills":state["fills"],
                        "equity":state["equity"],"recent_incidents":state["recent_incidents"][:3],"mode":"paper_only"})
                if not args.cycles or cycles<args.cycles: time.sleep(args.interval)

if __name__=="__main__":
    try: main()
    except KeyboardInterrupt: print("Stopped; committed observations are preserved.",file=sys.stderr)
    except (ValueError,OSError,ArithmeticError,KeyError,TypeError) as exc:
        sys.exit(f"Dominion stopped: {exc}")
