"""Read-only Coinbase Exchange top-of-book snapshots; no credentials or orders."""
import json
import time
from urllib.request import Request,build_opener,HTTPRedirectHandler
from dominion.core.contracts import UNIVERSE,Quote,utc,digest

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

def fetch_quote(symbol):
    if symbol not in UNIVERSE:
        raise ValueError("Symbol not allowlisted")
    url=f"https://api.exchange.coinbase.com/products/{symbol}/book?level=1"
    start=time.monotonic()
    with build_opener(NoRedirect()).open(Request(url,headers={"User-Agent":"DominionPaper/1"}),timeout=5) as r:
        data=r.read(65537)
    if len(data)>65536 or time.monotonic()-start>5:
        raise ValueError("Oversized or slow snapshot")
    raw=json.loads(data)
    bid,ask=raw["bids"][0],raw["asks"][0]
    at=utc()
    row={"id":digest([symbol,at,raw]),"symbol":symbol,"at":at,"bid":bid[0],"ask":ask[0],
         "bid_size":bid[1],"ask_size":ask[1],"source":"coinbase_exchange_l1_receipt_time","synthetic":False}
    q=Quote.parse(row)
    if q.bid>=q.ask:
        raise ValueError("Locked or crossed book")
    return q
