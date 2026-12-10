# Dominion department runtime — operator guide

## Implemented scope
One local Python 3.11+ application. All capital, orders and fills are simulated. No broker APIs, leverage, private keys, automatic paid API calls or live order placement. Existing research and sandbox remain independently runnable. Stocks/options stay research-only; crypto uses an experimental public quote paper loop.

| Department | Runnable implementation |
|---|---|
| Crypto | Three experimental desks: momentum, breakout, mean reversion. Long-only; one open position per agent. |
| Stocks | Research-only status and research inbox; no trading budget. |
| Research | Existing persistent scheduler, public-data adapters and department inboxes. |
| Risk & Compliance | Deterministic cash, exposure, spread, latency, quote freshness, daily loss and drawdown checks. |
| Execution | Modeled IOC against a strictly later quote; modeled fees, slippage, partial fills and shared displayed liquidity. |
| Quantitative R&D | Chronological calibration/holdout and double-cost stress, cash benchmark, no automatic promotion. |
| Portfolio | Separate cash/inventory accounts, reserve, cost basis, realized P&L, allocation proposals. |
| Performance & Evolution | Six reproducible archetype blends influence entry evidence thresholds, scores, five ranks, proposed knowledge/capital tiers and challenger/team review flags. |
| Audit & Investigation | Durable local hash chain, deterministic replay and independent cash/inventory/fee reconciliation. |
| Technology & Operations | Doctor, provider incident journal, restartable SQLite storage, CLI and regression CI. |

Important: rank changes are recommendations, not changes to balances or access. Challenger trial function proposes hierarchy after explicit approval and a sample gate; actual agents are not automatically spawned, promoted or subordinated. No automatic personality mutation, cross-agent knowledge requests, or team expansion is connected yet. Research inboxes exist and status reads their counts; research signals are not fed automatically into trading decisions. Stock quote adapters, on-chain and live social feeds, options pricing, Ollama reasoning and dashboard remain separate follow-up work.

## Policy defaults (paper assumptions, not recommendations)
Starting paper capital $3,000, 10% reserve, equal $900 accounts. Order cap 20% of agent equity, agent exposure 30%, global exposure 25% of current equity; entry fee 0.9% and exit fee 0.9%, modeled adverse slippage 0.1% each side. Halt new risk at 10% drawdown or 3% UTC-day loss (checked on observations, gaps can exceed thresholds). Quotes have a 120s intent lifetime; history resets after a five-minute observation gap. Entry decisions are made after observing a quote; fills use a later same-symbol quote at least one second later, with shared top-of-book quantity. An exit may be delayed or unavailable. Time exit is requested after 30 minutes or on a new UTC day, not guaranteed. All thresholds are experimental and uncalibrated. Policy fingerprint is stored with the database; changing it requires a new database.

The paper worker polls fixed Coinbase Exchange public level-one books sequentially. Receive time is local, not verified exchange-origin time. This is low-frequency observation, not exchange-grade tick data; latency/queue priority/market impact and actual fill probability are unknown. Historical replay inputs must use the quote JSONL contract, not the older daily candle JSONL. Never label generated fixtures as real data. Default data location is outside Git, ~/.dominion/.

## Start
See [STARTUP_CHECKLIST.md](STARTUP_CHECKLIST.md). Use two Terminal windows for research and paper worker. No separate server needed. Stop with Ctrl+C; a sleeping Mac cannot collect data. A fixed-size sample run with --cycles 1 tests connectivity. A green regression suite validates software behavior, not market connectivity or profitability.

## Quote contract
Each JSONL record contains id (unique), symbol (allowlisted crypto USD pair), at (timezone-aware observation availability), bid, ask, bid_size, ask_size (positive decimal strings), source and synthetic (boolean). Example invented fixture:
```json
{"id":"fixture-1","symbol":"SOL-USD","at":"2025-01-01T12:00:00Z","bid":"99.98","ask":"100.02","bid_size":"10","ask_size":"10","source":"fixture","synthetic":true}
```
The demo runs in memory. External replay rejects synthetic records. The quant command can test synthetic or external input but never mixes them and never approves live trading. Use only authorized external data with reliable provenance. The runtime does not independently attest imported records as genuine.

## Limitations and next validation
- The research sources and Coinbase quote worker require a target-network smoke test. No external feeds are exercised by offline CI.
- The paper runtime is single-machine, single worker per DB. Local database hash checks are not cryptographic third-party attestation. Back up using the SQLite backup API, not by copying a live WAL database.
- Ranking needs comparable evidence windows, asset benchmarks, independent prospective results and human review before capital changes. No automatic financial authorization.
- The desktop must be awake, clock accurate and network stable. Incidents are retained locally; this build does not auto-start at login or supervise process crashes.
