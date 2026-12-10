"""Declarative missions, triggers and tool permissions (no trading permissions)."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Role:
    mission: str
    tools: tuple[str, ...]
    cadence_seconds: int
    deliverable: str

ROLES = {
    "market": Role("Monitor broad crypto price and volume conditions", ("coinbase_stats",), 300, "Timestamped market snapshot"),
    "web": Role("Monitor approved public regulatory pages", ("fed_calendar",), 3600, "Page-change evidence"),
    "news": Role("Monitor official economic announcements", ("fed_rss",), 900, "Source-linked headlines"),
    "social": Role("Measure activity and lexical sentiment in authorized exports", ("local_social_export",), 900, "Aggregate social activity"),
    "quant": Role("Compute descriptive market statistics and identify unusual moves", ("read_evidence",), 900, "Evidence-linked hypotheses"),
    "validator": Role("Review source coverage, timing, and corroboration", ("read_evidence", "publish_report"), 900, "Research-only intelligence report"),
}
SYMBOLS = ("BTC-USD", "ETH-USD", "SOL-USD", "XRP-USD", "ADA-USD", "DOGE-USD", "LINK-USD", "AVAX-USD", "LTC-USD", "DOT-USD")
