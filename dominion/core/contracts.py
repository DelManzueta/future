"""Versioned, strict paper-only contracts. All monetary arithmetic uses Decimal."""
import hashlib
import json
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from decimal import Decimal, ROUND_DOWN

D=Decimal
ZERO=D(0)
STEP=D("0.00000001")
UNIVERSE=("BTC-USD","ETH-USD","SOL-USD","XRP-USD","ADA-USD","DOGE-USD","LINK-USD","AVAX-USD","LTC-USD","DOT-USD")
AGENTS={"momentum":"momentum","breakout":"breakout","reversion":"mean_reversion"}

def utc():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")

def timestamp(x):
    d=datetime.fromisoformat(x.replace("Z","+00:00"))
    if d.tzinfo is None:
        raise ValueError("Timezone required")
    return d.astimezone(timezone.utc).isoformat(timespec="microseconds")

def decimal(x):
    if isinstance(x,bool):
        raise ValueError("Boolean is not numeric")
    v=D(str(x))
    if not v.is_finite() or abs(v)>D("1000000000000"):
        raise ValueError("Invalid number")
    return v

def quantity(x):
    return max(ZERO,x.quantize(STEP,rounding=ROUND_DOWN))

def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False,default=str)

def digest(x):
    return hashlib.sha256(canonical(x).encode()).hexdigest()

@dataclass(frozen=True)
class Quote:
    id: str
    symbol: str
    at: str
    bid: D
    ask: D
    bid_size: D
    ask_size: D
    source: str
    synthetic: bool
    @classmethod
    def parse(cls,row):
        if not isinstance(row,dict) or set(row)!=set(cls.__dataclass_fields__):
            raise ValueError("Unexpected quote schema")
        q=cls(row["id"],row["symbol"],timestamp(row["at"]),
              *(decimal(row[k]) for k in ("bid","ask","bid_size","ask_size")),
              row["source"],row["synthetic"])
        if (q.symbol not in UNIVERSE or not isinstance(q.id,str) or not 0<len(q.id)<=128
            or not isinstance(q.source,str) or not 0<len(q.source)<=128 or type(q.synthetic) is not bool
            or not ZERO<q.bid<=q.ask or min(q.bid_size,q.ask_size)<=0):
            raise ValueError("Invalid quote")
        return q
    def record(self):
        return json.loads(canonical(asdict(self)))
    @property
    def mid(self):
        return (self.bid+self.ask)/2

@dataclass(frozen=True)
class Policy:
    version: str="paper-v1"
    initial_cash: D=D("3000")
    reserve_pct: D=D("0.10")
    max_order_pct: D=D("0.20")
    max_agent_exposure_pct: D=D("0.30")
    max_total_exposure_pct: D=D("0.25")
    max_drawdown_pct: D=D("0.10")
    max_daily_loss_pct: D=D("0.03")
    max_spread_pct: D=D("0.005")
    fee: D=D("0.009")
    slippage: D=D("0.001")
    latency_seconds: int=1
    intent_ttl_seconds: int=120
    quote_max_age_seconds: int=120
    max_quote_gap_seconds: int=300
    min_order_usd: D=D("10")
    @property
    def fingerprint(self):
        return digest(asdict(self))
    def record(self):
        return json.loads(canonical(asdict(self)))

@dataclass(frozen=True)
class Intent:
    agent: str
    symbol: str
    side: str
    quantity: D
    created_at: str
    evidence_id: str
    reason: str
    def record(self):
        return json.loads(canonical(asdict(self)))
    @classmethod
    def parse(cls,x):
        return cls(x["agent"],x["symbol"],x["side"],decimal(x["quantity"]),timestamp(x["created_at"]),x["evidence_id"],x["reason"])
