"""Dominion Agent 2: daily breakout proposals and an independent paper audit."""
import argparse
import json
import math
import sys
from collections import Counter, deque
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

from dominion.market_data.market_replay import CRYPTO, SYMBOLS, events, load_window

LOOKBACK = 20
MAX_BARS = 10
SLIP = 0.0005
RISK = 10.0
CAP = 1000.0


def audit(stream, ledger):
    windows = {symbol: deque(maxlen=LOOKBACK) for symbol in SYMBOLS}
    active = {}
    counts = Counter()
    pnl = 0.0
    previous = None

    def record(kind, day, symbol, **fields):
        counts[kind] += 1
        if ledger is not None:
            print(json.dumps(dict(kind=kind, date=str(day), symbol=symbol, **fields)), file=ledger)

    for event in stream:
        day = date.fromisoformat(event["date"])
        available = datetime.fromisoformat(event["available_at"].replace("Z", "+00:00"))
        midnight = datetime.combine(day + timedelta(days=1), time(), timezone.utc)
        if available != midnight or (previous and day != previous + timedelta(days=1)):
            raise ValueError("Expected uninterrupted daily Dominion events released at next UTC midnight")
        previous = day
        bars = event["bars"]
        if set(bars) not in (set(CRYPTO), set(SYMBOLS)):
            raise ValueError(f"Incomplete asset set on {day}")
        for symbol, bar in sorted(bars.items()):
            opening, high, low, close = (float(bar[k]) for k in ("open", "high", "low", "close"))
            if not (all(math.isfinite(x) for x in (opening, high, low, close))
                    and 0 < low <= min(opening, close) <= max(opening, close) <= high):
                raise ValueError(f"Invalid {symbol} bar on {day}")
            fee = 0.006 if symbol in CRYPTO else 0.0
            trade = active.get(symbol)
            if trade and "entry" not in trade:
                # The next crypto midnight coincides with signal release. Skip that open.
                eligible = day > trade["signal"] + timedelta(days=int(symbol in CRYPTO))
                if eligible:
                    entry = opening * (1 + SLIP)
                    stop = trade["stop"]
                    if opening <= stop:
                        record("cancel", day, symbol, id=trade["id"], reason="opened below or at stop")
                        del active[symbol]
                        trade = None
                    else:
                        debit = entry * (1 + fee)
                        expected_stop_credit = stop * (1 - SLIP) * (1 - fee)
                        units = min(RISK / (debit - expected_stop_credit), CAP / debit)
                        trade.update(entry=entry, debit=debit, units=units, bars=0)
                        record("paper_entry", day, symbol, id=trade["id"], price=entry, units=units)
            if trade and "entry" in trade:
                trade["bars"] += 1
                if low <= trade["stop"] or trade["bars"] >= MAX_BARS:
                    stopped = low <= trade["stop"]
                    reference = min(opening, trade["stop"]) if stopped else close
                    exit_price = reference * (1 - SLIP)
                    profit = trade["units"] * (exit_price * (1-fee) - trade["debit"])
                    pnl += profit
                    counts["wins"] += int(profit > 0)
                    record("paper_exit", day, symbol, id=trade["id"], price=exit_price,
                           reason="stop" if stopped else "holding period", net_usd=profit)
                    del active[symbol]
            window = windows[symbol]
            if len(window) == LOOKBACK and symbol not in active:
                ceiling = max(h for h, _ in window)
                if close > ceiling:
                    stop = min(l for _, l in list(window)[-5:])
                    identifier = f"{symbol}/{day}"
                    active[symbol] = dict(id=identifier, signal=day, stop=stop)
                    record("proposal", day, symbol, id=identifier, available_at=event["available_at"],
                           side="long", signal_close=close, prior_20_bar_high=ceiling, stop=stop,
                           entry_rule="first session open strictly after release",
                           time_exit_bars=MAX_BARS, risk_budget_usd=RISK, max_cost_usd=CAP)
            window.append((high, low))
    if previous is None:
        raise ValueError("Empty replay")
    return dict(proposals=counts["proposal"], canceled=counts["cancel"], completed=counts["paper_exit"],
                wins=counts["wins"], open_positions=sum("entry" in t for t in active.values()),
                pending=sum("entry" not in t for t in active.values()), closed_net_usd=round(pnl, 2))


def read_jsonl(path):
    with path.open(encoding="utf-8-sig") as stream:
        for line in stream:
            if line.strip():
                yield json.loads(line)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--input", type=Path, help="Existing Dominion replay JSONL")
    source.add_argument("--end", type=date.fromisoformat, help="Exclusive UTC end date")
    parser.add_argument("--ledger", type=Path, help="Write events to a new JSONL file")
    args = parser.parse_args()
    if args.input:
        stream = read_jsonl(args.input)
    else:
        today = datetime.now(timezone.utc).date()
        end = args.end or today
        if end > today:
            parser.error("The end date must be today or earlier")
        try:
            start = end.replace(year=end.year-2)
        except ValueError:
            start = end.replace(year=end.year-2, day=28)
        stream = events(load_window(start, end, Path.home()/".dominion"/"history", False))
    if args.ledger:
        # Exclusive creation keeps an existing experiment intact. Discard partial output on failure.
        with args.ledger.open("x", encoding="utf-8") as out:
            try:
                result = audit(stream, out)
            except BaseException:
                out.close()
                args.ledger.unlink()
                raise
    else:
        result = audit(stream, None)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        sys.exit(f"Opportunist stopped: {exc}")
