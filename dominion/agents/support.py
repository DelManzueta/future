"""Support agent: inspect synchronized capture health and audit paper scenarios."""
import argparse
import hashlib
import json
import sqlite3
from collections import Counter
from decimal import Decimal as D, DecimalException
from pathlib import Path

from dominion.market_data.book_health import Book
from dominion.simulation.paper_pair import Scenario

CONTRACT = (Path(__file__).resolve().parents[1] / "contracts" / "eval_contract.json")
VENUES = ("coinbase","gemini")


def inspect(path):
    contract = json.loads(CONTRACT.read_text())
    digest = hashlib.sha256(CONTRACT.read_bytes()).hexdigest()
    books = {v:Book(v) for v in VENUES}
    sessions, blocked = {}, set()
    counts = Counter()
    scenarios = [Scenario(contract,ms) for ms in contract["latencies_ms"]]
    age = contract["max_book_age_ms"] * 1_000_000
    first = prev = prev_wall = None
    coverage = 0
    stopped = False
    mark = None
    db = sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)
    try:
        for now,wall,venue,session,kind,raw in db.execute("select ns,utc_ns,venue,session,kind,raw from frames order by id"):
            if first is None:
                if kind != "start" or raw != digest:
                    raise ValueError("Capture start or contract hash mismatch")
                first = prev = now
                prev_wall = wall
            if now < prev or stopped:
                raise ValueError("Invalid capture ordering")
            if abs((wall-prev_wall)-(now-prev)) > 2_000_000_000:
                counts["clock_discontinuities"] += 1
                for v,b in books.items():
                    b.reset()
                    blocked.add((v,sessions.get(v)))
            stamps = [b.at for b in books.values()]
            if None not in stamps:
                coverage += max(0,min(now,min(stamps)+age)-prev)
            # Due orders consume the state known before the next recorded frame.
            for sim in scenarios:
                sim.advance(now,books,age)
            prev, prev_wall = now,wall
            if venue == "system":
                stopped = kind == "stop"
                continue
            b = books[venue]
            if kind in ("connect","disconnect"):
                counts[f"{venue}_{kind}"] += 1
                b.reset()
                sessions[venue] = session
                if kind=="disconnect":
                    blocked.add((venue,session))
                continue
            if kind != "frame" or session != sessions.get(venue) or (venue,session) in blocked:
                continue
            try:
                changed = b.apply(raw,now)
            except (ValueError,KeyError,TypeError,DecimalException):
                counts[f"{venue}_invalid"] += 1
                blocked.add((venue,session))
                b.reset()
                continue
            if not changed:
                continue
            counts[f"{venue}_updates"] += 1
            if all(book.at is not None and now-book.at <= age for book in books.values()):
                mark = sum((max(book.bids)+min(book.asks))/2 for book in books.values())/2
                for sim in scenarios:
                    sim.observe(now,books,mark)
    finally:
        db.close()
    if first is None:
        raise ValueError("Empty capture")
    duration = prev-first
    fraction = D(coverage)/duration if duration else D(0)
    integrity = (stopped and fraction >= D(contract["minimum_dual_coverage"]) and
                 duration >= contract["evaluation_days"]*86400*10**9 and not counts["clock_discontinuities"])
    reports = [s.summary(mark) for s in scenarios]
    verdict = "inconclusive"
    if integrity and mark is not None:
        base = next(s for s in reports if s["latency_ms"] == contract["base_latency_ms"])
        slow = max(reports,key=lambda s:s["latency_ms"])
        if (base["halt"] or base["pending"] or base["paired"] < contract["minimum_pairs"]
                or base["excess_vs_hold"] <= 0 or slow["excess_vs_hold"] < base["excess_vs_hold"]/2):
            verdict = "shelve under modeled execution"
        else:
            verdict = "requires independent stress and concentration review"
    return dict(verdict=verdict,duration_seconds=duration/1e9,dual_trusted_pct=round(float(fraction*100),3),
                clean_stop=stopped,diagnostics=dict(counts),
                evidence="review frozen-window evidence" if integrity else "inconclusive",
                scenarios=reports)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture",type=Path)
    print(json.dumps(inspect(parser.parse_args().capture),indent=2,default=str))
