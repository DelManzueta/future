"""Scheduled roles, deterministic analysis and evidence-linked research publication."""
from datetime import datetime, timedelta, timezone
from . import providers
from .roles import ROLES, SYMBOLS

COLLECTORS = ("market", "news", "web", "social")

def schedule(store, at):
    moment = datetime.fromisoformat(providers.stamp(at))
    for role, spec in ROLES.items():
        slot = int(moment.timestamp()) // spec.cadence_seconds
        store.enqueue(f"{role}:{slot}", role, at)

def analyze(rows, cutoff, coverage, validated=False):
    cutoff = providers.stamp(cutoff)
    rows = sorted((r for r in rows if providers.stamp(r["available_at"]) <= cutoff), key=lambda r:(r["available_at"],r["id"]))
    market = {}
    headlines, web_changes, social = [], [], {}
    for r in rows:
        p = r["payload"]
        if r["kind"] == "market":
            if datetime.fromisoformat(cutoff)-datetime.fromisoformat(r["available_at"]) <= timedelta(minutes=15):
                market[p["symbol"]] = r
        elif r["kind"] == "news":
            headlines.append(r)
        elif r["kind"] == "web":
            web_changes.append(r)
        elif r["kind"] == "social":
            if datetime.fromisoformat(cutoff)-datetime.fromisoformat(r["available_at"]) <= timedelta(minutes=45):
                social[(r["publisher"],p["symbol"])] = r
    moves = []
    for symbol, r in sorted(market.items()):
        p = r["payload"]
        if abs(p["change_24h_pct"]) >= 3:
            moves.append({"symbol":symbol,"observed_24h_change_pct":p["change_24h_pct"],
                          "evidence_ids":[r["id"]],
                          "hypothesis":"Investigate unusual price movement; cause and predictability unverified"})
    publishers = sorted({r["publisher"] for r in rows})
    return {"status":"research_only", "stage":"validated_structure" if validated else "hypothesis",
            "cutoff":cutoff,"synthetic":any(r["synthetic"] for r in rows),
            "coverage":coverage,"market_symbols":sorted(market),
            "missing_market_symbols":sorted(set(SYMBOLS)-set(market)),
            "publishers":publishers,"market":[{"evidence_id":r["id"],**r["payload"]} for r in market.values()],
            "hypotheses":moves,"news":[{"evidence_id":r["id"],**r["payload"]} for r in headlines[-25:]],
            "web":[{"evidence_id":r["id"],**r["payload"]} for r in web_changes[-5:]],
            "social":[{"evidence_id":r["id"],**r["payload"]} for r in list(social.values())[-30:]],
            "evidence":[{"id":r["id"],"publisher":r["publisher"],"url":r["url"],"available_at":r["available_at"]} for r in rows],
            "recipients":["crypto","stocks"],"trade_authorized":False,
            "limitations":["3% absolute move is an uncalibrated investigation trigger, not a trading signal",
                           "Sources sharing a publisher are not independent; no causal attribution established",
                           "Social data is a nonrepresentative authorized sample; stock price coverage not yet connected"]}

def run_one(store, social_path=None, clock=providers.now, collectors=None):
    job = store.claim(clock())
    if not job:
        return False
    role = job["role"]
    if collectors is None:
        collectors = {"market":providers.market,"news":providers.news,"web":providers.web,
                      "social":lambda:providers.social(social_path,clock())}
    try:
        if role in COLLECTORS:
            rows, errors = collectors[role]()
            store.finish(job,clock(),rows,errors,follow=True)
        elif role in ("quant","validator"):
            cutoff = clock()
            start = (datetime.fromisoformat(cutoff)-timedelta(hours=24)).isoformat()
            report = analyze(store.read(cutoff,start),cutoff,store.coverage(cutoff),validated=role=="validator")
            store.finish(job,clock(),report=report)
        else:
            raise ValueError("Unknown research role")
    except Exception as exc:
        # A stale worker is not allowed to overwrite a recovered lease.
        try:
            store.finish(job,clock(),errors=[f"{type(exc).__name__}: research job failed"])
        except ValueError:
            # Lease expired/reclaimed; the next claim will recover it.
            pass
    return True
