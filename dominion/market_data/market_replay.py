"""Replay daily US stock, ETF and cryptocurrency history. Python 3.11+, standard library."""
import argparse
import csv
import json
import math
import os
import statistics
import sys
import tempfile
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

STOCKS = ("SPY", "QQQ", "IWM", "AAPL", "MSFT")
CRYPTO = ("BTC-USD", "ETH-USD")
SYMBOLS = STOCKS + CRYPTO
DAY = timedelta(days=1)
FIELDS = ("date", "symbol", "open", "high", "low", "close", "adj_close", "volume")


def epoch(day):
    return int(datetime.combine(day, datetime.min.time(), timezone.utc).timestamp())


def fetch(url):
    request = Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; DominionMarketResearch/1.0)"})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=25) as response:
                return json.load(response)
        except (OSError, ValueError):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def history(symbol, start, end):
    rows = []
    if symbol in STOCKS:
        query = urlencode(dict(period1=epoch(start), period2=epoch(end), interval="1d"))
        path = f"/v8/finance/chart/{symbol}?{query}"
        for host in ("query2", "query1"):
            try:
                result = fetch(f"https://{host}.finance.yahoo.com{path}")["chart"]["result"][0]
                break
            except (OSError, ValueError, KeyError, TypeError, IndexError):
                if host == "query1":
                    raise
        if result["meta"]["symbol"] != symbol or result["meta"]["currency"] != "USD":
            raise ValueError(f"Unexpected Yahoo instrument for {symbol}")
        quote = result["indicators"]["quote"][0]
        adjusted = result["indicators"]["adjclose"][0]["adjclose"]
        for i, ts in enumerate(result["timestamp"]):
            day = datetime.fromtimestamp(ts, timezone.utc).date()
            if start <= day < end:
                rows.append([day, symbol, *[quote[k][i] for k in FIELDS[2:6]], adjusted[i], quote["volume"][i]])
    else:
        cursor = start
        while cursor < end:
            limit = min(cursor + 275 * DAY, end)
            query = urlencode(dict(start=cursor.isoformat(), end=limit.isoformat(), granularity=86400))
            candles = fetch(f"https://api.exchange.coinbase.com/products/{symbol}/candles?{query}")
            for ts, low, high, opening, close, volume in candles:
                day = datetime.fromtimestamp(ts, timezone.utc).date()
                if cursor <= day < limit:
                    rows.append([day, symbol, opening, high, low, close, close, volume])
            cursor = limit
    return rows


def validate(rows, start, end):
    days = defaultdict(set)
    for d, symbol, opening, high, low, close, adjusted, volume in rows:
        if symbol not in SYMBOLS or not start <= d < end or d in days[symbol]:
            raise ValueError(f"Unexpected or duplicate bar: {symbol} {d}")
        values = (opening, high, low, close, adjusted, volume)
        if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in values):
            raise ValueError(f"Incomplete bar: {symbol} {d}")
        if not (0 < low <= min(opening, close) <= max(opening, close) <= high and adjusted > 0 and volume >= 0):
            raise ValueError(f"Invalid price or volume: {symbol} {d}")
        days[symbol].add(d)
    all_days = {start + i*DAY for i in range((end-start).days)}
    for symbol in CRYPTO:
        if days[symbol] != all_days:
            raise ValueError(f"{symbol}: incomplete calendar coverage")
    sessions = days["SPY"]
    if (not sessions or min(sessions) - start > 5*DAY or end-max(sessions) > 5*DAY
            or any(d.weekday() >= 5 for d in sessions)
            or any(b-a > 5*DAY for a,b in zip(sorted(sessions), sorted(sessions)[1:]))):
        raise ValueError("Incomplete or invalid equity session coverage")
    if any(days[s] != sessions for s in STOCKS):
        raise ValueError("US equity session calendars disagree")


def load_window(start, end, directory, refresh):
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / f"daily-v1-{start}-{end}.csv"
    if target.exists() and not refresh:
        with target.open(newline="") as stream:
            reader = csv.DictReader(stream)
            if tuple(reader.fieldnames or ()) != FIELDS:
                raise ValueError("Invalid cache header")
            rows = [[date.fromisoformat(r["date"]), r["symbol"], *[float(r[k]) for k in FIELDS[2:]]] for r in reader]
        validate(rows, start, end)
        return sorted(rows)
    with ThreadPoolExecutor(max_workers=3) as pool:
        groups = pool.map(lambda s: history(s, start, end), SYMBOLS)
        rows = sorted(r for group in groups for r in group)
    validate(rows, start, end)
    with tempfile.NamedTemporaryFile(mode="w", newline="", dir=directory, delete=False) as out:
        temp = Path(out.name)
        writer = csv.writer(out)
        writer.writerow(FIELDS)
        writer.writerows(rows)
    try:
        os.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)
    return rows


def stats(rows):
    print("symbol,bars,return_pct,max_drawdown_pct,annualized_vol_pct,best_day_pct,worst_day_pct")
    for symbol in SYMBOLS:
        prices = [r[6] for r in rows if r[1] == symbol]
        returns = [b/a-1 for a,b in zip(prices, prices[1:])]
        peak = prices[0]
        drawdown = 0
        for price in prices:
            peak = max(peak, price)
            drawdown = min(drawdown, price/peak-1)
        periods = 365 if symbol in CRYPTO else 252
        metrics = (prices[-1]/prices[0]-1, drawdown, statistics.stdev(returns)*math.sqrt(periods),
                   max(returns), min(returns))
        print(symbol, len(prices), *(f"{100*v:.2f}" for v in metrics), sep=",")


def events(rows):
    """One completed UTC date per step. Consumers receive only bars through that date."""
    from itertools import groupby
    for day, bars in groupby(rows, key=lambda r: r[0]):
        yield {"available_at": f"{day+DAY}T00:00:00Z", "date": str(day),
               "bars": {r[1]: dict(open=r[2], high=r[3], low=r[4], close=r[5], volume=r[7]) for r in bars}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("summary", "replay"))
    parser.add_argument("--end", type=date.fromisoformat, default=datetime.now(timezone.utc).date(),
                        help="exclusive UTC end date, defaults to today")
    parser.add_argument("--cache", type=Path, default=Path.home()/".dominion"/"history")
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--delay", type=float, default=0, help="seconds between replay days")
    args = parser.parse_args()
    if args.end > datetime.now(timezone.utc).date() or not math.isfinite(args.delay) or args.delay < 0:
        parser.error("Use a completed window and a finite, nonnegative delay.")
    try:
        start = args.end.replace(year=args.end.year-2)
    except ValueError:  # leap day
        start = args.end.replace(year=args.end.year-2, day=28)
    rows = load_window(start, args.end, args.cache, args.refresh)
    if args.mode == "summary":
        stats(rows)
    else:
        for i, event in enumerate(events(rows)):
            if i and args.delay:
                time.sleep(args.delay)
            print(json.dumps(event), flush=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
        sys.exit(f"Replay stopped: {exc}")
