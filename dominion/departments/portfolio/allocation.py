"""Rank-aware hypothetical next allocation; existing balances never changed by rank."""
from decimal import Decimal as D
from dominion.core.contracts import quantity

def recommend(rows,policy):
    investable=policy.initial_cash*(1-policy.reserve_pct)
    weights={r["agent"]:D(r["capital_multiplier_proposed"]) if not r["halted"] else D(0) for r in rows}
    total=sum(weights.values(),D(0))
    targets={a:str(quantity(investable*w/total)) if total else "0" for a,w in weights.items()}
    return {"status":"proposal_only","targets":targets,"reserve":str(policy.initial_cash-sum(map(D,targets.values()),D(0))),
            "stock_transfer":"0","live_capital":False}
