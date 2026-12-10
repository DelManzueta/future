"""Chronological held-out experiment using the same paper runtime and double-cost stress."""
from dataclasses import replace
from decimal import Decimal as D
from dominion.core.contracts import Policy

def evaluate(quotes,make_run):
    """Frozen rules; no tuning against holdout. make_run returns independent replay report."""
    if len(quotes)<60:
        return {"status":"INSUFFICIENT_EVIDENCE","minimum_quotes":60}
    split=len(quotes)//2
    # Never divide events with identical timestamps between windows.
    while split<len(quotes) and quotes[split].at==quotes[split-1].at:
        split+=1
    if split<30 or len(quotes)-split<30:
        return {"status":"INSUFFICIENT_EVIDENCE","reason":"too few distinct chronological observations"}
    p=Policy()
    calibration=make_run(quotes[:split],p)
    holdout=make_run(quotes[split:],p)
    stress=make_run(quotes[split:],replace(p,fee=p.fee*2,slippage=p.slippage*2))
    by={r["agent"]:r for r in stress["leaderboard"]}
    decisions={}
    for r in holdout["leaderboard"]:
        s=by[r["agent"]]
        if r["halted"] or s["halted"]: verdict="HALTED"
        elif min(r["closed"],s["closed"])<20: verdict="INSUFFICIENT_EVIDENCE"
        elif D(r["return"])<=0 or D(s["return"])<=0: verdict="REJECTED"
        else: verdict="FRESH_PROSPECTIVE_REVIEW_REQUIRED"
        decisions[r["agent"]]=verdict
    return {"status":"historical_experiment_only","calibration":calibration,"holdout":holdout,
            "double_cost_holdout":stress,"decisions":decisions,"promotion_authorized":False,
            "benchmark":"cash (zero yield); asset-matched hold benchmark not yet included",
            "synthetic":any(q.synthetic for q in quotes)}
