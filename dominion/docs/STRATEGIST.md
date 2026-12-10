# Agent 3 · Strategist

The Strategist decides which single asset a $10,000 paper account should hold, including the option to keep cash. It runs on the same seven instruments as the Dominion daily market replay. Its monthly decisions are independent of the Arbitrageur and Opportunist.

## Run on Windows

From the future repository root with Python 3.11 or newer:

```sh
git pull
py -m dominion.agents.strategist --end 2026-12-07
py -m dominion.agents.strategist --input market-days.jsonl --decisions
py -m unittest -v dominion.tests.test_strategist
```

Omit the end date to use the rolling two-year window. Use --decisions with either input mode to print dated allocations, momentum scores, purchases and sales before the account summary.

## Rules

- After 64 joint stock/crypto sessions, rank all seven symbols by close-to-close return over 63 joint sessions. Repeat on the first joint session in each subsequent calendar month. Crypto weekends affect portfolio valuation but do not add extra sessions to the ranking.
- Hold the asset with the highest positive score. Ties go to the alphabetically first symbol. Hold cash if every score is zero or negative. Fractional units are allowed. The portfolio can allocate its full balance to one asset, which concentrates risk.
- An allocation made from a completed daily event can first trade on a joint session at least two calendar dates after the signal date. When switching assets, sell at that eligible open and buy at a later joint open. This avoids spending proceeds before a sale and avoids using the crypto open that coincides with signal release. A repeated target stays invested.
- Charge 0.05% adverse execution on each fill, plus a 0.60% fee per crypto leg and zero equity commission. Both are modeling assumptions. Cash earns zero. Equity uses historical price returns without dividends. Closing marks include estimated liquidation costs. Closed equities retain their last observed close on weekends.
- The passive benchmark starts at the same first eligible opening session, buys equal dollar amounts of all seven assets once, and uses the same fill costs and closing valuation. The cash benchmark stays at $10,000.

## Initial replay

Window from December 7, 2024 through December 6, 2026. The first allocation was March 13, 2025 after warm-up. The agent made 22 allocation decisions and 17 simulated fills. The ending values were $10,649.04 for the Strategist, $11,571.75 for equal-weight buy-and-hold, and $10,000 for cash. The largest decline from a previous closing portfolio high was 47.94%. An open Apple position was valued at the end.

The strategy trailed buy-and-hold by $922.71. These figures describe one historical sample using daily bars, simulated fills, fractional positions and no taxes. The ranking rules have not been evaluated on a separate forward sample. The script has no exchange or broker order connection.
