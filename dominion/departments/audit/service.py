"""Independent cash/inventory reconciliation plus deterministic journal verification."""
import json
from decimal import Decimal as D
from dominion.core.contracts import Quote,digest,AGENTS,ZERO
from dominion.core.runtime import initial_state,step
from dominion.departments.risk.service import seconds

def verify(store):
    policy=store.policy
    expected=initial_state(policy)
    cash={a:D(v["cash"]) for a,v in expected["accounts"].items()}
    holdings={a:{} for a in AGENTS}
    fees={a:ZERO for a in AGENTS}
    previous="GENESIS"
    seq=0; fills=0
    for r in store.db.execute("SELECT * FROM journal ORDER BY seq"):
        seq+=1
        body=json.loads(r["body"])
        if r["seq"]!=seq or r["previous_hash"]!=previous or r["event_hash"]!=digest([seq,previous,body,r["state_hash"]]):
            raise ValueError(f"Broken journal chain at {seq}")
        q=Quote.parse(body["quote"])
        if r["quote_id"]!=q.id:
            raise ValueError("Quote identity mismatch")
        bids,asks=q.bid_size,q.ask_size
        for e in body["events"]:
            if e["kind"]!="execution" or e["status"] not in ("filled","partial_ioc"):
                continue
            fills+=1
            a=e["agent"]; s=e["symbol"]; i=e["intent"]
            qty,price,value,fee=(D(e[k]) for k in ("qty","price","notional","fee"))
            if (s!=q.symbol or e["quote_id"]!=q.id or e["at"]!=q.at or i["agent"]!=a or i["symbol"]!=s
                or i["side"]!=e["side"] or i["evidence_id"]==q.id or qty<=0 or qty>D(i["quantity"])
                or not policy.latency_seconds<=seconds(q.at,i["created_at"])<=policy.intent_ttl_seconds
                or qty*price!=value or value*policy.fee!=fee):
                raise ValueError("Invalid fill arithmetic or evidence")
            prior=holdings[a].get(s,ZERO)
            if e["side"]=="buy":
                if price!=q.ask*(1+policy.slippage) or qty>asks:
                    raise ValueError("Invalid buy fill")
                asks-=qty
                cash[a]-=value+fee
                holdings[a][s]=prior+qty
            elif e["side"]=="sell":
                if price!=q.bid*(1-policy.slippage) or qty>bids or qty>prior:
                    raise ValueError("Invalid sell fill")
                bids-=qty
                cash[a]+=value-fee
                holdings[a][s]=prior-qty
            else:
                raise ValueError("Invalid side")
            if cash[a]<0: raise ValueError("Negative cash")
            fees[a]+=fee
        events=step(expected,q,policy)
        if events!=body["events"] or digest(expected)!=r["state_hash"]:
            raise ValueError(f"Replay divergence at {seq}")
        previous=r["event_hash"]
    actual=store.state()
    if digest(actual)!=digest(expected):
        raise ValueError("Final state mismatch")
    for a,account in actual["accounts"].items():
        positions={s:D(p["qty"]) for s,p in account["positions"].items()}
        if (cash[a]!=D(account["cash"]) or fees[a]!=D(account["fees"]) or
            positions!={s:v for s,v in holdings[a].items() if v}):
            raise ValueError("Independent ledger reconciliation failed")
    return {"status":"PASS","journal_events":seq,"reconciled_fills":fills,
            "last_hash":previous,"limitations":"Local hash chain detects inconsistent edits; not an externally signed audit."}
