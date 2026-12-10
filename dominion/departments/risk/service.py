"""Independent risk gate. No agent/rank can change hard policy."""
from datetime import datetime
from decimal import Decimal as D
from dominion.core.contracts import ZERO, quantity, AGENTS
from dominion.departments.portfolio.service import equity, exposure, total_equity, total_exposure, position

def seconds(a,b):
    return (datetime.fromisoformat(a)-datetime.fromisoformat(b)).total_seconds()

def authorize(state,intent,quote,policy):
    """Returns authorized quantity and explicit reason; called immediately before a modeled fill."""
    if intent.agent not in AGENTS or intent.symbol!=quote.symbol or intent.side not in ("buy","sell"):
        return ZERO,"invalid_intent"
    elapsed=seconds(quote.at,intent.created_at)
    if elapsed<policy.latency_seconds:
        return ZERO,"latency"
    if elapsed>policy.intent_ttl_seconds:
        return ZERO,"expired"
    if intent.evidence_id==quote.id or intent.quantity<=0:
        return ZERO,"invalid_evidence"
    a=state["accounts"][intent.agent]
    if (quote.ask-quote.bid)/quote.mid>policy.max_spread_pct:
        return ZERO,"spread"
    if intent.side=="sell":
        q=quantity(min(intent.quantity,D(position(a,quote.symbol)["qty"]),quote.bid_size))
        return q,"approved_exit" if q else "no_inventory"
    if a["halted"] or state.get("halted",False):
        return ZERO,"halted"
    # A mark is not executable. Refuse new risk while any held asset has an old mark.
    for account in state["accounts"].values():
        for s in account["positions"]:
            m=state["marks"].get(s)
            if not m or seconds(quote.at,m["at"])>policy.quote_max_age_seconds:
                return ZERO,"stale_portfolio_mark"
    value=equity(a,state["marks"])
    day_open=D(a["day_open"])
    if value<=0 or (day_open and value<day_open*(1-policy.max_daily_loss_pct)):
        a["halted"]=True
        return ZERO,"daily_loss"
    if value<D(a["peak"])*(1-policy.max_drawdown_pct):
        a["halted"]=True
        return ZERO,"drawdown"
    if a["positions"]:
        return ZERO,"one_position_limit"
    total=total_equity(state)
    if total<=0:
        return ZERO,"no_equity"
    price=quote.ask*(1+policy.slippage)*(1+policy.fee)
    # Cost caps are conservative against current bid-mark exposure.
    budget=min(D(a["cash"]),value*policy.max_order_pct,
               value*policy.max_agent_exposure_pct-exposure(a,state["marks"]),
               total*policy.max_total_exposure_pct-total_exposure(state))
    q=quantity(min(intent.quantity,quote.ask_size,max(ZERO,budget)/price))
    if q*price<policy.min_order_usd:
        return ZERO,"minimum_or_cap"
    return q,"approved"

def monitor(state,policy):
    for a in state["accounts"].values():
        value=equity(a,state["marks"]); day=D(a["day_open"])
        if value<D(a["peak"])*(1-policy.max_drawdown_pct) or (day and value<day*(1-policy.max_daily_loss_pct)):
            a["halted"]=True
