"""Three experimental intraday strategy desks. Decisions use observed mids only."""
from decimal import Decimal as D
from dominion.core.contracts import Intent, quantity
from dominion.departments.portfolio.service import position, equity

def signals(strategy,history,evidence_scale=D(1)):
    if len(history)<6:
        return False,False
    cur=history[-1]; prior=history[:-1]
    if strategy=="momentum":
        move=cur/prior[-3]-1
        return move>D("0.003")*evidence_scale,move<-D("0.002")
    if strategy=="breakout":
        return cur>max(prior[-5:])*(1+D("0.001")*evidence_scale),cur<min(prior[-3:])
    if strategy=="mean_reversion":
        average=sum(prior[-5:])/5
        return cur<average*(1-D("0.004")*evidence_scale),cur>=average
    raise ValueError("Unknown strategy")

def propose(agent,strategy,state,quote,policy):
    a=state["accounts"][agent]
    held=position(a,quote.symbol); qty=D(held["qty"])
    history=[D(x["mid"]) for x in state["history"][quote.symbol]]
    # Personality affects required evidence, never position size, risk limits or permissions.
    from dominion.departments.evolution.service import personality
    evidence=D(str(personality(agent)["attributes"]["evidence"]))
    buy,sell=signals(strategy,history,D(".75")+evidence/D(200))
    if qty:
        cost=D(held["cost"])
        liquidation=qty*quote.bid*(1-policy.slippage)*(1-policy.fee)
        loss=liquidation/cost-1 if cost else D(0)
        if sell or loss<-D("0.025") or loss>D("0.035") or a["halted"]:
            return Intent(agent,quote.symbol,"sell",qty,quote.at,quote.id,"exit_rule_or_halt")
    elif not a["positions"] and not a["halted"] and buy:
        budget=min(D(a["cash"]),equity(a,state["marks"])*policy.max_order_pct)
        q=quantity(budget/(quote.ask*(1+policy.slippage)*(1+policy.fee)))
        if q:
            return Intent(agent,quote.symbol,"buy",q,quote.at,quote.id,"experimental_"+strategy)
    return None
