"""Deterministic paper-only event loop. All decisions use previously received quotes."""
from dataclasses import replace
from decimal import Decimal as D
from .contracts import AGENTS, ZERO, Intent, quantity
from dominion.departments.portfolio.service import initial, update_marks, position, equity
from dominion.departments.risk.service import monitor, seconds
from dominion.departments.execution.service import execute
from dominion.departments.crypto.strategies import propose
from dominion.departments.evolution.service import leaderboard
from dominion.departments.portfolio.allocation import recommend

def initial_state(policy):
    return initial(policy)|{"marks":{},"history":{},"pending":{},"last_at":None,"quotes":0,
                            "fills":0,"rejections":0,"synthetic":None,"halted":False}

def step(state,q,policy):
    """Mutate a transaction-local state. One observation and its outcomes commit together."""
    if state["last_at"] is not None and q.at<state["last_at"]:
        raise ValueError("Nonchronological quote")
    if state["synthetic"] is not None and state["synthetic"]!=q.synthetic:
        raise ValueError("Cannot mix fixture and external quotes")
    state["synthetic"]=q.synthetic
    old=state["marks"].get(q.symbol)
    if old and q.at<=old["at"]:
        raise ValueError("Symbol timestamps must strictly increase")
    events=[]
    # Establish a day's opening equity before applying the first new-day mark.
    for a in state["accounts"].values():
        if a["day"]!=q.at[:10]:
            a["day"]=q.at[:10]
            a["day_open"]=str(equity(a,state["marks"]))
    update_marks(state,q)
    monitor(state,policy)
    state["last_at"]=q.at
    state["quotes"]+=1
    hist=state["history"].setdefault(q.symbol,[])
    if old and seconds(q.at,old["at"])>policy.max_quote_gap_seconds:
        hist.clear()
        events.append({"kind":"gap","symbol":q.symbol,"at":q.at})
    hist.append({"id":q.id,"at":q.at,"mid":str(q.mid)})
    del hist[:-6]
    available_bid,available_ask=q.bid_size,q.ask_size
    for agent in sorted(state["pending"]):
        intent=Intent.parse(state["pending"][agent])
        elapsed=seconds(q.at,intent.created_at)
        if elapsed>policy.intent_ttl_seconds:
            events.append({"kind":"intent_expired","intent":intent.record(),"at":q.at})
            state["pending"].pop(agent)
            state["rejections"]+=1
            continue
        if intent.symbol!=q.symbol or elapsed<policy.latency_seconds:
            continue
        # One displayed top-of-book size is shared by all paper agents.
        if (intent.side=="buy" and available_ask<=0) or (intent.side=="sell" and available_bid<=0):
            result={"agent":agent,"symbol":q.symbol,"intent":intent.record(),"quote_id":q.id,
                    "at":q.at,"status":"rejected","reason":"displayed_liquidity_consumed"}
        else:
            result=execute(state,intent,replace(q,bid_size=available_bid,ask_size=available_ask),policy)
        if result["status"] in ("filled","partial_ioc"):
            state["fills"]+=1
            if result["side"]=="buy":
                available_ask-=D(result["qty"])
            else:
                available_bid-=D(result["qty"])
        else:
            state["rejections"]+=1
        events.append({"kind":"execution",**result})
        state["pending"].pop(agent)
    # Include trading friction in post-fill monitoring.
    update_marks(state,q)
    monitor(state,policy)
    for agent,strategy in AGENTS.items():
        if agent in state["pending"]:
            continue
        a=state["accounts"][agent]
        p=position(a,q.symbol)
        # Try to exit after 30 minutes or at the next observed UTC day. No guarantee of a fill.
        if D(p["qty"])>0 and p.get("opened_at") and (
            seconds(q.at,p["opened_at"])>=1800 or p["opened_at"][:10]!=q.at[:10]):
            intent=Intent(agent,q.symbol,"sell",D(p["qty"]),q.at,q.id,"time_exit")
        else:
            intent=propose(agent,strategy,state,q,policy)
        if intent:
            state["pending"][agent]=intent.record()
            events.append({"kind":"proposal","intent":intent.record()})
    return events

def report(state,policy):
    from dominion.departments.portfolio.service import total_equity,total_exposure
    rows=leaderboard(state)
    return {"mode":"paper_only","synthetic":state["synthetic"],"as_of":state["last_at"],
            "quotes":state["quotes"],"fills":state["fills"],"rejections":state["rejections"],
            "equity":str(total_equity(state)),"exposure":str(total_exposure(state)),
            "reserve":state["reserve"],"accounts":state["accounts"],"pending":state["pending"],
            "leaderboard":rows,"allocation":recommend(rows,policy),
            "policy_hash":policy.fingerprint,"live_execution":False,
            "limitations":["Modeled IOC at displayed top-of-book; no queue priority, market impact or actual fills",
                           "All desks are experimental; no live or automatic strategy promotion",
                           "Rank, hierarchy and allocation outputs are proposals, not active changes",
                           "Unobserved quotes can prevent exits; held positions marked at last observed bid"]}
