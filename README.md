# Future

Future brings Dominion's crypto research agents together with the trading-sandbox simulation engine in one repository. The two components remain isolated so the higher-level research and market replay tools do not inherit the sandbox's assumptions or vice versa.

## Components

- [Dominion](dominion/README.md): public-market-data research, broad-crypto strategy experiments, deterministic quant/risk review, and a read-only MCP bridge for StarNet.
- [Trading Sandbox](sandbox/README.md): local dashboard and historical bar replay with optional simulated trading. It has no live broker connection.

## Quick start

Both components use Python 3.11+ and have separate instructions. Start with each component's README. Trading Sandbox starts at `http://127.0.0.1:8765`; Dominion's commands run from its own folder.

## Safety and evidence

This repository is for research and simulation. It does not place trades. Synthetic fixtures and paper results are not evidence of a profitable strategy. Verify real-data provenance, fees, spread, slippage, fractional sizing, and execution assumptions before interpreting a result. Keep credentials out of the repository; current research tools use public market data and expose no order-placement capability.

## Merge layout

```text
dominion/   Dominion research and crypto-specific tools
sandbox/    Trading Sandbox replay engine, dashboard, prompts, and tests
```

The components keep their original READMEs, plans, tests, and configuration. The root README is the shared entry point.

## Dominion technical plan
**Build specification • 9 December 2026 • DelManzueta/future**

### Decision

Build one local application that Del can run from his own repository. Use Python for research, replay, portfolio accounting and orchestration. Run one local language model through Ollama for text interpretation and explanation. Start with two model-backed roles, one analyst and one lead. The other departments become jobs with explicit inputs and outputs. Start a job when evidence arrives or a scheduled run is due. This keeps an idle department from consuming inference time.

**Existing baseline.** The repository contains Dominion's public BTC book observer, seven-asset historical research, quant and risk tools, a read-only MCP interface and a separate sandbox with a local dashboard, model adapters and replay engine. The synthetic observer demo was run during planning. The sandbox uses whole shares. A common launcher, production-quality options simulator, live news ingestion, Discord intake and a tested local lead-agent workflow are proposed work. StarNet is an optional source of implementation patterns. Record attribution for any copied code and keep installation independent.

### 1. Technology and deployment

| Component | Proposed choice | Implementation responsibility |
|---|---|---|
| Host | Personal Windows 11 x64 machine, Python 3.11, Git Bash | Start locally. Use a machine that stays awake for continuous capture. Record downtime explicitly. |
| Dashboard | React, TypeScript, RSBuild, npm lockfile | Daily briefing, agent queue, feed health, separate paper accounts, run detail, specialist trials and spending. Compile static assets once and serve from the same origin as the API. |
| API | FastAPI, Uvicorn, Pydantic v2 | Local HTTP on 127.0.0.1:8780. Validate requests and responses. Use generated OpenAPI types in the frontend. |
| Worker | Python asyncio, sqlite3, httpx, existing recorder dependencies | Persist jobs before dispatch. Keep collector I/O separate from blocking inference and replay. Start with one concurrent model call. |
| Scheduler | Persistent jobs with UTC due times, Windows Task Scheduler at login for pilot | One scheduler owns each periodic job. Use venue calendars for options and continuous time for crypto. For unattended operation, configure and test a service or startup task across reboot. |
| Storage | SQLite on local SSD, WAL mode, foreign keys, versioned SQL migrations | Operational records and ledger in one DB. Keep high-volume captures in rotated files, indexed by time range and checksum. Back up with SQLite's backup API. |
| AI | Ollama local HTTP, Qwen3 4B as first benchmark | Bind to loopback, record installed model digest and use schema-constrained responses. Reuse the sandbox adapter where its validation contract fits. |
| Screenshot intake | Local Tesseract OCR plus confirmation of uncertain fields | Preserve original message time and submission time separately. Treat strikes, dates, decimals and contract symbols as critical fields. |
| Tests and delivery | Existing unittest suites, pytest integration fixtures, Playwright smoke test, GitHub Actions | Lock Python and JS dependencies, test on Windows, replay fixtures offline, reserve live-feed checks for an explicit smoke run. |

**Pilot sizing assumptions.** Start on an existing 16 GB RAM machine with an SSD and one inference slot. Reserve 20 GB free for installation and short fixtures as a planning allowance. The Qwen3 4B artifact is about 2.5 GB. Runtime memory depends on context and concurrency. Measure memory, extraction accuracy, queue delay and response latency on Del's actual host before choosing a larger model or buying a GPU. Budget capture disk separately using observed bytes/hour × capture hours × retention days, plus headroom. [Ollama model card](https://ollama.com/library/qwen3:4b)

### 2. Model selection, memory and costs

