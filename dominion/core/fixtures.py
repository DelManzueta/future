"""Deterministic synthetic fixtures; never mix with externally captured data."""
from datetime import datetime,timedelta,timezone
from decimal import Decimal as D
from .contracts import Quote

def quotes(count=240):
    start=datetime(2025,1,1,12,tzinfo=timezone.utc)
    for i in range(count):
        # Alternating ramps create entries and exits; no random or actual market data.
        phase=i%24
        mid=D("100")+(D(phase if phase<12 else 24-phase)*D(".6"))
        yield Quote.parse({"id":f"fixture-{i}","symbol":"SOL-USD",
            "at":(start+timedelta(seconds=15*i)).isoformat(),"bid":str(mid-D(".02")),
            "ask":str(mid+D(".02")),"bid_size":"100","ask_size":"100",
            "source":"synthetic_fixture","synthetic":True})
