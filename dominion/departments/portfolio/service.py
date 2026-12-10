"""Treasury/portfolio accounting for isolated simulated accounts."""
from decimal import Decimal as D
from dominion.core.contracts import AGENTS, ZERO, quantity

def initial(policy):
    per=quantity(policy.initial_cash*(1-policy.reserve_pct)/len(AGENTS))
    return {"reserve":str(policy.initial_cash-per*len(AGENTS)),
            "accounts":{a:{"cash":str(per),"initial":str(per),"positions":{},"peak":str(per),
                           "closed":0,"wins":0,"realized":"0","fees":"0",
                           "worst_drawdown":"0","halted":False,"day":None,"day_open":str(per),
                           "loss_streak":0} for a in AGENTS}}

def position(account,symbol):
    return account["positions"].get(symbol,{"qty":"0","cost":"0"})

def exposure(account,marks):
    return sum((D(p["qty"])*D(marks.get(s,{}).get("bid","0")) for s,p in account["positions"].items()),ZERO)

def equity(account,marks):
    return D(account["cash"])+exposure(account,marks)

def total_exposure(state):
    return sum((exposure(a,state["marks"]) for a in state["accounts"].values()),ZERO)

def total_equity(state):
    return D(state["reserve"])+sum((equity(a,state["marks"]) for a in state["accounts"].values()),ZERO)

def apply_fill(account,fill):
    """A long-only cash ledger with weighted-average cost, no borrowing."""
    s=fill["symbol"]; q=D(fill["qty"]); value=D(fill["notional"]); fee=D(fill["fee"])
    if q<=0 or value<=0 or fee<0:
        raise ValueError("Invalid fill")
    p=position(account,s); old=D(p["qty"]); cost=D(p["cost"])
    if fill["side"]=="buy":
        debit=value+fee
        if debit>D(account["cash"]):
            raise ValueError("Insufficient cash")
        account["cash"]=str(D(account["cash"])-debit)
        account["positions"][s]={"qty":str(old+q),"cost":str(cost+debit),"opened_at":p.get("opened_at",fill["at"]),
                                  "exit_pnl":p.get("exit_pnl","0")}
    elif fill["side"]=="sell":
        if q>old:
            raise ValueError("Oversell")
        released=cost if q==old else cost*q/old
        net=value-fee
        if net<0:
            raise ValueError("Negative proceeds")
        profit=net-released
        account["cash"]=str(D(account["cash"])+net)
        account["realized"]=str(D(account["realized"])+profit)
        if q==old:
            account["positions"].pop(s,None)
            account["closed"]+=1
            # Aggregate all partial exits in this position before scoring a win.
            total=profit+D(p.get("exit_pnl","0"))
            account["wins"]+=int(total>0)
            account["loss_streak"]=0 if total>0 else account["loss_streak"]+1
        else:
            account["positions"][s]={"qty":str(old-q),"cost":str(cost-released),
                                      "exit_pnl":str(D(p.get("exit_pnl","0"))+profit),"opened_at":p["opened_at"]}
    else:
        raise ValueError("Unknown side")
    account["fees"]=str(D(account["fees"])+fee)

def update_marks(state,quote):
    state["marks"][quote.symbol]=quote.record()
    for account in state["accounts"].values():
        value=equity(account,state["marks"])
        peak=max(D(account["peak"]),value)
        account["peak"]=str(peak)
        dd=1-value/peak if peak else ZERO
        account["worst_drawdown"]=str(max(D(account["worst_drawdown"]),dd))
        day=quote.at[:10]
        if account["day"]!=day:
            account["day"]=day
            account["day_open"]=str(value)
