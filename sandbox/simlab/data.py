from __future__ import annotations
import csv
import math
import random
import statistics
from datetime import datetime, timedelta, timezone
from pathlib import Path
from .common import Invalid, fingerprint, number, read, stamp, write

SCENARIOS = ("trend", "bear", "choppy", "crash", "illiquid")

def validate_dataset(data):
    if data.get("kind") not in {"synthetic", "historical"}:
        raise Invalid("Dataset must declare synthetic or historical provenance")
    if not data.get("source"):
        raise Invalid("Dataset source/provenance is required")
    bars = data.get("bars", [])
    if len(bars) < 60:
        raise Invalid("At least 60 synchronized bars are required")
    symbols = data.get("symbols", [])
    if (not symbols or len(symbols) > 12 or any(not isinstance(s,str) or not s.strip() or len(s)>20 for s in symbols)
        or len(set(symbols)) != len(symbols)):
        raise Invalid("Choose 1 to 12 unique symbols")
    last = None
    for bar in bars:
        opening, closing = stamp(bar["open_timestamp"]), stamp(bar["timestamp"])
        if opening >= closing or (last and opening <= last):
            raise Invalid("Bars must be ordered, nonoverlapping, and timezone-aware")
        last = closing
        bar["open_timestamp"],bar["timestamp"]=opening.isoformat(),closing.isoformat()
        if set(bar["assets"]) != set(symbols):
            raise Invalid("Missing symbol/bar: no silent forward filling")
        for asset in bar["assets"].values():
            o,h,l,c = [number(asset[k]) for k in ("open", "high", "low", "close")]
            if min(o,h,l,c) < .0001 or max(o,h,l,c)>1e9 or h < max(o,l,c) or l > min(o,h,c):
                raise Invalid("Invalid OHLC prices")
            volume = number(asset["volume"])
            if volume < 0 or volume>1e12 or volume != int(volume):
                raise Invalid("Volume must be a nonnegative integer")
            asset.update(open=o,high=h,low=l,close=c,volume=int(volume))
    ids = set()
    for event in data.get("news", []):
        if not isinstance(event["id"],str) or not event["id"] or len(event["id"])>150:
            raise Invalid("Invalid event ID")
        if event["id"] in ids:
            raise Invalid("Duplicate event ID")
        ids.add(event["id"])
        if stamp(event["published_at"]) > stamp(event["available_at"]):
            raise Invalid("News availability cannot precede publication")
        event["published_at"]=stamp(event["published_at"]).isoformat()
        event["available_at"]=stamp(event["available_at"]).isoformat()
        if not set(event["symbols"]) <= set(symbols):
            raise Invalid("News contains an unknown symbol")
        if not isinstance(event["text"], str) or len(event["text"]) > 20000:
            raise Invalid("Invalid event text")
    data["news"]=sorted(data.get("news",[]),key=lambda e:(e["available_at"],e["id"]))
    data["sha256"] = fingerprint({k:v for k,v in data.items() if k != "sha256"})
    return data

def generate(scenario="trend", seed=42, sessions=240):
    if scenario not in SCENARIOS or not 60 <= sessions <= 2000:
        raise Invalid("Unknown scenario or invalid session count")
    rng = random.Random(int(seed))
    symbols = ["ALFA", "BETA", "GAMMA"]
    previous = dict(zip(symbols, (100.0, 75.0, 140.0)))
    day = datetime(2020, 1, 2, 14, 30, tzinfo=timezone.utc)
    bars, news = [], []
    for i in range(sessions):
        while day.weekday() > 4:
            day += timedelta(days=1)
        drift = {"trend": .0010, "bear": -.0009, "choppy": 0, "crash": .0005, "illiquid": .0003}[scenario]
        common = rng.gauss(drift, .008)
        if scenario == "crash" and int(sessions*.84) <= i < int(sessions*.84)+4:
            common -= .055
        if scenario == "choppy":
            common += .006 * math.sin(i / 3)
        close_time = day + timedelta(hours=6, minutes=30)
        bar = {"open_timestamp": day.isoformat(), "timestamp": close_time.isoformat(), "assets": {}}
        for j, symbol in enumerate(symbols):
            opening = previous[symbol] * math.exp(rng.gauss(0,.0025))
            change = common * (0.8+j*.2) + rng.gauss(0,.009)
            closing = max(2, opening * math.exp(change))
            extent = abs(rng.gauss(.004,.002))
            bar["assets"][symbol] = {"open":round(opening,4), "close":round(closing,4),
                "high":round(max(opening,closing)*(1+extent),4), "low":round(min(opening,closing)*(1-extent),4),
                "volume":rng.randint(100,500) if scenario == "illiquid" else rng.randint(500000,2000000)}
            previous[symbol] = closing
            if i % 7 == j:
                tone = "positive" if change > .003 else "negative" if change < -.003 else "mixed"
                news.append({"id":f"event-{i}-{symbol}", "symbols":[symbol],
                    "published_at":(close_time-timedelta(minutes=10)).isoformat(), "available_at":close_time.isoformat(),
                    "text":f"SYNTHETIC EVENT: {symbol} reports a {tone} business update. Independent financial confirmation is unavailable.",
                    "source":"Generated fixture; not a real company or news report"})
        bars.append(bar)
        day += timedelta(days=1)
    return validate_dataset({"kind":"synthetic", "source":"Seeded synthetic OHLC generator v1",
        "scenario":scenario, "seed":seed, "symbols":symbols, "bars":bars, "news":news,
        "price_basis":"synthetic", "calendar":"Weekdays only; not an exchange holiday calendar"})