| Work | Engine | Request and output |
|---|---|---|
| Alert interpretation, news tagging | Qwen3 4B via local Ollama | Give it the role instructions, current event, eligible instrument IDs and relevant earlier records. Return typed JSON with evidence IDs, action, missing fields and ambiguity. |
| Lead agent and daily lesson | Same local model, different role and read tools | Retrieve completed runs as of the requested time. Explain decisions, skipped trades, costs and uncertainties. Every numerical claim points to a ledger or report field. |
| Quant, risk and simulated execution | Python with Decimal and explicit rounding rules | Recalculate quantities, budgets, costs, benchmarks and account state in code. Cache the evidence a language model saw for reproducibility. |
| Independent critique | Optional manual Gemini review or explicitly requested OpenAI API review | Export a compact report with evidence references. Private signal text stays local by default. Add cloud automation only after a measurable benefit and a user-selected budget. |

Use local POST /api/chat with a Pydantic-generated JSON schema, temperature zero for extraction, and a proposed initial 4,096-token context. Bound response length per role. Validate both shape and meaning, including whether cited records exist and contract fields match the source. On failure, save the raw response and route for review. Start retrieval with indexed SQL by instrument, run ID, position and availability time. This gives agents memory across runs without fine-tuning. [Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs)

**Cloud API budget starts at $0.** If enabled, reserve a conservative upper-bound cost transactionally before each call, including concurrent calls and retries. Reconcile with actual usage. Cache by evidence hash, role, prompt version and model. Block a request when the rate is unknown or a reservation would exceed the ceiling. Keep jobs running locally at the ceiling. Track market-data fees, storage and electricity separately.

### 3. Agent runtime and department interfaces

An agent definition contains role ID, prompt version, trigger, tool allowlist, input/output schemas, provider, timeout and budget. The worker claims a job, loads point-in-time evidence, invokes code or a model, validates the result and commits its output and next job together. For a tool request the worker validates the arguments and invokes a named Python function. Only the simulator service can create ledger entries.

| Department | Trigger → work product | Authority |
|---|---|---|
| Lead and agent operations | Del's question or completed run → cited answer, next research job or specialist trial | Assign work within configured limits. Del controls spending and permission changes. |
| Data and support | Feed event, heartbeat or gap → timestamped observation or incident | Fetch permitted sources, reconnect and flag unusable data. |
| Broad crypto research | News, social post or scheduled scan → sourced hypothesis | Deduplicate, link the original and classify rumor versus confirmation. |
| Quant research | Hypothesis → versioned experiment, holdout results and baseline | Freeze assumptions, test sensitivity and record failure cases. |
| Crypto strategy | Eligible experiment → proposal with symbol, side, size and exit conditions | Propose within a strategy mandate. Separate cash and positions by desk. |
| TsugiTrades research | Submitted alert or authorized feed → linked entry, trim, exit or commentary | Extract and preserve revisions. Queue ambiguous instructions. |
| Options mirror | Explicit signal → paper order intent for the exact contract | Follow only quantities and instructions supported by evidence and the desk's sizing policy. |
| Risk and paper execution | Order intent → rejection, partial fill, modeled fill or expiry | Enforce deterministic exposure, age, liquidity and cash limits in code. |
| Evaluation and teaching | End of session or question → daily briefing and worked example | Compare results with benchmarks, count misses and explain one decision from original evidence. |

**Growing the team.** A request names the failure, supporting run IDs, tools, budget, expiry and success criterion. The lead can authorize a versioned role drawn from registered tools within Del's existing mandate. Compare challenger and baseline on the same fresh inputs. Promote, revise or retire based on the predeclared scorecard. New executable code or external access goes through repository review.

### 4. Data and simulation contracts

