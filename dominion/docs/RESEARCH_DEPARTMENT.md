# Research and intelligence department

Phase 1 is a deterministic, read-only local research worker. It is separate from the existing trading strategies and sandbox. No live orders, model calls, paid APIs or credentials are used.

## Run from the future repository root (Python 3.11+)
- python3 -m dominion.departments.research roles — list missions and tool permissions.
- python3 -m dominion.departments.research demo — offline synthetic end-to-end pipeline in a temporary database.
- python3 -m dominion.departments.research once — collect public sources and generate a report; failures appear in coverage.
- python3 -m dominion.departments.research worker — foreground recurring worker, Ctrl+C to stop.
- python3 -m dominion.departments.research report — print most recent persisted validated-structure report.
- python3 -m dominion.departments.research inbox --department crypto — read the latest 20 reports for a department; use stocks for the other inbox.
- Add --social-file /absolute/path/to/authorized.jsonl to once or worker for an authorized social export.
- Add --db /absolute/path/to/research.sqlite to select a database outside Git.

Default database: ~/.dominion/research.sqlite. Keep it local. The Mac must remain awake; missed intervals are not backfilled. Use a single worker initially. SQLite persists job leases, coverage and evidence. A crashed job can be reclaimed up to three attempts; completed failed jobs are visible and not silently retried. Schedule slots deduplicate recurring work.

## Teams
Market: ten Coinbase Exchange spot USD pairs, 24-hour stats every five minutes. Web: Federal Reserve FOMC calendar headings and page fingerprint hourly, obeying robots policy and bounded requests. News: Federal Reserve public RSS headlines every 15 minutes. Social: authorized local JSONL sample every 15 minutes, no account data or text retained; simple positive/negative word counts, not a calibrated sentiment model. Quant: descriptive 24-hour changes and an illustrative 3% absolute-change investigation trigger. Validator: point-in-time evidence checks, coverage and provenance; does not independently confirm causality or profitability. New evidence automatically queues a quant investigation, which queues a validator report. Validated-structure, non-synthetic reports are atomically delivered to persistent crypto and stocks inboxes. Trading agent consumers are not wired yet. Market snapshots expire after 15 minutes; social aggregates expire after 45 minutes.

Social JSONL fields: platform (reddit, x, other), symbol (e.g. SOL-USD), id, text, published_at (ISO timezone required). Provide only content you are authorized to process. Duplicates and future posts excluded. No Reddit or X API is activated yet. Source availability, site terms and provider entitlements must be verified before adding feeds. Official Fed RSS directory: https://www.federalreserve.gov/feeds/feeds.htm

## Evidence and next work
Every observation has an ID, source, receipt/availability time, publisher and synthetic marker. The worker stores the earliest receipt for identical static evidence, and records fresh market/social snapshots separately; no evidence is exposed before availability. RSS and web items from the Fed count as one publisher. Reports do not turn headlines or social activity into trades. The initial web scraper captures headings and a page fingerprint, not a general crawler. Market stats are snapshots, not tick-level or executable quotes. Live network connectivity has not been verified by offline CI. Source coverage is narrow (no stock price, independent news, social API or on-chain feeds yet). Future additions: independently sourced news and licensed social feeds, richer analytics, model-backed research with bounded tools, outcome-based scoring, knowledge registry and inter-agent messaging.
