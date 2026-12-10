"""Run Dominion's crypto data review, Quant, and independent promotion rules."""
import argparse
import hashlib
import json
import math
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from pathlib import Path

from dominion.market_data.market_replay import DAY, history
from dominion.quant.quant import replay

CONTRACT = (Path(__file__).resolve().parents[1] / "contracts" / "quant_contract.json")


def verify_data(groups, universe, start, end):
    by_day = defaultdict(dict)
    expected = (end-start).days
    issues = []
    for symbol, rows in zip(universe,groups,strict=True):
        valid = set()
        for day, name, opening, high, low, close, _, volume in rows:
            if (name != symbol or day in valid or not start <= day < end
                    or not all(math.isfinite(v) for v in (opening,high,low,close,volume))
                    or not 0 < low <= min(opening,close) <= max(opening,close) <= high
                    or volume <= 0):
                issues.append(f"{symbol}: invalid or duplicate candle on {day}")
                continue
            valid.add(day)
            by_day[day][symbol] = opening,close
        if len(valid) != expected:
            issues.append(f"{symbol}: {len(valid)}/{expected} valid daily candles")
    return by_day,issues


def outcome(run):
    first, last = run["curve"][0],run["curve"][-1]
    return dict(start=first["date"],end=last["date"],days=len(run["curve"]),
                equity=round(last["value"],2),cash=run["cash"],basket=round(last["basket"],2),
                bitcoin=round(last["bitcoin"],2),drawdown_pct=round(100*min(r["drawdown"] for r in run["curve"]),2),
                rebalances=run["rebalances"],halt_date=run["halt_date"],
                modeled_friction=round(run["modeled_friction"],2))


def risk_review(base, stress, rules):
    if base["halt_date"] or stress["halt_date"]:
        return "HALTED", ["A scenario breached the drawdown limit. Strategy version blocked."]
    if base["days"] < rules["minimum_holdout_days"] or base["rebalances"] < rules["minimum_rebalances"]:
        return "INSUFFICIENT_EVIDENCE", ["Minimum holdout length or rebalance count missing."]
    failures = []
    for label, result in (("base",base),("double costs",stress)):
        for benchmark in ("cash","basket","bitcoin"):
            if result["equity"] <= result[benchmark]:
                failures.append(f"{label}: did not beat {benchmark}")
    if failures:
        return "REJECTED", failures
    return "FRESH_REVIEW_REQUIRED", ["Historical result only. Run a new frozen prospective evaluation."]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--end",type=date.fromisoformat,default=datetime.now(timezone.utc).date())
    args = parser.parse_args()
    raw = CONTRACT.read_bytes()
    rules = json.loads(raw)
    universe = rules["universe"]
    split = date.fromisoformat(rules["historical_holdout_start"])
    start = split.replace(year=split.year-1)
    if not split < args.end <= datetime.now(timezone.utc).date():
        parser.error("Choose a completed window ending after the historical holdout start")
    evidence = dict(contract_sha256=hashlib.sha256(raw).hexdigest(),universe=universe,
                    data_source="Coinbase Exchange daily USD candles",paper_promotion=False)
    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            groups = list(pool.map(lambda symbol:history(symbol,start,args.end),universe))
        days, issues = verify_data(groups,universe,start,args.end)
    except (OSError,ValueError,TypeError,KeyError,IndexError) as exc:
        issues = [str(exc)]
    if issues:
        print(json.dumps(dict(evidence,status="QUARANTINED",data_review=issues),indent=2))
        return 2
    calibration = outcome(replay(days,rules,start,split))
    holdout = outcome(replay(days,rules,split,args.end))
    stress = outcome(replay(days,rules,split,args.end,2))
    status, reasons = risk_review(holdout,stress,rules)
    print(json.dumps(dict(evidence,data_review="complete",calibration=calibration,
                          historical_holdout=holdout,double_cost_holdout=stress,
                          status=status,risk_review=reasons),indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
