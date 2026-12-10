"""Research agent: descriptive cross-market evidence through a completed UTC date."""
import argparse
import math
import statistics
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from dominion.market_data.market_replay import CRYPTO, SYMBOLS, load_window


def brief(rows, day):
    lines = [f"# Market research · {day}", "",
             "| Asset | Latest session | 20-session return | 60-session return | 20-session annualized volatility |",
             "|---|---|---:|---:|---:|"]
    for symbol in SYMBOLS:
        series = sorted((r[0],r[6]) for r in rows if r[1] == symbol and r[0] <= day)
        if len(series) < 61:
            raise ValueError(f"Insufficient history for {symbol}")
        prices = [p for _,p in series[-61:]]
        daily = [b/a-1 for a,b in zip(prices[-21:-1],prices[-20:])]
        vol = statistics.stdev(daily)*math.sqrt(365 if symbol in CRYPTO else 252)
        lines.append(f"| {symbol} | {series[-1][0]} | {prices[-1]/prices[-21]-1:+.2%} | "
                     f"{prices[-1]/prices[0]-1:+.2%} | {vol:.2%} |")
    lines.extend(["", "Equity returns use Yahoo Finance adjusted closes, which can be revised. "
                  "BTC and ETH use Coinbase USD daily closes. A crypto session is a calendar day. "
                  "An equity session is a trading day. These observations describe market conditions."])
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    today = datetime.now(timezone.utc).date()
    parser.add_argument("--as-of", type=date.fromisoformat, default=today-timedelta(days=1))
    args = parser.parse_args()
    if args.as_of >= today:
        parser.error("Choose a completed UTC date")
    end = args.as_of+timedelta(days=1)
    rows = load_window(end-timedelta(days=130), end, Path.home()/".dominion"/"history", False)
    print(brief(rows,args.as_of))
