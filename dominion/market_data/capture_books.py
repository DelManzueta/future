"""Record public BTC/USD WebSocket frames in a new SQLite capture."""
import argparse
import asyncio
import hashlib
import json
import sqlite3
import time
import uuid
from pathlib import Path

from websockets.asyncio.client import connect

CONTRACT = (Path(__file__).resolve().parents[1] / "contracts" / "eval_contract.json")
FEEDS = {
    "coinbase": ("wss://advanced-trade-ws.coinbase.com", [
        {"type":"subscribe","product_ids":["BTC-USD"],"channel":channel}
        for channel in ("level2","heartbeats")]),
    "gemini": ("wss://ws.gemini.com?snapshot=-1", [
        {"id":"1","method":"subscribe","params":["btcusd@depth@100ms"]}]),
}


async def record(path, seconds):
    path.touch(exist_ok=False)
    db = sqlite3.connect(path)
    db.execute("pragma journal_mode=wal")
    db.execute("create table frames(id integer primary key, ns integer, utc_ns integer, venue text, session text, kind text, raw text)")
    def write(venue, session, kind, raw):
        db.execute("insert into frames(ns,utc_ns,venue,session,kind,raw) values(?,?,?,?,?,?)",
                   (time.monotonic_ns(),time.time_ns(),venue,session,kind,raw))

    async def feed(venue):
        from dominion.market_data.book_health import Book, BadBook
        url, messages = FEEDS[venue]
        backoff = 1
        while True:
            session = uuid.uuid4().hex
            book = Book(venue)
            write(venue,session,"connect","")
            try:
                async with connect(url,open_timeout=10,max_size=32*1024*1024) as ws:
                    for message in messages:
                        await ws.send(json.dumps(message))
                    last_update = time.monotonic()
                    while True:
                        raw = await asyncio.wait_for(ws.recv(),5)
                        if isinstance(raw,bytes):
                            raw = raw.decode()
                        write(venue,session,"frame",raw)
                        if book.apply(raw,time.monotonic_ns()):
                            last_update = time.monotonic()
                            backoff = 1
                        if time.monotonic()-last_update > 5:
                            raise BadBook("no usable depth update within five seconds")
            except Exception as error:
                # Storage failure must terminate the capture.
                if isinstance(error, sqlite3.Error):
                    raise
                write(venue,session,"disconnect",str(error)[:300])
                await asyncio.sleep(backoff)
                backoff = min(30,backoff*2)

    write("system","","start",hashlib.sha256(CONTRACT.read_bytes()).hexdigest())
    async def flush():
        while True:
            db.commit()
            await asyncio.sleep(1)
    tasks = [asyncio.create_task(feed(v)) for v in FEEDS] + [asyncio.create_task(flush())]
    try:
        done, _ = await asyncio.wait(tasks,timeout=seconds,return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks,return_exceptions=True)
        write("system","","stop","")
        db.commit()
        db.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("path",type=Path)
    p.add_argument("--seconds",type=int,default=600)
    a = p.parse_args()
    if a.seconds < 1:
        p.error("Duration must be positive")
    asyncio.run(record(a.path,a.seconds))
