"""Stock desk is deliberately research-only pending approved equity quote/market calendar adapters."""
def status(inbox_count=0):
    return {"department":"stocks","mode":"research_only","intelligence_reports":inbox_count,
            "allocated_trading_capital":"0","execution_enabled":False,
            "blockers":["entitled equity/options quotes","exchange calendars","instrument-specific accounting","prospective evaluation"]}
