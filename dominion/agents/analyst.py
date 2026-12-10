"""Dominion's end-of-day Analyst. Generate a Markdown report from paper research."""
import argparse
import calendar
import io
import json
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from dominion.market_data.market_replay import events, load_window
from dominion.agents.opportunist import audit, read_jsonl
from dominion.agents.strategist import START, replay

DAY = timedelta(days=1)


def money(amount):
    return f"{'-' if amount < 0 else ''}${abs(amount):,.2f}"


def observations(journal, day):
    if journal is None:
        return "No observation journal supplied. Coverage is unknown."
    counts = Counter()
    for event in journal:
        stamp = datetime.fromisoformat(event["utc"])
        if stamp.tzinfo is None:
            raise ValueError("Observation timestamp must include a timezone")
        if stamp.astimezone(timezone.utc).date() != day or event["mode"] != "live":
            continue
        counts["samples"] += 1
        if event.get("skip"):
            counts["unusable"] += 1
        else:
            for row in event["directions"]:
                decision = row["decision"]
                if decision not in ("CANDIDATE", "PASS", "SKIP"):
                    raise ValueError(f"Unknown observer decision {decision}")
                counts[decision] += 1
    if not counts["samples"]:
        return "The supplied journal contains no live observations for this UTC date."
    return (f"{counts['samples']} live snapshots, including {counts['unusable']} unusable snapshots. "
            f"Directional checks yielded {counts['CANDIDATE']} candidates, {counts['PASS']} passes "
            f"and {counts['SKIP']} skips. Candidates are quote estimates and can recur across snapshots.")


def report(stream, day, journal=None):
    rows = []
    for event in stream:
        observed = date.fromisoformat(event["date"])
        if observed > day:
            break
        rows.append(event)
    if not rows or rows[-1]["date"] != day.isoformat():
        raise ValueError(f"Replay does not cover {day}")
    actions = []
    strategy = replay(rows, actions.append)
    prior = replay(rows[:-1]) if len(rows) > 1 else {}
    with io.StringIO() as ledger:
        trades = audit(rows, ledger)
        ledger.seek(0)
        records = [json.loads(line) for line in ledger]
    daily = [r for r in records if r["date"] == str(day)]
    counts = Counter(r["kind"] for r in daily)
    daily_profit = sum(r["net_usd"] for r in daily if r["kind"] == "paper_exit")
    attribution = defaultdict(float)
    for row in records:
        if row["kind"] == "paper_exit":
            attribution[row["symbol"]] += row["net_usd"]
    parts = [f"# Dominion daily report · {day} UTC", "",
             f"Replay starts {rows[0]['date']}. All amounts are simulated USD.", "",
             "## Strategist portfolio", "",
             "| Account | Closing value | Daily change |",
             "|---|---:|---:|"]
    for name, key in (("Strategist", "strategy_value"), ("Equal-weight buy-and-hold", "equal_weight_hold_value"),
                      ("Cash", "cash_value")):
        value = strategy[key]
        parts.append(f"| {name} | {money(value)} | {money(value-prior.get(key, START))} |")
    gap = strategy["strategy_value"] - strategy["equal_weight_hold_value"]
    parts.extend(["", f"Holding: **{strategy['holding']}**. Difference versus buy-and-hold: "
                  f"**{money(gap)}**. Worst drawdown since replay start: {strategy['worst_drawdown_pct']:.2f}%."])
    todays_actions = [a for a in actions if a["date"] == str(day)]
    for action in todays_actions:
        detail = action["target"] if action["kind"] == "allocation" else action["symbol"]
        parts.append(f"- {action['kind'].capitalize()} · {detail}")
    if not todays_actions:
        parts.append("No allocation decision or fill today.")
    parts.extend(["", "## Opportunist trade audit", "",
                  f"Today: {counts['proposal']} proposals, {counts['cancel']} cancellations, "
                  f"{counts['paper_entry']} entries and {counts['paper_exit']} exits. "
                  f"Closed-trade P&L: **{money(daily_profit)}**.",
                  "", f"Since replay start: **{money(trades['closed_net_usd'])}** across {trades['completed']} "
                  f"closed trades ({trades['wins']} winners). {trades['open_positions']} positions open "
                  f"and {trades['pending']} proposals pending. Each proposal uses an independent risk budget."])
    if attribution:
        parts.extend(["", "| Symbol | Cumulative closed P&L |", "|---|---:|"])
        for symbol, profit in sorted(attribution.items(), key=lambda item: -item[1]):
            parts.append(f"| {symbol} | {money(profit)} |")
    parts.extend(["", "## Arbitrageur observations", "", observations(journal, day)])
    return "\n".join(parts) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", type=date.fromisoformat, help="Inclusive UTC report date")
    parser.add_argument("--input", type=Path, help="Existing Dominion market replay JSONL")
    parser.add_argument("--observations", type=Path, help="Optional Arbitrageur JSONL journal")
    parser.add_argument("--output", type=Path, help="Save Markdown to a new file")
    args = parser.parse_args()
    today = datetime.now(timezone.utc).date()
    if args.input:
        rows = list(read_jsonl(args.input)) if args.as_of is None else read_jsonl(args.input)
        if isinstance(rows, list) and not rows:
            parser.error("Replay is empty")
        day = args.as_of or date.fromisoformat(rows[-1]["date"])
    else:
        day = args.as_of or today-DAY
    if day >= today:
        parser.error("Choose a completed UTC day")
    if not args.input:
        end = day+DAY
        start = end.replace(year=end.year-2, day=min(end.day, calendar.monthrange(end.year-2,end.month)[1]))
        rows = events(load_window(start, end, Path.home()/".dominion"/"history", False))
    markdown = report(rows, day, read_jsonl(args.observations) if args.observations else None)
    if args.output:
        with args.output.open("x", encoding="utf-8") as out:
            out.write(markdown)
        print(f"Saved {args.output}")
    else:
        print(markdown, end="")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, IndexError) as error:
        sys.exit(f"Analyst stopped: {error}")