def import_csv(prices, news_path=None, source="", price_basis="as_traded_no_actions"):
    if not source or price_basis not in {"as_traded_no_actions", "split_adjusted"}:
        raise Invalid("Historical data needs a source and declared price basis")
    grouped, symbols, duplicates = {}, set(), set()
    with open(prices, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        required = {"timestamp", "open_timestamp", "symbol", "open", "high", "low", "close", "volume"}
        if not required <= set(reader.fieldnames or []):
            raise Invalid("CSV columns required: " + ", ".join(sorted(required)))
        for row in reader:
            timestamp = stamp(row["timestamp"]).isoformat()
            opening = stamp(row["open_timestamp"]).isoformat()
            symbol = row["symbol"].strip()
            if not symbol or len(symbol) > 20 or (timestamp,symbol) in duplicates:
                raise Invalid("Blank/invalid symbol or duplicate bar")
            duplicates.add((timestamp,symbol)); symbols.add(symbol)
            group = grouped.setdefault(timestamp, {"timestamp":timestamp, "open_timestamp":opening, "assets":{}})
            if group["open_timestamp"] != opening:
                raise Invalid("Symbols must share the session opening timestamp")
            group["assets"][symbol] = {k:number(row[k]) for k in ("open","high","low","close","volume")}
    news = []
    if news_path:
        import json
        with open(news_path,encoding="utf-8") as handle:
            news = [json.loads(line) for line in handle if line.strip()]
    return validate_dataset({"kind":"historical", "source":source, "price_basis":price_basis,
        "symbols":sorted(symbols), "bars":[grouped[t] for t in sorted(grouped)], "news":news,
        "calendar":"Timestamps from the imported dataset"})

def partitions(data):
    n = len(data["bars"])
    return {"train":(20,int(n*.6)), "validation":(int(n*.6),int(n*.8)), "test":(int(n*.8),n), "all":(20,n)}

def features(data, i, symbol):
    closes = [b["assets"][symbol]["close"] for b in data["bars"][max(0,i-20):i+1]]
    if len(closes) < 21:
        raise Invalid("Twenty historical bars are needed for features")
    returns = [closes[j]/closes[j-1]-1 for j in range(1,len(closes))]
    return [closes[-1]/closes[-6]-1, closes[-1]/closes[0]-1,
            statistics.pstdev(returns), closes[-1]/statistics.mean(closes[-20:])-1]

def observation(data, i, portfolio, config):
    cutoff = stamp(data["bars"][i]["timestamp"])
    start = max(0,i-config.get("lookback",20))
    recent = [e for e in data.get("news",[]) if stamp(e["available_at"]) <= cutoff
              and (cutoff-stamp(e["available_at"])).days <= 10]
    # The future market, scenario label, seed, split outcome and labels never
    # enter this object. Model tools are disabled by every adapter.
    return {"as_of":cutoff.isoformat(), "data_kind":data["kind"], "symbols":data["symbols"],
        "history":data["bars"][start:i+1], "news":recent[-12:], "portfolio":portfolio,
        "features":{s:features(data,i,s) for s in data["symbols"]},
        "feature_names":["return_5","return_20","volatility_20","distance_from_sma20"],
        "constraints":{k:config[k] for k in ("max_position","max_gross","drawdown_stop","slippage_bps","fee_bps")}}
