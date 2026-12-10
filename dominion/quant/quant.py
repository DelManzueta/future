"""Dominion Quant: weekly, long-only spot crypto momentum in a paper portfolio."""
from collections import deque
from dataclasses import dataclass
from dominion.market_data.market_replay import DAY


@dataclass
class Account:
    cash: float
    holdings: dict
    friction: float = 0.0
    rebalances: int = 0

    def value(self, prices, fee, slip):
        return self.cash + sum(q * prices[s] * (1-slip) * (1-fee)
                               for s, q in self.holdings.items())

    def rebalance(self, weights, prices, fee, slip):
        previous_friction = self.friction
        equity = self.cash + sum(q * prices[s] for s, q in self.holdings.items())
        targets = {s: equity * weights.get(s, 0) / p for s, p in prices.items()}
        for symbol, price in prices.items():
            units = self.holdings.get(symbol, 0)
            sold = max(0, units - targets[symbol])
            if sold:
                proceeds = sold * price * (1-slip) * (1-fee)
                self.cash += proceeds
                self.friction += sold * price - proceeds
                self.holdings[symbol] = units-sold
        buys = {s: max(0, targets[s]-self.holdings.get(s,0)) for s in prices}
        markup = (1+slip)*(1+fee)
        required = sum(buys[s]*prices[s]*markup for s in prices)
        scale = min(1, self.cash/required) if required else 0
        for symbol, price in prices.items():
            units = self.holdings.get(symbol, 0)
            cost = price * markup
            bought = buys[symbol]*scale
            if bought:
                self.cash = max(0, self.cash-bought*cost)
                self.friction += bought*(cost-price)
                self.holdings[symbol] = units+bought
        self.rebalances += int(self.friction > previous_friction)


def replay(days, contract, start, end, multiplier=1):
    symbols = contract["universe"]
    principal = contract["starting_cash"]
    fee = contract["taker_fee"] * multiplier
    slip = contract["slippage"] * multiplier
    strategy, basket, bitcoin = (Account(principal,{}) for _ in range(3))
    lookback = contract["lookback_days"]
    history = deque(maxlen=lookback+1)
    pending = {}
    curve = []
    peak = principal
    stopped = None
    for day, bars in sorted(days.items()):
        if day >= end:
            break
        opening = {s: bars[s][0] for s in symbols}
        closing = {s: bars[s][1] for s in symbols}
        history.append(closing)
        if day < start:
            continue
        if not curve:
            basket.rebalance(dict.fromkeys(symbols,1/len(symbols)),opening,fee,slip)
            bitcoin.rebalance({"BTC-USD":1},opening,fee,slip)
        if day in pending:
            strategy.rebalance(pending.pop(day),opening,fee,slip)
        equity = strategy.value(closing,fee,slip)
        peak = max(peak,equity)
        drawdown = equity/peak-1
        curve.append(dict(date=day.isoformat(),value=equity,drawdown=drawdown,
                          basket=basket.value(closing,fee,slip),bitcoin=bitcoin.value(closing,fee,slip)))
        if drawdown <= -contract["halt_drawdown"] and stopped is None:
            stopped = day.isoformat()
            pending.clear()
            pending[day+2*DAY] = {}
        if stopped is None and day.weekday() == 0 and len(history)==lookback+1:
            scores = sorted(((closing[s]/history[0][s]-1,s) for s in symbols),reverse=True)
            pending[day+2*DAY] = {
                s:contract["position_weight"] for score,s in scores[:contract["max_positions"]]
                if score>0
            }
    return dict(curve=curve, modeled_friction=strategy.friction, rebalances=strategy.rebalances,
                halt_date=stopped, cash=principal, positions=sorted(s for s,q in strategy.holdings.items() if q>0))

