"""Algorithmic trading add-on: local simulated execution only."""
from .broker import Broker

def drawdown(curve, key):
    peak=curve[0][key]; worst=0.0
    for row in curve:
        peak=max(peak,row[key])
        worst=max(worst,1-row[key]/peak)
    return worst*100

class TradingAddon:
    def __init__(self,cfg,symbols):
        self.cfg,self.symbols=cfg,symbols
        self.broker=Broker(cfg,symbols)
        self.benchmark=Broker(dict(cfg,drawdown_stop=1.0),symbols)
        self.curve=[]
        self.alerts=[]

    def tick(self,bar,first=False):
        self.broker.fill(bar)
        self.benchmark.fill(bar)
        prices={s:bar["assets"][s]["close"] for s in self.symbols}
        state=self.broker.snapshot(prices)
        benchmark=self.benchmark.snapshot(prices)
        if first:
            weight=min(self.cfg["max_position"],self.cfg["max_gross"]/len(self.symbols))
            targets=[{"symbol":s,"weight":weight,"evidence_ids":[]} for s in self.symbols]
            self.benchmark.plan({"targets":targets},bar,set(),"buy_and_hold_benchmark")
        if self.broker.protective_exit(bar):
            self.alerts.append({"as_of":bar["timestamp"],"type":"drawdown_pause",
                "message":"New buys paused; liquidation attempted next available open. Gaps and low volume can increase losses."})
        self.curve.append({"timestamp":bar["timestamp"],"equity":state["equity"],
            "benchmark":benchmark["equity"],"cash":state["cash"],"exposure":state["gross_exposure"]})
        return self.broker.snapshot(prices)

    def propose(self,proposal,bar,evidence_ids):
        return self.broker.plan(proposal,bar,evidence_ids)

    def finish(self,last_bar):
        prices={s:last_bar["assets"][s]["close"] for s in self.symbols}
        state=self.broker.snapshot(prices)
        for order in self.broker.pending:
            self.broker.orders.append(dict(order,status="expired_end_of_dataset",filled_qty=0))
        self.broker.pending=[]
        sells=[f for f in self.broker.fills if f["side"]=="sell"]
        return {"return_pct":(state["equity"]/self.cfg["cash"]-1)*100,
            "benchmark_return_pct":(self.curve[-1]["benchmark"]/self.cfg["cash"]-1)*100,
            "max_drawdown_pct":drawdown(self.curve,"equity"),
            "benchmark_max_drawdown_pct":drawdown(self.curve,"benchmark"),
            "ending_equity":state["equity"],"fees":state["fees"],
            "realized_pnl":state["realized_pnl"],"unrealized_pnl":state["unrealized_pnl"],
            "fills":len(self.broker.fills),"sell_fills":len(sells),
            "sell_fill_win_rate":sum(f["realized_pnl"]>0 for f in sells)/len(sells) if sells else None,
            "orders":len(self.broker.orders),"drawdown_pause":self.broker.stopped,
            "benchmark_initial_target":min(self.cfg["max_gross"],len(self.symbols)*self.cfg["max_position"]),
            "benchmark_description":"Equal-weight, same universe and start, same simulated costs and liquidity; buy once and hold; remainder in cash.",
            "ending_portfolio":state}
