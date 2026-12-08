from __future__ import annotations
import math
from decimal import Decimal
from ...common import Invalid, number, stamp

def cash(value):
    return Decimal(str(value)).quantize(Decimal("0.0001"))

class Broker:
    """Local-only long/cash ledger. Decisions fill at the following bar open."""
    def __init__(self, cfg, symbols):
        self.cfg, self.symbols = cfg, symbols
        self.cash = cash(cfg["cash"])
        self.positions = {s:{"qty":0,"cost":Decimal(0)} for s in symbols}
        self.pending = []
        self.fills = []
        self.orders = []
        self.realized = Decimal(0)
        self.fees = Decimal(0)
        self.peak = cash(cfg["cash"])
        self.stopped = False

    def snapshot(self, prices):
        values = {s:cash(prices[s])*p["qty"] for s,p in self.positions.items()}
        equity = self.cash + sum(values.values())
        self.peak = max(self.peak, equity)
        return {"cash":round(float(self.cash),4), "equity":round(float(equity),4),
            "realized_pnl":round(float(self.realized),4), "fees":round(float(self.fees),4),
            "unrealized_pnl":round(float(sum(values[s]-p["cost"] for s,p in self.positions.items())),4),
            "positions":{s:{"qty":p["qty"],"market_value":float(values[s]),
                            "cost_basis":float(p["cost"])} for s,p in self.positions.items()},
            "gross_exposure":float(sum(values.values())/equity) if equity > 0 else 0,
            "drawdown":float(1-equity/self.peak) if self.peak > 0 else 0,
            "new_buys_paused":self.stopped}

    def plan(self, proposal, bar, evidence_ids, reason="agent"):
        rows = proposal["targets"]
        symbols = [r["symbol"] for r in rows]
        if len(set(symbols)) != len(symbols) or set(symbols) != set(self.symbols):
            raise Invalid("Targets must name each configured symbol exactly once")
        weights = {r["symbol"]:number(r["weight"]) for r in rows}
        if any(w < 0 or w > self.cfg["max_position"]+1e-9 for w in weights.values()):
            raise Invalid("Target violates long-only or position cap")
        if sum(weights.values()) > self.cfg["max_gross"]+1e-9:
            raise Invalid("Target violates gross exposure cap")
        for row in rows:
            if not set(row["evidence_ids"]) <= evidence_ids:
                raise Invalid("Proposal cites evidence unavailable at decision time")
        close = {s:bar["assets"][s]["close"] for s in self.symbols}
        state = self.snapshot(close)
        if state["drawdown"] >= self.cfg["drawdown_stop"]:
            self.stopped = True
        if self.stopped:
            weights = dict.fromkeys(self.symbols,0.0)
            reason = "drawdown_stop"
        plans = []
        for symbol in self.symbols:
            desired = math.floor(state["equity"]*weights[symbol]/close[symbol])
            delta = desired-self.positions[symbol]["qty"]
            if delta:
                plans.append({"symbol":symbol,"side":"buy" if delta>0 else "sell", "qty":abs(delta),
                              "decision_at":bar["timestamp"],"reason":reason})
        self.pending = sorted(plans,key=lambda p:p["side"]=="buy")
        return {"status":"accepted","targets":weights,"orders":len(plans),"reason":reason}

    def protective_exit(self, bar):
        state = self.snapshot({s:bar["assets"][s]["close"] for s in self.symbols})
        if state["drawdown"] < self.cfg["drawdown_stop"] and not self.stopped:
            return False
        newly_stopped = not self.stopped
        self.stopped = True
        self.pending = [{"symbol":s,"side":"sell","qty":p["qty"],"decision_at":bar["timestamp"],"reason":"drawdown_stop"}
                        for s,p in self.positions.items() if p["qty"]]
        return newly_stopped

    def fee(self, qty, price):
        return max(cash(self.cfg["min_fee"]),cash(qty*price*self.cfg["fee_bps"]/10000))

    def fill(self, bar):
        opens = {s:bar["assets"][s]["open"] for s in self.symbols}
        for order in self.pending:
            symbol, side = order["symbol"],order["side"]
            if stamp(order["decision_at"]) >= stamp(bar["open_timestamp"]):
                raise Invalid("Order cannot execute before the next bar")
            raw = number(opens[symbol])
            price = round(raw*(1+(1 if side=="buy" else -1)*self.cfg["slippage_bps"]/10000),4)
            volume_cap = math.floor(bar["assets"][symbol]["volume"]*self.cfg["max_participation"])
            qty = min(order["qty"],volume_cap)
            position = self.positions[symbol]
            if side == "sell":
                qty = min(qty,position["qty"])
            else:
                # Recheck cash and exposure at actual fill prices after gaps.
                state = self.snapshot(opens)
                if state["drawdown"] >= self.cfg["drawdown_stop"]:
                    self.stopped = True
                position_room = self.cfg["max_position"]*state["equity"]-position["qty"]*raw
                gross_room = self.cfg["max_gross"]*state["equity"]-sum(p["qty"]*opens[s] for s,p in self.positions.items())
                fee_rate=self.cfg["fee_bps"]/10000
                bounds=[float(self.cash)/(price*(1+fee_rate)),(float(self.cash)-self.cfg["min_fee"])/price]
                for cap,room in [(self.cfg["max_position"],position_room),(self.cfg["max_gross"],gross_room)]:
                    bounds.extend([room/(raw+cap*(price-raw+price*fee_rate)),
                        (room-cap*self.cfg["min_fee"])/(raw+cap*(price-raw))])
                qty = min(qty,max(0,math.floor(min(bounds))))
                while qty > 0:
                    after_cash=self.cash-cash(qty*price)-self.fee(qty,price)
                    after_gross=sum(p["qty"]*opens[s] for s,p in self.positions.items())+qty*raw
                    after_equity=float(after_cash)+after_gross
                    if (after_cash >= 0 and after_gross <= self.cfg["max_gross"]*after_equity+1e-8
                        and (position["qty"]+qty)*raw <= self.cfg["max_position"]*after_equity+1e-8):
                        break
                    qty -= 1
                if self.stopped:
                    qty = 0
            status = "filled" if qty==order["qty"] else "partially_filled_expired" if qty else "unfilled_expired"
            self.orders.append(dict(order,filled_qty=qty,status=status,execution_at=bar["open_timestamp"]))
            if qty == 0:
                continue
            fee = self.fee(qty,price)
            if side == "sell" and self.cash+cash(qty*price)<fee:
                self.orders[-1].update(filled_qty=0,status="unfilled_expired")
                continue
            realized = Decimal(0)
            if side == "buy":
                cost = cash(qty*price)+fee
                self.cash -= cost
                position["qty"] += qty
                position["cost"] += cost
            else:
                allocated = position["cost"]*qty/position["qty"]
                proceeds = cash(qty*price)-fee
                realized = proceeds-allocated
                self.cash += proceeds
                position["qty"] -= qty
                position["cost"] -= allocated
                self.realized += realized
            self.fees += fee
            self.fills.append(dict(order,qty=qty,price=price,reference_open=raw,fee=float(fee),
                                   realized_pnl=float(realized),filled_at=bar["open_timestamp"],status=status))
            if self.cash < 0 or position["qty"] < 0:
                raise Invalid("Ledger invariant failed")
        self.pending=[]
