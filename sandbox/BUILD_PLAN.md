# Build direction

The sandbox is the base product. Algorithmic trading is the first optional domain add-on.

## Current module boundaries

| Layer | Responsibilities | Authority |
|---|---|---|
| Dataset and clock | Normalize prices/news, enforce chronology, produce as-of observations | Can read full replay data; never passes future data to agents |
| Agent adapters | Research, proposals and review from rules, network model or file exchange | Structured inputs/outputs only; no tools, credentials or broker access |
| Learning and evaluation | Train local statistical models, split/purge examples, export candidate datasets | Training split for fitting; separate validation and test |
| Trading add-on | Proposals, risk checks, local cash/position ledger, benchmark | Simulated orders only; code-controlled risk gate |
| Supervisor | Input integrity, output validation, budgets, daily portfolio checks, errors | Can pause/reject; cannot alter a model or strategy during a run |
| Dashboard | Configure experiments, inspect evidence, compare runs | Loopback only; environment keys remain server-side |

The prototype intentionally uses synchronous sequential agents. It favors reproducible state and inspectable decisions over a distributed job system. Each replay step closes a bar, updates the supervisor, runs research when due, optionally obtains a trade proposal, and schedules accepted simulated orders for the following bar. Research-only runs never instantiate the trading add-on.

## Next stages

1. **Historical dataset onboarding.** Choose licensed data, asset universe, bar size and date windows. Verify exchange calendars, corporate actions, point-in-time constituents and news availability. Keep a final evaluation period untouched.
2. **Agent/model experiments.** Freeze a policy, compare role/model combinations on the same inputs, track output validity, cost, latency and portfolio outcomes separately. Add walk-forward windows and prospective simulated runs. Current network adapters are implemented but still require credential-backed end-to-end verification.
3. **Research ingestion.** Put Firecrawl/MCP behind a collector service that archives text, source, retrieval time, publication time and revisions. Treat pages as untrusted evidence. Current-day scrapes must not be backdated to make them available in historical replay.
4. **Secret and tool management.** Evaluate Composio as a server-side connector layer with narrowly allowed tools and auditable requests. Provider secrets remain outside model context. Do not assume Composio removes all credential-handling or tool-authorization responsibilities.
5. **Trading add-on expansion.** Add corporate actions and more realistic liquidity/execution models, followed by a separate Alpaca **paper-only** adapter with order reconciliation, idempotency, explicit endpoint constraints and operational alerts. Credentials and account setup come at this stage. The current sandbox contains no broker adapter.
6. **Training pipeline.** Review labels, select a supported local/provider training backend, version training data and models, and evaluate on uncontaminated periods. API fine-tuning access and formats must be verified when this is implemented. Simulation alone never updates LLM weights.

Live-money execution is outside this sandbox's scope. No live-mode toggle, credential form, arbitrary trading endpoint or account-creation workflow is included.

## Limits to address before stronger performance claims

- Synthetic regimes do not represent all market conditions, and a favorable synthetic result is not evidence of investment skill.
- A fixed universe, adjusted histories and pretrained model memory can introduce bias even when code filters future observations correctly.
- The current simulator has no exchange calendar service, corporate-action processor, dynamic bid/ask spread, order book, taxes or dividend accounting.
- The optional reviewer runs at the end of a replay; per-bar reviews are deterministic records. A scheduled multi-day service and autonomous daily research collection are not installed.
- Local run files are auditable snapshots, not a tamper-proof ledger or a hardened multi-user security boundary.