| Input | Pilot source and handling | Quality gate |
|---|---|---|
| Crypto | Reuse existing Coinbase and Gemini BTC streaming recorder and Dominion's broader historical dataset. Add other symbols only after verifying source coverage and venue increments. | Store exchange timestamp, local receipt, sequence and fee configuration. Flag stale books, reconnect gaps and missing depth. |
| News, social, events | Start with one official exchange announcement feed and one permitted news RSS/API. Add a social API after access is confirmed. | Store source URL/ID, first-seen time, publication time and revision. Research sees only records available by decision time. |
| Private options alerts | Del submits text or a screenshot. Continuous intake depends on an authorized feed or server-approved bot. | Store submission time independently of posted time. Separate retrospective replay from prospective observations. |
| US options quotes | Candidate provider: Alpaca Market Data. Verify entitlement, coverage, quote timestamps and storage rights for the intended use. | Mark indicative data as indicative. Use entitled consolidated bid/ask quotes for spread-sensitive evaluation. Record quote age, sizes and contract multiplier. [Alpaca feed definitions](https://docs.alpaca.markets/us/docs/historical-option-data) |

**Crypto accounting.** Apply venue-specific fractional quantity increments, minimum order sizes, taker/maker assumptions and fees. Keep balances by venue. Test net return and drawdown against cash and holding the same starting inventory. Separate historical broad-crypto results from the dual-venue BTC experiment.

**Options accounting.** Begin with long single-leg calls and puts, whole contracts and explicit multiplier. Match symbol, expiry, strike and right. Model a buy against a subsequent eligible ask and a sale against a bid, subject to configured latency, size, limit price and fees. Quotes support estimates of fills. A missing quote, unsupported spread, or ambiguous trim yields a recorded skip or review. Define rounding before testing: a half-trim on one contract goes to review. Mark contracts approaching expiration for review and identify unresolved settlement before publishing final performance. Include every submitted alert and disclose manual selection bias.

### 5. State, API and operator experience

| Record | Essential fields and constraints |
|---|---|
| observation / revision | Source ID, version, available_at, received_at, instrument, content hash, evidence location. Unique source-event-version. |
| job / run | Job ID, idempotency key, lease expiry, status, attempts, configuration hash, dataset checksum, model digest, prompt version and code revision. |
| signal / intent / risk_decision | Source revision IDs, desk and account, contract ID, action, requested size, policy version, decision and reason. |
| order / fill / cash_entry | Run ID, unique event key, source quote ID, quantity, price, multiplier, costs and time. Post fill and cash movement atomically. Rebuild positions from ledger. |
| report / specialist_trial / usage | Report evidence IDs, comparison baseline, trial status, budget reservations, actual cost and provider. |

Proposed routes: POST /api/runs starts a quant run and returns a job ID. GET /api/runs/{id} returns state, evidence and report reference. POST /api/alerts accepts a submission with an idempotency key. GET /api/accounts/{id}/ledger exposes the trace. POST /api/briefings generates a dated review. POST /api/trials registers a proposed specialist. GET /api/health exposes feed ages, worker heartbeat, Ollama availability and disk headroom. Poll job status initially.

Use a same-origin dashboard, loopback-only binding, local session authentication, origin validation on writes and server-side provider credentials. Treat all feed text as untrusted evidence. Keep private submissions, model caches and secrets outside Git. Emit structured logs with run IDs and redacted source text. Preserve raw evidence only for the allowed retention period.

### 6. Repository and launch

Keep existing dominion/ and sandbox/ entry points working. Proposed additions: app/api/ for routes, app/worker/ for queue and dispatch, app/agents/ for prompts and schemas, app/adapters/ for model and data providers, app/db/migrations/ for storage, web/ for the UI and scripts/start.ps1 for the local launcher. Keep generated state under a configurable per-user data directory. The existing MCP bridge can expose research to another client later.

**Commands available now**, from a checkout of future in Windows Git Bash:

```bash
(cd dominion && py -3.11 arbitrageur.py --demo)
(cd sandbox && py -3.11 -m simlab ui)
```

**Local model setup**, when ready to download and test it:

```bash
ollama pull qwen3:4b
ollama run qwen3:4b
```

The proposed launcher will verify Python, database migrations, disk space and local model availability, then start the dashboard, API and worker. Python jobs remain available if Ollama is offline. Desktop sleep stops capture. Persist leases, back off on provider failures, and resume incomplete jobs after restart. Show missed intervals in the dashboard.

### 7. Delivery sequence and acceptance

| Milestone | Build | Pass condition |
|---|---|---|
| 1. One runnable report | Launcher, API, dashboard and existing quant review | Start from future alone, reopen a real run by ID, trace one result to its inputs and show a clear error for unavailable data. |
| 2. Two local agents | Analyst and lead, registry, validation and local model adapter | Score on 50 hand-labeled pilot cases, including ambiguous contracts. Proposed release gate: zero silently invented or mismatched contracts accepted, at least 90% correct complete extraction on unambiguous cases. Measure latency and memory. |
| 3. Crypto paper workflow | One event source, seven-asset study, fractional accounting and risk gate | Compare with frozen baselines on untouched data. Replay produces the same ledger from saved decisions and inputs. |
| 4. Options mirror | Manual intake, exact-contract quotes, paper account and reconciliation | Demonstrate entry, trim, exit, missed entry, duplicated alert and unavailable quote. A restart never repeats a fill. |
| 5. Unattended operation | Scheduling, health, backups, trials and daily brief | Simulate disconnect, worker failure, model outage and exhausted cloud budget. Restore a backup and reconcile balances. Run one specialist trial with a recorded baseline. |

**First engineering ticket:** Wrap the existing quant run as a background job and make its report reopenable by ID. Then give the local lead read access to that single report and its evidence. This tests the architecture end to end before adding additional feeds or agents.
