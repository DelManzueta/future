# Agent 2 · Opportunist

The Opportunist proposes long trades when a stock, ETF, or cryptocurrency closes above its highest price from the preceding 20 observed sessions. It also runs a local paper audit that follows each proposal to cancellation or exit. Its rules are fixed and inspectable. There are no model API calls, broker connections, or real orders.

## Run on Windows

From the future repository root in Git Bash or PowerShell with Python 3.11 or newer:

```sh
git pull
py -m dominion.agents.opportunist --end 2026-12-07 --ledger opportunist-run.jsonl
```

The terminal prints a summary. The new ledger contains proposal, paper_entry, paper_exit and cancel events joined by proposal ID. Use a new filename for each run, or omit --ledger for a summary only. To use the JSONL previously exported by market_replay.py, run:

```sh
py -m dominion.agents.opportunist --input market-days.jsonl
py -m unittest -v dominion.tests.test_opportunist
```

With no arguments, the agent uses Dominion's rolling two-year market replay and its local cache. Equity lookbacks and holding periods count trading sessions. Crypto counts calendar days.

## From signal to exit

1. Compare today's close with the previous 20 highs. On a breakout, propose buying at the first session open strictly after the replay release. The stop is the lowest low of the preceding five sessions. Each symbol can have one pending proposal or open trade.
2. The replay releases completed bars at the following UTC midnight. A US equity uses its next available session open. Crypto skips the midnight open that coincides with release, then uses the following day's open.
3. Cancel if the market opens at or below the proposed stop. Otherwise size fractional units for a simulated $10 loss at the stop, including assumed costs, capped at $1,000 purchase cost per position. A gap through the stop can lose more than $10.
4. Sell at the stop, or at the opening price if it gaps below the stop. Otherwise exit at the close of the tenth observed bar including entry day. The paper audit checks the stop on entry day and gives it priority on the time-exit day.
5. Each entry and exit assumes 5 basis points of adverse execution. Crypto also assumes a 0.60% fee per leg, equities a zero commission. These are research settings. The ledger records modeled fills. Open and pending trades are counted separately at the boundary; closed net dollars exclude them.

## First two-year audit

December 7, 2024 through December 6, 2026 across SPY, QQQ, IWM, AAPL, MSFT, BTC-USD and ETH-USD. The run generated 118 proposals and closed all 118. Of those, 55 made money. Modeled net P&L was **−$80.97**. The cached-data and exported-JSONL entry points produced the same summary.

The audit sizes each trade independently and assumes sufficient cash for simultaneous positions. Its dollar sum is not a return on a funded portfolio. It uses the replay's historical OHLC, omits dividends, and approximates fills from daily bars. The experiment provides a baseline for forward paper observation. It does not establish profitability.
