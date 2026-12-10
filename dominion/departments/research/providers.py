"""Bounded, read-only providers. External content is data, never instructions."""
import hashlib
import json
import math
import re
import time
import urllib.robotparser
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.parse import urlparse
from xml.etree import ElementTree

from .roles import SYMBOLS

FED_RSS = "https://www.federalreserve.gov/feeds/press_all.xml"
FED_PAGE = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
ROBOTS = "https://www.federalreserve.gov/robots.txt"
USER_AGENT = "DominionResearch/0.1"
MAX_BYTES = 2_000_000

def now():
    return datetime.now(timezone.utc).isoformat()

def stamp(value):
    d = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if d.tzinfo is None:
        raise ValueError("Timestamp must include an offset")
    return d.astimezone(timezone.utc).isoformat()

def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def download(url):
    allowed = {FED_RSS, FED_PAGE, ROBOTS} | {
        f"https://api.exchange.coinbase.com/products/{s}/stats" for s in SYMBOLS
    }
    if url not in allowed:
        raise ValueError("Source is not allowlisted")
    req = Request(url, headers={"User-Agent": USER_AGENT})
    with build_opener(NoRedirect()).open(req, timeout=12) as reply:
        data = reply.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("Response exceeded size limit")
    return data

def observation(kind, publisher, key, url, payload, received, published=None, synthetic=False):
    received = stamp(received)
    published = stamp(published) if published else None
    if published and published > received:
        raise ValueError("Future-dated observation")
    return dict(id=digest([kind, publisher, key, payload, synthetic, received if kind in ('market', 'social') else None]), kind=kind,
                publisher=publisher, source_key=key, url=url, payload=payload,
                received_at=received, available_at=received, published_at=published,
                synthetic=synthetic)

def market_record(symbol, raw, received, synthetic=False):
    if symbol not in SYMBOLS:
        raise ValueError("Unknown symbol")
    vals = {k: Decimal(str(raw[k])) for k in ("open", "last", "high", "low", "volume")}
    if not all(v.is_finite() for v in vals.values()) or not (
        0 < vals["low"] <= min(vals["open"], vals["last"]) <= max(vals["open"], vals["last"]) <= vals["high"]
        and vals["volume"] >= 0
    ):
        raise ValueError("Invalid market statistics")
    change = float(100 * (vals["last"] / vals["open"] - 1))
    if not math.isfinite(change):
        raise ValueError("Nonfinite price change")
    payload = {k: str(v) for k,v in vals.items()}
    payload.update(symbol=symbol, change_24h_pct=change)
    return observation("market", "coinbase", symbol, f"https://api.exchange.coinbase.com/products/{symbol}/stats",
                       payload, received, synthetic=synthetic)

def market():
    rows, errors = [], []
    for s in SYMBOLS:
        try:
            raw = json.loads(download(f"https://api.exchange.coinbase.com/products/{s}/stats"))
            rows.append(market_record(s, raw, now()))
        except (OSError, ValueError, KeyError, ArithmeticError, TypeError) as exc:
            errors.append(f"{s}: {type(exc).__name__}")
        time.sleep(0.2)
    return rows, errors

def parse_rss(data, received):
    if b"<!DOCTYPE" in data.upper() or b"<!ENTITY" in data.upper():
        raise ValueError("Unexpected XML declaration")
    root = ElementTree.fromstring(data)
    rows, errors = [], []
    for item in root.findall("./channel/item")[:50]:
        try:
            title = (item.findtext("title") or "").strip()[:500]
            url = (item.findtext("link") or "").strip()
            p = urlparse(url)
            if not title or p.scheme != "https" or p.hostname != "www.federalreserve.gov":
                raise ValueError("Invalid RSS entry")
            date = item.findtext("pubDate")
            published = parsedate_to_datetime(date).isoformat() if date else None
            rows.append(observation("news", "federal_reserve", url, url,
                                    {"headline": title}, received, published))
        except (ValueError, TypeError, OverflowError) as exc:
            errors.append(f"RSS entry: {type(exc).__name__}")
    if not rows:
        errors.append("No usable RSS entries")
    return rows, errors

def news():
    return parse_rss(download(FED_RSS), now())

class Headings(HTMLParser):
    def __init__(self):
        super().__init__()
        self.active = None
        self.parts = []
        self.headings = []
    def handle_starttag(self, tag, attrs):
        if tag in ("h1", "h2", "h3", "h4"):
            self.active, self.parts = tag, []
    def handle_data(self, data):
        if self.active:
            self.parts.append(data)
    def handle_endtag(self, tag):
        if tag == self.active:
            value = " ".join(" ".join(self.parts).split())[:300]
            if value:
                self.headings.append(value)
            self.active = None

def web():
    policy = urllib.robotparser.RobotFileParser()
    policy.parse(download(ROBOTS).decode("utf-8").splitlines())
    if not policy.can_fetch(USER_AGENT, FED_PAGE):
        return [], ["Robots policy disallows scraping"]
    delay = policy.crawl_delay(USER_AGENT) or policy.crawl_delay("*") or 1
    if delay > 30:
        return [], ["Crawl delay exceeds pilot budget"]
    time.sleep(max(1, delay))
    data = download(FED_PAGE)
    parser = Headings()
    parser.feed(data.decode("utf-8", errors="replace"))
    if not parser.headings:
        return [], ["No usable headings"]
    return [observation("web", "federal_reserve", FED_PAGE, FED_PAGE,
                        {"page_sha256": hashlib.sha256(data).hexdigest(),
                         "headings": parser.headings[:40]}, now())], []

POSITIVE = {"bullish", "gain", "gains", "rally", "buy", "surge"}
NEGATIVE = {"bearish", "loss", "losses", "crash", "sell", "dump"}

def social(path, received):
    """Authorized local JSONL only; aggregate without retaining account IDs or text."""
    if path is None:
        return [], ["No authorized social export configured"]
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("Social export too large")
    end = datetime.fromisoformat(stamp(received))
    start = end - timedelta(hours=24)
    buckets, seen, errors = {}, set(), []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            platform = row["platform"]
            symbol = row["symbol"]
            ident = str(row["id"])
            text = row["text"]
            date = datetime.fromisoformat(stamp(row["published_at"]))
            if platform not in ("reddit", "x", "other") or symbol not in SYMBOLS or not isinstance(text, str) or not ident:
                raise ValueError("Invalid social row")
            if date > end:
                raise ValueError("Future social row")
            if date < start or (platform, ident, symbol) in seen:
                continue
            seen.add((platform, ident, symbol))
            bucket = buckets.setdefault((platform, symbol), [0, 0, 0])
            words = set(re.findall(r"[a-z]+", text.lower()))
            score = len(words & POSITIVE) - len(words & NEGATIVE)
            bucket[0] += 1
            bucket[1] += int(score > 0)
            bucket[2] += int(score < 0)
        except (ValueError, TypeError, KeyError):
            errors.append("Invalid or future-dated social row")
    rows = []
    for (platform, symbol), (count, positive, negative) in sorted(buckets.items()):
        payload = dict(symbol=symbol, sample_count=count, positive=positive, negative=negative,
                       neutral=count-positive-negative, window_hours=24,
                       methodology="lexical sample; not representative market sentiment")
        rows.append(observation("social", f"authorized_export:{platform}", symbol, None, payload, received))
    if not rows:
        errors.append("No eligible social posts in the preceding 24 hours")
    return rows, errors
