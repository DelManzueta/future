"""Local research worker. No broker, credentials, or order submission."""
import argparse
import json
import time
import tempfile
from pathlib import Path
from . import providers
from .engine import schedule, run_one
from .store import Store
from .roles import ROLES

def demo():
    with tempfile.TemporaryDirectory() as d:
        store = Store(Path(d)/"demo.sqlite")
        try:
            at = providers.now()
            store.enqueue("demo-market","market",at)
            fixture = providers.market_record("SOL-USD",{"open":"100","last":"104","high":"106","low":"99","volume":"500"},at,True)
            collectors = {"market":lambda:([fixture],[])}
            while run_one(store,collectors=collectors):
                pass
            print(json.dumps(store.latest_report(),indent=2))
        finally:
            store.close()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=("roles","demo","once","worker","report","inbox"))
    p.add_argument("--db",type=Path,default=Path.home()/".dominion"/"research.sqlite")
    p.add_argument("--social-file",type=Path)
    p.add_argument("--department",choices=("crypto","stocks"),default="crypto")
    args=p.parse_args()
    if args.command=="roles":
        print(json.dumps({k:vars(v) for k,v in ROLES.items()},indent=2))
        return
    if args.command=="demo":
        demo()
        return
    args.db.parent.mkdir(parents=True,exist_ok=True)
    store=Store(args.db)
    try:
        if args.command=="inbox":
            print(json.dumps(store.inbox(args.department,providers.now()),indent=2))
            return
        if args.command=="report":
            print(json.dumps(store.latest_report() or {"status":"no_report"},indent=2))
            return
        while True:
            schedule(store,providers.now())
            while run_one(store,args.social_file):
                pass
            if args.command=="once":
                print(json.dumps(store.latest_report() or {"status":"no_report"},indent=2))
                return
            time.sleep(15)
    except KeyboardInterrupt:
        pass
    finally:
        store.close()

if __name__=="__main__":
    main()
