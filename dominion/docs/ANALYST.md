# Agent 4 · End-of-day Analyst

The Analyst reads completed Dominion replay days and creates a daily Markdown report. It runs the existing Strategist and Opportunist calculations and can read the Arbitrageur's observation journal. It needs Python 3.11+ and the same market data as the replay. It operates on demand.

## Windows quick start

From the future repository root:

```sh
git pull
py -m dominion.agents.analyst --as-of 2026-12-06 --output daily-2026-12-06.md
```

The date is inclusive and uses UTC. Omit it to report on the last completed UTC day. Leave out --output to print the report. A named output file must be new.

To compare several report dates from a fixed research window, pass the same exported replay each time:

```sh
py -m dominion.agents.analyst --input market-days.jsonl --as-of 2026-12-04
py -m dominion.agents.analyst --input market-days.jsonl --as-of 2026-12-05
```

With --input alone, the report uses the last day in the file. With no input file, the Analyst loads the two-year window ending on the report date. Moving that window also moves the strategies' warm-up period. Each daily change shown in one report uses the same start date for both valuations.

To include recorded Arbitrageur activity, add --observations observations.jsonl. Only live snapshots recorded on the requested UTC date count. The report distinguishes a missing journal, a journal with no matching live data, whole snapshots skipped and directional checks skipped.

## Reading the numbers

The Strategist table shows closing account values and changes since the prior replay day. Holdings can change in value on days with no fills. Cash and equal-weight buy-and-hold use the Strategist's own benchmark assumptions.

The Opportunist section counts today's proposals, cancellations, entries and exits. Daily and cumulative P&L use closed trades after modeled costs. Open positions and pending proposals are counted separately. Symbol attribution shows which instruments contributed the gains and losses. Independently sized trade P&L and funded portfolio values have different meanings and should be reviewed separately.

The Arbitrageur observes quoted opportunities. A candidate can recur across samples and has no realized trading P&L.

## Verification

```sh
py -m unittest discover -s dominion/tests -t . -v
```

On the December 6, 2026 replay the Strategist held AAPL at $10,649.04. Its Sunday change was $0.00, while its benchmark gained $134.34. The Opportunist had no exits that day and cumulative closed P&L of −$80.97. Cached prices and the equivalent exported replay produced identical reports.
