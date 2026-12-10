# Layer 2 — Python computational engine

**Status:** implementation specification, 9 December 2026. Existing modules are listed below; proposed interfaces and files are not yet implemented or tested as a combined service.

## 1. Purpose and authority

Python is Dominion's deterministic backbone. It collects and validates data, computes metrics, evaluates strategies, enforces risk policy, simulates fills and persists evidence. Ollama interprets text and explains reports; its output is a proposal, never a price, balance or authorization. Identical frozen inputs, configuration, code revision and cached model responses must reproduce the same ledger.

Run on the Intel Mac locally, without a separate server or paid API. Keep Dominion and Sandbox independently runnable. Python is the runtime; process supervision, persisted state and tests—not the language alone—provide operational reliability. A sleeping or powered-off Mac cannot collect new observations.

## 2. Install and verify on macOS

From Terminal, inspect the hardware and interpreter:

```sh
uname -m
sw_vers
python3 --version
git --version
df -h ~
```

Target Python 3.11+; choose a supported CPython release with Intel macOS support. If no suitable interpreter exists, install one from [python.org](https://www.python.org/downloads/macos/) or your existing package manager. Do not replace macOS system Python. If Git is missing, install Apple's command-line tools with `xcode-select --install`.

For a fresh checkout (skip cloning if you already have the repository):

```sh
git clone https://github.com/DelManzueta/future.git
cd future
python3 -m venv .venv
source .venv/bin/activate
python -c 'import platform, sqlite3; print(platform.machine(), sqlite3.sqlite_version)'
python -m pip install "websockets==16.0"
```

The existing sandbox and most Dominion scripts use the standard library; the streaming recorder uses websockets. The proposed unified application may add httpx, Pydantic, FastAPI/Uvicorn and pytest. Add and lock versions after checking compatibility on Intel macOS; do not require them for the existing standalone tools. Keep virtual environments, captures, caches, secrets and run artifacts out of Git.

## 3. Run the existing baseline before building

From the repository root with the environment active:

```sh
python -m unittest discover -s dominion/tests -t . -v
(cd sandbox && python -m unittest discover -s tests -v)
python -m dominion.agents.arbitrageur --demo
(cd sandbox && python -m simlab run --trading --scenario crash --seed 42 --strategy momentum)
```

These are existing commands; the demo and generated scenario are synthetic. Save test results and the commit ID (`git rev-parse HEAD`) before changing code. A green suite establishes software behavior, not profitability.

Optional explicit network smoke test (public market data, no keys or orders):

```sh
mkdir -p "$HOME/.dominion/captures"
capture="$HOME/.dominion/captures/smoke-$(date +%Y%m%d-%H%M%S).db"
python -m dominion.market_data.capture_books "$capture" --seconds 600
python -m dominion.agents.support "$capture"
```

Check trusted overlap, gaps, timing and disk usage. A ten-minute capture is not a qualifying profitability experiment. See [research and support](../../dominion/docs/RESEARCH_SUPPORT.md).

## 4. Ten logical modules

Proposed paths are under a new shared `app/engine/` package at the repository root. They are integration boundaries, not a mandate to rewrite ten scripts. Review existing imports and behavior first; extract or wrap reusable functions with tests, preserving existing CLI entry points. Use explicit adapters where Dominion and Sandbox have incompatible schemas.

| Proposed module | Why it exists / responsibility | Inputs → outputs | Existing code to review |
|---|---|---|---|
| `collector.py` | Retrieve permitted market observations, handle reconnects, record arrival times | Source config → raw records, heartbeat, gap events | `dominion/market_data/capture_books.py`, `dominion/agents/arbitrageur.py`, `dominion/market_data/market_replay.py` |
| `validator.py` | Reject unusable records before any calculation | Raw record, previous sequence, cutoff → accepted observation or incident | `dominion/market_data/book_health.py`, `dominion/agents/support.py`, `sandbox/simlab/data.py` |
| `storage.py` | Provide consistent as-of reads and atomic writes | Observations/jobs/ledger events → IDs, persisted state | Recorder SQLite, sandbox run artifacts; common DB proposed |
| `quant_engine.py` | Compute repeatable returns, volatility, correlations, spread and cost estimates | Validated time series and config → versioned metrics | `dominion/quant/quant.py`, `dominion/quant/quant_team.py`, `dominion/agents/analyst.py` |
| `strategy_engine.py` | Turn eligible evidence and fixed policy into a candidate, or no action | Metrics, policy, evidence IDs → proposal | `dominion/agents/strategist.py`, `dominion/agents/opportunist.py`, `sandbox/simlab/agents.py` |
| `backtest_engine.py` | Replay decisions chronologically and compare with benchmarks | Frozen data, strategy, costs, seed → run report | `dominion/market_data/market_replay.py`, `dominion/simulation/paper_pair.py`, `sandbox/simlab/engine.py` |
| `risk_engine.py` | Independently enforce permitted instrument, cash, exposure, age, liquidity and drawdown limits | Proposal, quote, account, policy → allow/resize/reject with reason | `dominion/simulation/paper_pair.py`, `sandbox/simlab/addons/trading/broker.py` |
| `paper_broker.py` | Model fills, partial fills, fees, slippage and atomic cash/position movements | Approved intent plus eligible quote → simulated fill or skip and ledger events | Same paper-pair and sandbox broker; keep instrument-specific accounting separate |
| `ai_bridge.py` | Provide bounded evidence to local Ollama and validate structured output | Role, prompt version, as-of records → explanation/proposal or review | `sandbox/simlab/agents.py`, read-only `dominion/dominion_mcp.py` (MCP is a separate interface) |
| `orchestrator.py` | Schedule, claim, retry and monitor persisted jobs | Job ID, due time, role, payload → completed result, follow-up or failure | On-demand runners exist; persistent common worker is proposed |

Shared types, configuration, migrations, CLI entry points and tests can be separate support files. Start with one package, not ten services. The worker is a separate process from inference and the dashboard.

## 5. How to feed the engine

```mermaid
flowchart TD
    A[Public feeds and historical fixtures] --> B[Collector]
    B --> C[Validator]
    C -->|Accepted| D[(SQLite and raw captures)]
    C -->|Rejected| E[Incident log]
    D --> F[Quant engine]
    F --> G[Strategy engine]
    D --> H[Backtest engine]
    G --> I[Risk gate]
    H --> I
    I -->|Approved| J[Paper broker]
    I -->|Rejected| D
    J --> D
    D --> K[Ollama bridge]
    K -->|Validated hypothesis| G
    K --> L[Reports and local dashboard]
    D --> L
    M[Persistent orchestrator] -. schedules jobs .-> B
    M -. schedules jobs .-> F
    M -. schedules jobs .-> H
    M -. schedules jobs .-> K
```

Historical replay and prospective paper execution use distinct run/account IDs; neither mixes its ledger with the other. An AI timeout must not interrupt the collector or deterministic risk monitoring.

Example synthetic observation contract (numbers are illustrative, not a live quote):

```json
{
  "schema_version": 1,
  "source": "fixture",
  "source_event_id": "btc-001",
  "instrument": "BTC-USD",
  "venue": "fixture",
  "observed_at": "2026-12-09T20:00:00Z",
  "received_at": "2026-12-09T20:00:01Z",
  "available_at": "2026-12-09T20:00:01Z",
  "bid": "100.00",
  "ask": "100.10",
  "bid_size": "0.50",
  "ask_size": "0.50"
}
```

Validate timezone-aware UTC times, source identity, sequence when available, positive prices and sizes, valid spread and configured quote age. Deduplicate by source/event/version; preserve revisions and raw evidence hashes. Never invent a missing quote or allow a record whose availability is later than the decision cutoff. Use Decimal or explicit integer units for prices, cash, fees and venue increments; document rounding. Statistical calculations may use floating point with defined tolerances.

A proposal carries run ID, instrument/venue, side, requested quantity, evidence IDs, decision cutoff and strategy/policy versions. Risk produces an explicit decision and reason. Only the simulated broker can post fills, atomically with cash movements, keyed by an idempotency key. Maintain per-desk and per-venue balances. Model option contracts separately (whole contracts, multiplier, exact expiry/strike/right, unresolved settlement); do not reuse fractional crypto assumptions.

## 6. Build in dependency order

1. **Contracts and baseline:** record existing tests, define typed records and versioned configuration. Add synthetic fixtures and future-data rejection tests before extracting code.
2. **Collector, validator and storage:** wrap existing public feeds, write observations and incidents, add SQLite migrations with WAL and foreign keys. Store large raw captures outside the operational database, indexed by checksum and time range.
3. **Quant, strategy and backtest:** extract tested pure calculations; use chronological train/validation/test or walk-forward evaluation. Freeze assumptions and compare after costs against cash and relevant buy-and-hold benchmarks. Keep final test periods untouched.
4. **Risk and paper execution:** make every path pass the same deterministic admission gate; test stale/missing quotes, insufficient cash, partial fills, duplicate events, quantity increments and unresolved positions.
5. **Persistent orchestrator:** add due-time queue, transactional job claiming with lease/heartbeat, bounded retries and backoff, dead-letter/review state, restart recovery and idempotent ledger writes. Separate network collection from blocking CPU work and inference. Use one scheduler and a bounded worker pool; start with one inference slot.
6. **AI and integration:** reuse the local Ollama adapter where suitable; enforce structured outputs, allowlisted tools, evidence cutoff, timeouts and review on ambiguity. Save prompt version, model digest and response. Keep cloud budget at zero. Feed reports to the local API/dashboard only after contracts stabilize.

The following proposed commands are target interfaces, **not runnable today**: `python -m app.engine.cli doctor`, `python -m app.engine.cli migrate`, `python -m app.engine.cli worker`, and `python -m app.engine.cli replay --dataset PATH`. Implement and document each CLI before advertising it as available.

## 7. Run as a background process on Intel Mac

During development run the proposed worker in a dedicated Terminal using the virtual environment interpreter. When tested, install a per-user launchd LaunchAgent in `~/Library/LaunchAgents` with absolute interpreter and working-directory paths, explicit stdout/stderr logs, RunAtLoad and a restart policy that avoids tight crash loops. Keep private data under a local non-Git directory. Do not deploy the service until the worker CLI, migration, shutdown, lock and recovery tests pass.

Record a heartbeat, queue depth, oldest pending job, last accepted market observation, last failure, disk headroom and Ollama availability. Set finite HTTP timeouts, bounded concurrency and retry only transient failures. Reclaim expired leases on startup. Pause new paper decisions when trusted data is stale; do not pretend that sleep gaps were captured. Test logout, sleep, reboot and network interruption on the actual Mac. A login LaunchAgent does not guarantee capture before login or while asleep. See [storage and scheduling](storage-worker.md).

## 8. Acceptance gates

| Test | Pass criterion |
|---|---|
| Existing regression suites | Both standalone projects pass on the target Mac |
| Data quality | Duplicate, missing sequence, stale/crossed quote and future evidence are rejected or explicitly quarantined |
| Determinism | Same frozen fixtures/config/seed/cached AI outputs produce equal decisions and reconciled ledger |
| Financial correctness | Golden examples verify fees, slippage, increments, exposure, cash and partial-fill accounting |
| Failure isolation | Collector and risk monitor continue while Ollama is stopped or times out |
| Recovery | Interrupt a claimed job, restart, reclaim lease and produce exactly one logical ledger effect |
| Research integrity | Held-out replay includes fees, benchmark, coverage, uncertainty and unresolved positions |
| Deployment | Local worker runs without dashboard; logs and heartbeat expose sleep/network/restart gaps |
| Safety | No live order endpoint, credential forms or automatic cloud API spending |

Run offline fixtures in CI and keep network checks opt-in. No claim of validated profitability or continuous operation until measured, recorded and reviewed on the target machine.

## Related guides

- [Technical plan](../../Dominion_Technical_Plan.md)
- [Local AI](local-ai.md)
- [Market data](market-data.md)
- [Storage and worker](storage-worker.md)
- [Research, risk and execution](research-execution.md)
- [Dashboard and API](dashboard-api.md)
- [Cloud review](cloud-review.md)
- [Repository development contract](../../AGENTS.md)
