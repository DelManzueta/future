"""Rebuild BTC/USD books. A reconnect always requires a new snapshot."""
import json
from decimal import Decimal as D


class BadBook(ValueError):
    pass


class Book:
    def __init__(self, venue):
        self.venue = venue
        self.reset()

    def reset(self):
        self.seq = None
        self.at = None
        self.bids, self.asks = {}, {}

    def apply(self, raw, now):
        msg = json.loads(raw, parse_float=D)
        if msg.get("error") or msg.get("type") == "error" or msg.get("channel") == "error":
            raise BadBook("exchange error")
        if self.venue == "coinbase":
            if msg.get("channel") != "l2_data":
                return False
            seq = int(msg["sequence_num"])
            records = [e for e in msg["events"] if e["product_id"] == "BTC-USD"]
            if not records:
                return False
            snapshot = records[0]["type"] == "snapshot"
            first = seq
            levels = [(u["side"],u["price_level"],u["new_quantity"]) for e in records for u in e["updates"]]
        else:
            data = msg.get("data",msg)
            if not isinstance(data,dict) or data.get("e") != "depthUpdate":
                return False
            if data.get("s","").lower() != "btcusd":
                return False
            first, seq = int(data["U"]), int(data["u"])
            snapshot = self.seq is None
            levels = [(side,p,q) for side,key in (("bid","b"),("offer","a")) for p,q in data[key]]
        if self.seq is not None and seq <= self.seq:
            return False
        if not snapshot and (self.seq is None or not first <= self.seq+1 <= seq):
            raise BadBook("sequence gap or missing snapshot")
        if snapshot:
            self.reset()
        for side, price, size in levels:
            p,q = D(price),D(size)
            if side not in ("bid","offer") or not (p.is_finite() and q.is_finite() and p>0 and q>=0):
                raise BadBook("invalid level")
            book = self.bids if side=="bid" else self.asks
            if q:
                book[p] = q
            else:
                book.pop(p,None)
        if not self.bids or not self.asks or max(self.bids)>=min(self.asks):
            raise BadBook("empty or crossed book")
        self.seq, self.at = seq, now
        return True
