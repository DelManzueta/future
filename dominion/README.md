# Project Dominion

Dominion is a paper-trading research project. Its first agent, the Arbitrageur, asks how much a specified quantity of Bitcoin would cost to buy on one exchange and how much the other exchange would pay for it. It checks Coinbase and Gemini in both directions. The output is an estimate from public order books. A candidate earns no money until both orders actually fill and inventory costs are accounted for.

## Research and support

Use the [research and support guide](docs/RESEARCH_SUPPORT.md) for historical evidence briefs, feed diagnostics and the latency-aware four-balance paper experiment. The REST observer below is a connectivity and arithmetic check.

## Run on Windows

Install Python 3.11 or newer. In Git Bash or PowerShell, run:

```sh
git clone https://github.com/DelManzueta/future.git
cd future
py -m dominion.agents.arbitrageur --demo
py -m dominion.agents.arbitrageur
```

The demo uses invented quotes to demonstrate how costs can erase a visible gap. The second command takes one live snapshot from each exchange. No keys, accounts, packages, or AI subscriptions are required. On macOS or Linux use python3 in place of py.

To observe for roughly five minutes, with five seconds between completed samples:

```sh
py -m dominion.agents.arbitrageur --samples 60 --interval 5 --journal observations.jsonl
```

Each line in the optional journal records one observation, including input books, request times, cost assumptions, and both directional results or a data error. Restarting appends new observations. Ctrl+C stops the run.

## Read a result

For the requested size (default 0.01 BTC), the agent walks visible asks on the buying venue and bids on the selling venue. If either side has too little depth, it skips that direction. Otherwise:

- Gross spread = sale proceeds minus purchase cost.
- Estimated net = gross spread minus both taker fees, the execution allowance on both legs, and an inventory-rebalancing allowance.
- Break-even fee budget = the total dollars available for both fees after those allowances. A negative budget means even zero trading fees would be insufficient.

CANDIDATE means the estimated net exceeds zero. PASS means it does not. SKIP means the data could not support a comparison. Repeated candidates may describe the same opportunity. Never add snapshot estimates together as realized profit.

## Cost assumptions

The defaults are illustrative: 90 basis points for Coinbase Advanced US retail, 120 for Gemini ActiveTrader, 5 per leg for adverse execution, and 5 on the purchase value for rebalancing. One basis point is 0.01%. Replace the examples with your applicable fee tiers and run sensitivity checks:

```sh
py -m dominion.agents.arbitrageur --size 0.005 --coinbase-fee-bps 90 --gemini-fee-bps 120 --execution-bps 10 --rebalance-bps 8
```

The agent requests the books concurrently and skips slow requests or widely separated arrivals. Those checks measure local timing. Snapshots can still contain stale exchange data or disappear before execution. This version assumes available cash and BTC at the respective venues. It places no orders and does not maintain balances.

## Review with Gemini

Start with the demo. Independently reproduce its two directional estimates, then review the fee inputs, depth handling, and timing checks. The streaming experiment uses separate venue balances, delayed paper fills, and one-leg recovery. Compare its results with holding the starting BTC inventory before considering any live execution.

## Exchange references

- [Coinbase product order book](https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-book)
- [Gemini current order book](https://developer.gemini.com/trading/rest-api/market-data/get-current-order-book)
- [Coinbase fee tiers](https://help.coinbase.com/en/coinbase/trading-and-funding/advanced-trade/advanced-trade-fees)
- [Gemini API fee tiers](https://www.gemini.com/fees/activetrader-fee-schedule)

## Current folder layout

Run the module commands from the `future/` repository root. On macOS use `python3` rather than `py`.

- `agents/`: existing analyst, arbitrageur, opportunist, strategist, research and support roles.
- `market_data/`: market replay, book health and public-data capture.
- `quant/`: deterministic quant and risk review.
- `simulation/`: paper-pair accounting.
- `contracts/`: unchanged evaluation and quant JSON contracts.
- `integrations/`: read-only MCP implementation; `dominion_mcp.py` remains a compatibility launcher.
- `docs/`: existing role and operation guides.
- `tests/`: existing offline test suite.

Run tests from the repository root: `python3 -m unittest discover -s dominion/tests -t . -v`.

The previous flat script paths have been replaced by Python module commands. This is an organization-only refactor, not a new trading feature.

## Research department

See [Research and intelligence department](docs/RESEARCH_DEPARTMENT.md). Run `python3 -m dominion.departments.research demo` for the offline pipeline or `python3 -m dominion.departments.research once` for public-source collection. No orders are placed.

## Integrated department runtime

Start with the [Mac startup checklist](docs/STARTUP_CHECKLIST.md) and [department runtime guide](docs/DEPARTMENT_RUNTIME.md). `python3 -m dominion doctor`, `python3 -m dominion demo`, `python3 -m dominion worker --cycles 1`, and `python3 -m dominion audit --mode prospective_paper` run the integrated paper-only workflow. The existing standalone research and simulation experiments remain independently runnable. No live order execution exists.
