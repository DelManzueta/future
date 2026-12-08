"""Project Dominion's public BTC/USD order-book observer."""
import argparse
import json
import math
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from urllib.request import Request, urlopen

URLS = {
    "coinbase": "https://api.exchange.coinbase.com/products/BTC-USD/book?level=2",
    "gemini": "https://api.gemini.com/v1/book/BTCUSD?limit_bids=50&limit_asks=50",
}
BPS = Decimal(10000)


def number(value):
    result = Decimal(str(value))
    if not result.is_finite():
        raise ValueError("Expected a finite number")
    return result


def cli_decimal(value):
    try:
        return number(value)
    except (ValueError, InvalidOperation) as error:
        raise argparse.ArgumentTypeError("expected a finite decimal") from error


def utc():
    return datetime.now(timezone.utc).isoformat()


def download(venue):
    started = time.monotonic()
    requested = utc()
    request = Request(URLS[venue], headers={"User-Agent": "Dominion-Observer/1"})
    with urlopen(request, timeout=8) as response:
        raw = json.load(response, parse_float=Decimal)
    arrival = time.monotonic()
    book = {"requested": requested, "received": utc(), "duration": arrival - started,
            "exchange_time": raw.get("time"), "sequence": raw.get("sequence")}
    for side in ("asks", "bids"):
        levels = []
        for entry in raw[side]:
            if venue == "gemini":
                price, size = entry["price"], entry["amount"]
            else:
                price, size = entry[:2]
            price, size = number(price), number(size)
            if min(price, size) <= 0:
                raise ValueError(f"{venue}: invalid {side} level")
            levels.append((price, size))
        if not levels:
            raise ValueError(f"{venue}: empty {side}")
        book[side] = sorted(levels, reverse=(side == "bids"))[:50]
    if book["bids"][0][0] >= book["asks"][0][0]:
        raise ValueError(f"{venue}: locked or crossed book")
    return arrival, book


def demo():
    return {
        "coinbase": {"asks": [(100000, Decimal(".006")), (100100, Decimal(".01"))],
                     "bids": [(99990, Decimal(".02"))]},
        "gemini": {"asks": [(102010, Decimal(".02"))], "bids": [(102000, Decimal(".02"))]},
    }


def notional(levels, size):
    total = Decimal(0)
    for price, available in levels:
        taken = min(size, available)
        total += price * taken
        size -= taken
        if size == 0:
            return total
    return None


def evaluate(books, buy, sell, args):
    row = {"buy": buy, "sell": sell}
    cost = notional(books[buy]["asks"], args.size)
    proceeds = notional(books[sell]["bids"], args.size)
    if cost is None or proceeds is None:
        return dict(row, decision="SKIP", reason="insufficient visible depth")
    buy_fee = cost * getattr(args, buy + "_fee_bps") / BPS
    sell_fee = proceeds * getattr(args, sell + "_fee_bps") / BPS
    execution = (cost + proceeds) * args.execution_bps / BPS
    rebalance = cost * args.rebalance_bps / BPS
    gross = proceeds - cost
    budget = gross - execution - rebalance
    net = budget - buy_fee - sell_fee
    return dict(row, decision="CANDIDATE" if net > 0 else "PASS", purchase=cost,
                sale=proceeds, gross=gross, buy_fee=buy_fee, sell_fee=sell_fee,
                execution=execution, rebalance=rebalance, fee_budget=budget, estimated_net=net)


def observe(args):
    event = {"utc": utc(), "mode": "demo" if args.demo else "live",
             "assumptions": {k: v for k, v in vars(args).items() if k.endswith("_bps") or k == "size"}}
    if args.demo:
        books = demo()
    else:
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = {v: pool.submit(download, v) for v in URLS}
            results = {}
            for venue, job in jobs.items():
                try:
                    results[venue] = job.result()
                except (OSError, ValueError, InvalidOperation, TypeError, KeyError, IndexError) as error:
                    event.setdefault("errors", {})[venue] = str(error)
        books = {v: r[1] for v, r in results.items()}
        event["books"] = books
        if "errors" in event:
            return dict(event, skip="feed unavailable or invalid")
        skew = abs(results["coinbase"][0] - results["gemini"][0])
        event["arrival_skew_seconds"] = skew
        if skew > 1 or max(b["duration"] for b in books.values()) > 3:
            return dict(event, skip="arrival skew exceeded 1s or a request exceeded 3s")
    event["books"] = books
    event["directions"] = [evaluate(books, a, b, args) for a, b in
                           (("coinbase", "gemini"), ("gemini", "coinbase"))]
    return event


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--samples", type=int, default=1)
    parser.add_argument("--interval", type=float, default=5)
    parser.add_argument("--journal", help="Append one JSON record per observation")
    for name, default in (("size", ".01"), ("coinbase-fee-bps", "90"), ("gemini-fee-bps", "120"),
                          ("execution-bps", "5"), ("rebalance-bps", "5")):
        parser.add_argument("--" + name, type=cli_decimal, default=Decimal(default))
    args = parser.parse_args()
    rates = [v for k, v in vars(args).items() if k.endswith("_bps")]
    if any(not v.is_finite() or not 0 <= v < BPS for v in rates):
        parser.error("costs must be finite and between 0 and 9999.999... basis points")
    if not args.size.is_finite() or args.size <= 0 or args.samples < 1:
        parser.error("size and sample count must be positive")
    if not math.isfinite(args.interval) or args.interval < 1:
        parser.error("interval must be at least one second")
    for index in range(args.samples):
        if index:
            time.sleep(args.interval)
        event = observe(args)
        if args.journal:
            with open(args.journal, "a", encoding="utf-8") as out:
                out.write(json.dumps(event, default=str) + "\n")
        print(event["utc"], event["mode"], flush=True)
        if "skip" in event:
            print("SKIP", event["skip"], event.get("errors", ""), flush=True)
        for row in event.get("directions", []):
            detail = row.get("reason") or f"gross ${row['gross']:.2f}, fee budget ${row['fee_budget']:.2f}, estimated net ${row['estimated_net']:.2f}"
            print(f"{row['decision']} buy {row['buy']} / sell {row['sell']}: {detail}", flush=True)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
