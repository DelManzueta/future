"""Monthly cross-asset momentum strategy using Dominion's completed-day market replay."""
import argparse
import calendar
import json
import math
import sys
from collections import deque
from datetime import date, timedelta, datetime, timezone
from pathlib import Path

from dominion.market_data.market_replay import CRYPTO, SYMBOLS
from dominion.agents.opportunist import read_jsonl

START = 10000.0
LOOKBACK = 63
SLIP = 0.0005


def unit_price(symbol, price, buying):
    fee = 0.006 if symbol in CRYPTO else 0.0
    return price * ((1 + SLIP)*(1 + fee) if buying else (1 - SLIP)*(1 - fee))


def replay(stream, emit=lambda row: None):
    history = deque(maxlen=LOOKBACK + 1)
    marks, benchmark = {}, {}
    month, previous, pending = None, None, None
    held, units, cash = None, 0.0, START
    peak, worst, decisions, fills = START, 0.0, 0, 0
    first_signal = None
    for event in stream:
        day = date.fromisoformat(event["date"])
        if previous and day != previous + timedelta(days=1):
            raise ValueError("Replay must have one event per consecutive calendar day")
        previous = day
        if event["available_at"] != f"{day+timedelta(days=1)}T00:00:00Z":
            raise ValueError("Unexpected release time")
        bars = event["bars"]
        common = set(bars) == set(SYMBOLS)
        if not common and set(bars) != set(CRYPTO):
            raise ValueError("Incomplete market event")
        for symbol, bar in bars.items():
            for key in ("open", "close"):
                if not math.isfinite(bar[key]) or bar[key] <= 0:
                    raise ValueError(f"Invalid {key} for {symbol}")
        # Leave a whole UTC day after each signal before using any opening price.
        if common and first_signal and day >= first_signal + timedelta(days=2) and not benchmark:
            benchmark = {s: (START/len(SYMBOLS))/unit_price(s,bars[s]["open"],True) for s in SYMBOLS}
        if common and pending and day >= pending["earliest"]:
            target = pending["target"]
            if held is not None:
                proceeds = units * unit_price(held, bars[held]["open"], False)
                emit(dict(kind="sell", date=str(day), symbol=held, proceeds=proceeds))
                cash += proceeds
                held, units = None, 0.0
                fills += 1
                # Sale proceeds are available for the next common session.
                pending = dict(target=target, earliest=day+timedelta(days=1)) if target else None
            else:
                held = target
                units = cash / unit_price(held, bars[held]["open"], True)
                emit(dict(kind="buy", date=str(day), symbol=held, cost=cash, units=units))
                cash = 0.0
                fills += 1
                pending = None
        marks.update({s:b["close"] for s,b in bars.items()})
        equity = cash + (units * unit_price(held, marks[held], False) if held else 0.0)
        peak = max(peak, equity)
        worst = min(worst, equity/peak-1)
        if common:
            history.append({s:bars[s]["close"] for s in SYMBOLS})
        # Decide on the first joint session of each month after warm-up.
        if common and len(history) == LOOKBACK+1 and month != (day.year, day.month):
            month = (day.year, day.month)
            scores = {s:history[-1][s]/history[0][s]-1 for s in SYMBOLS}
            winner = max(sorted(scores), key=scores.get)
            target = winner if scores[winner] > 0 else None
            pending = dict(target=target, earliest=day+timedelta(days=2)) if held != target else None
            decisions += 1
            first_signal = first_signal or day
            emit(dict(kind="allocation", date=str(day), available_at=event["available_at"],
                      target=target or "CASH", scores=scores))
    if previous is None:
        raise ValueError("Empty replay")
    passive = sum(q*unit_price(s,marks[s],False) for s,q in benchmark.items()) if benchmark else START
    return dict(as_of=str(previous), first_signal=str(first_signal) if first_signal else None,
                decisions=decisions, fills=fills, holding=held or "CASH",
                pending_target=(pending["target"] or "CASH") if pending else None,
                strategy_value=round(equity,2), cash_value=START, equal_weight_hold_value=round(passive,2),
                strategy_return_pct=round(100*(equity/START-1),2), worst_drawdown_pct=round(100*worst,2))


def main():
    from dominion.market_data.market_replay import events, load_window
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--input", type=Path, help="Market replay JSONL")
    source.add_argument("--end", type=date.fromisoformat, help="Exclusive UTC end date")
    parser.add_argument("--decisions", action="store_true", help="Print ledger events before summary")
    args = parser.parse_args()
    if args.input:
        stream = read_jsonl(args.input)
    else:
        today = datetime.now(timezone.utc).date()
        end = args.end or today
        if end > today:
            parser.error("End date exceeds today")
        start = end.replace(year=end.year-2, day=min(end.day,calendar.monthrange(end.year-2,end.month)[1]))
        stream = events(load_window(start,end,Path.home()/".dominion"/"history",False))
    def log(event):
        if args.decisions:
            print(json.dumps(event))
    print(json.dumps(replay(stream,log),indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as error:
        sys.exit(f"Strategist stopped: {error}")
