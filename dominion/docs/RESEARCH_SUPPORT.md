# Dominion research and support

Research produces a dated evidence brief for the seven assets in the historical replay. Support checks whether Coinbase Advanced and Gemini Exchange supplied usable simultaneous BTC/USD books. Both run on demand. The experiment tests whether the quoted spread can survive retail costs and plausible delays. It uses no keys, accounts or external AI services.

## Windows quick start

Run from the future repository root with Python 3.11 or newer. The research brief downloads public daily history into the existing local cache. Only the streaming recorder needs the websockets package.

```sh
git pull
py -m dominion.agents.research --as-of 2026-12-06
py -m pip install "websockets==16.0"
py -m dominion.market_data.capture_books smoke.db --seconds 600
py -m dominion.agents.support smoke.db
py -m unittest discover -s dominion/tests -t . -v
```

Use a new capture filename each run. Keep the database on local disk. Allow space for high-volume raw order-book frames. Measure actual bytes per hour in the ten-minute smoke test before planning a multi-day run. Keep captures off GitHub. The SQLite writer commits approximately once a second and closes on a normal stop. A crash can lose the final uncommitted second. Report files can be regenerated locally.

## Experiment sequence

1. Review `dominion/contracts/eval_contract.json`. Calibrate for seven days on the intended machine. Check both venues, storage and trusted coverage. Save the Git commit and contract version used.
2. Freeze code, configuration and assumptions. Record fourteen fresh days in a separately named file. The recorder stores the contract hash and Support rejects mismatches. The operator controls the calibration/evaluation split and build version. Start from a fresh file if the build changes.
3. Replay at 50, 150 and 400 ms. The deterministic admission checks require two fresh books, enough BTC and USD at the correct venues, sufficient visible depth and positive proceeds after fees. Books expire individually after 500 ms even if both went stale together. Missing sequences invalidate the session until reconnection. Reconnects request new snapshots.
4. The replay delays both legs, applies price limits, charges fees to the actual filled amounts and attempts to flatten unmatched inventory after 250 ms. Failed recovery halts that scenario. It assumes visible depth is available, fractional units can fill and the local receive clock approximates what the simulator could observe. Market impact, exchange-engine timing and order priority remain unmeasured.
5. Compare equity against all-cash and matched starting inventory using the last trustworthy common mark. Each venue has separate USD and BTC balances. Transfers are disabled. Depleted inventory blocks a direction until reverse trading replenishes it. Opportunity counts measure observed updates and can include repeats.

Support counts trusted overlap over elapsed capture time. A short, abruptly terminated or low-coverage run is inconclusive. For a qualifying fourteen-day capture the base case must have at least twenty paired attempts with matched fills and positive excess versus holding; the slow replay must retain at least half that excess. A surviving run still needs per-day concentration and injected miss-rate review. The script cannot authorize live trading. The capture does not measure exchange clock offset or residential one-way latency. Capture on your intended network to assess that environment.

## Fee and data provenance

Retail cost settings are 0.90% for Coinbase Advanced US spot and 1.20% for Gemini spot takers. The standalone REST observer uses the same default fee rates for arithmetic comparisons. Its Coinbase Exchange REST endpoint remains useful as a connectivity check. The streaming experiment uses Coinbase Advanced. Historical Opportunist and Strategist experiments retain the cost assumptions in their original reports.

- [Coinbase Advanced US fee announcement](https://www.coinbase.com/blog/were-lowering-fees-for-many-active-traders-on-coinbase-advanced)
- [Gemini spot fee schedule](https://www.gemini.com/fees/activetrader-fee-schedule)
- [Coinbase Advanced market-data streams](https://docs.cdp.coinbase.com/coinbase-app/advanced-trade-apis/websocket/websocket-endpoints)
- [Gemini differential depth and initial snapshot semantics](https://developer.gemini.com/trading/websocket/streams)
- [Historical research data and market calendars](MARKET_REPLAY.md)
