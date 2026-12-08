# Agent Sandbox — simulation build

This is our development sandbox for market research agents, model experiments, and historical replay. **Algorithmic trading is an optional add-on**, disabled by default. Everything executes locally with simulated money; there is no brokerage connection in this project.

## Start here

1. Extract the entire archive.
2. Install Python **3.11 or newer** if it is not already installed. No pip packages are required.
3. Open a terminal in the `trading-sandbox` folder and start the dashboard:

   ```bash
   python3 -m simlab ui
   ```

   Windows:

   ```powershell
   py -3 -m simlab ui
   ```

The dashboard opens at **http://127.0.0.1:8765**. Windows users can also double-click `start.bat`. On macOS, `sh start.command` works from this folder. Press Ctrl+C in the terminal to stop the server. If the port is in use, add `--port 8766`.

Choose a scenario, leave the agents on **Built-in / free**, and click **Run experiment**. Turn on **Algorithmic trading** to add proposals, risk checks and simulated execution. Select completed runs and click **Compare selected** to inspect results side by side.

**The included data and experiment results are synthetic.** ALFA, BETA and GAMMA are fictional instruments. They exercise the software; they are not real-market performance, investment recommendations, or evidence of an edge.

## What is in the build

| Component | Working now |
|---|---|
| Core sandbox | Reproducible datasets, time-based replay, saved agent observations, run manifests and dashboard |
| Research agent | Price summaries or structured research from a configured model, using as-of prices and news |
| Training | A small logistic direction model fitted locally, plus partitioned supervised dataset exports |
| Evaluation | Chronological train/validation/test partitions; preserved inputs and results; comparison view |
| Trading add-on | Trade targets → deterministic risk checks → local simulated broker; optional per run |
| Review | Deterministic portfolio checks each bar, a saved daily ledger, and a configurable end-of-run review agent |
| Supervisor | Schema validation, evidence checks, risk limits, model-call budget, failure logging and resumable agent exchange |
| Model adapters | Built-in rules, OpenAI Responses, local Ollama, or JSON file exchange |

The supervisor, risk gate and broker are code-controlled. Models cannot change those limits, run tools, access brokerage endpoints or execute code. Agent failures skip that decision; they do not silently switch to a different policy. Existing positions remain exposed, and the drawdown monitor continues to run.

This is an on-demand replay application. It does not keep agents running after you close the process and does not install a daily automation.

## Inject past markets

Export licensed historical price data to a CSV with these exact columns:

```csv
timestamp,open_timestamp,symbol,open,high,low,close,volume
2024-01-02T21:00:00Z,2024-01-02T14:30:00Z,EXAMPLE,100,102,99,101,1500000
2024-01-03T21:00:00Z,2024-01-03T14:30:00Z,EXAMPLE,101,103,100,102,1400000
```

The rows above illustrate the format; they are invented. Supply at least **60 complete time bars** for every symbol, preferably hundreds or more. `timestamp` is the completed bar's close; `open_timestamp` is its open. Use timezone-aware timestamps with the correct exchange calendar and daylight-saving offsets. Prices are observed at the close, and new orders execute at the next provided bar's open. Use one to twelve symbols with synchronized bars. Duplicate, missing or overlapping bars fail validation; there is no silent forward filling.

Optional news is one JSON object per line:

```json
{"id":"article-001","symbols":["EXAMPLE"],"published_at":"2024-01-02T15:00:00Z","available_at":"2024-01-02T15:03:00Z","text":"Article text available to the agent at that time.","source":"Your licensed archive and URL"}
```

`available_at` is when the system could actually have obtained that version of the article. It must not precede publication. An article published earlier but collected later is withheld until its availability time. Agents receive the latest twelve eligible news items available within ten days; they do not receive the full archive.

```bash
python3 -m simlab import --prices prices.csv --news news.jsonl --source "Vendor / dataset / retrieval date" --price-basis as_traded_no_actions --output data/history.json
python3 -m simlab run --dataset data/history.json --split test --label historical-research
python3 -m simlab run --dataset data/history.json --split test --trading --strategy momentum --label historical-trading
```

Omit `--news` when you only have prices. Importing identifies a dataset as historical based on your declaration; it does not independently certify its provenance. Reload the dashboard after a CLI import to see it in the dataset selector.

The importer supports `as_traded_no_actions` or `split_adjusted` price basis. **Corporate actions are not simulated.** Use an action-free raw-price window or consistently adjusted prices and volumes and understand what that removes from realism. Dividends, delistings, point-in-time index membership and historical constituent changes require additional data/implementation. Avoid a present-day survivor-only stock universe if drawing historical conclusions.

## Train, validate, then test

The chronological split is fixed at 60% training, 20% validation, 20% test. The first twenty bars warm up features. Validation and test observations may use earlier historical bars for context, which would have been known at that time. Forward labels whose outcome would cross a partition boundary are discarded.

For a free end-to-end demonstration:

```bash
python3 -m simlab generate --scenario choppy --seed 42 --sessions 240 --output data/demo.json
python3 -m simlab train --dataset data/demo.json --output models/demo.json
python3 -m simlab run --dataset data/demo.json --trained-model models/demo.json --trading --strategy trained --split validation --label trained-validation
python3 -m simlab run --dataset data/demo.json --trained-model models/demo.json --trading --strategy trained --split test --label trained-test
```

Replace `data/demo.json` with an imported dataset to train and evaluate on real historical observations. The dashboard's **Save scenario**, **Train model**, dataset and trained-model selectors expose the same workflow. Choose the trained statistical strategy and enable the trading add-on to evaluate its decisions as a simulated portfolio.

The small model learns the probability that the close five bars ahead exceeds the following bar's open. It uses four trailing-price features: 5-bar return, 20-bar return, 20-bar volatility and distance from the 20-bar average. Normalization and weights are fitted only on training examples. The model file includes train/validation metrics and explicitly does not inspect the test partition during fitting. Its trading policy buys equal-weight eligible signals above a fixed 55% threshold, subject to risk caps. Classification accuracy does not imply profitable trading; the target does not subtract execution costs. The simulator does.

The trained artifact is locked to its dataset checksum. Training-overlapping evaluation and mismatched data fail validation. `all` is exploratory replay, not a held-out result. Repeatedly selecting a strategy using test results turns that test period into development data; reserve a new untouched period for final evaluation.

Export candidate supervised data or decision traces:

```bash
python3 -m simlab export --dataset data/history.json --output exports/history --horizon 5
python3 -m simlab export-decisions runs/RUN_ID --output exports/decisions.jsonl
```

Exports contain separate `train.jsonl`, `validation.jsonl`, `test.jsonl` and a provenance manifest. Inputs and future labels are separate fields. These are backend-neutral forecasting examples, not optimal trading instructions. Decision traces are unreviewed agent outputs and must not automatically become gold labels. Keep test exports out of training.

**Replaying history does not change an API model's weights.** Local statistical training is implemented; LLM fine-tuning is a separate future workflow requiring appropriate training data, a supported provider or local training stack, and independent evaluation. Historical facts may already be in a pretrained LLM's memory, so as-of input filtering cannot prove an LLM backtest is uncontaminated. Prospective simulation remains necessary.

## Configure models and agents

The dashboard lets you select a provider/model independently for the research, trader and review roles. Built-in agents are deterministic rules, not LLMs. The local trained statistical policy also uses the built-in provider.

For OpenAI, put `OPENAI_API_KEY` in the **server process environment**, then enter an exact supported model ID in the dashboard. No key is sent in prompts, written to run files, or accepted by the browser UI. The adapter calls the fixed OpenAI Responses endpoint with structured JSON output and `store:false`. Network requests may incur provider charges; the per-run call budget limits attempts, not dollars. No real API calls were made to validate this package.

For Ollama, run your chosen model locally in an already installed Ollama service, choose **Local Ollama**, and enter its exact model name. The adapter connects only to `127.0.0.1:11434`. Installation and model downloads are not automated. The same structured schemas are validated after every response. Provider documentation: [OpenAI structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs), [Ollama chat API](https://docs.ollama.com/api/chat).

For a model or agent that cannot call an API from the sandbox, use **File exchange**:

```bash
python3 -m simlab run --trading --trader-provider exchange --decision-every 10 --label external-agent
```

The run pauses and prints the run folder and pending request. Give the external agent only `agent_io/REQUEST_ID.request.json`; it contains the system instructions, schema and as-of observation. Write its schema-shaped JSON output to the named `REQUEST_ID.response.json`, then resume:

```bash
python3 -m simlab resume runs/RUN_ID
```

Repeat until completed. The dashboard can show the pending request and resume the run after the response file is saved. Never give an evaluated agent `market.json`, future labels, completed reports or future results. File exchange is a procedural boundary, not an OS security boundary; use a separate process/container with only the request mounted when evaluating an agent that has filesystem tools.

Successful responses and failures are cached. Resume reconstructs the simulated ledger deterministically and uses those records instead of repeating successful model calls. Config, data, prompts, training artifact and code hashes must match the original run. If code or inputs change, create a new run. No permanent external trade side effects exist.

## Algorithmic trading add-on

Enable the add-on in the dashboard, or use `--trading`:

```bash
python3 -m simlab run --trading --scenario crash --seed 42 --strategy momentum
python3 -m simlab compare
```

Default starting cash is $10,000, per-symbol target cap 25%, gross target cap 60%, drawdown pause 10%, slippage 5 basis points, fee 1 basis point with $0.05 minimum, and maximum fill participation 1% of bar volume. Settings are editable in `config.json`; common settings are also in the dashboard. Buy orders are resized at the next open to respect available cash and exposure after gaps and costs. Target caps constrain new orders, not subsequent market drift. Whole shares, long/cash only; no leverage, shorting, derivatives or borrowing.

A drawdown pause latches for the run, blocks new buys and attempts liquidation at subsequent opens, retrying residual shares after partial fills. It is not a guaranteed loss ceiling. The monitor samples opens during buys and bar closes, whereas the report's maximum drawdown uses closing equity. Neither observes the full intrabar path.

The benchmark buys the same universe at the first eligible open with the same initial target caps, costs and liquidity model, then holds. By default it targets 60% invested and 40% cash; share rounding, fees and volume can leave more cash. It does not rebalance or use the policy's drawdown pause. The `buy_hold` agent policy is separately labeled as periodic equal-weight targets and **does rebalance**; it is not the passive benchmark.

Fills use the next bar's open plus fixed slippage. Volume caps use that entire bar's volume, which is known only afterward; this is an ex-post liquidity approximation, **not** an exchange or order-book simulation. Unfilled order quantities expire after that bar. Open positions at the end remain marked to the final close; there is no invented terminal liquidation. Sell-fill win rate counts profitable sell executions, not completed round trips. Results exclude taxes, interest, dividends, dynamic spreads, queue priority, halts, auction mechanics and market impact.

## Saved evidence and project layout

Each run saves `manifest.json`, frozen `config.json`, `market.json`, prompts, model artifact, model-call budget, cached responses, status, `result.json` and a standalone `report.html`. `result.json` includes observations, research, proposals, risk decisions, orders, fills, portfolio marks, errors and review. The market file contains future replay data for the engine and must be kept outside the evaluated agent's access.

```text
simlab/               Core replay, data, learning, models, reports and local server
simlab/addons/trading/ Optional risk, execution and portfolio module
prompts/              Editable agent instructions (snapshotted per run)
web/                  Local dashboard
tests/                Automated behavioral checks
data/                 Imported or generated datasets
models/               Locally fitted model artifacts
runs/                 Saved experiments
experiments/          Experiment summary and comparison data
exports/              Candidate training datasets and decision traces
```

## Development checks

```bash
python3 -m unittest discover -s tests -v
```

The tests cover future-data isolation, delayed news, split-purged labels, training independence from test outcomes, next-bar execution, fees/cash limits, partial fills, drawdown retry, evidence validation, malformed model failures, API call budgets, exchange resume, run integrity, historical CSV parsing, and dashboard access checks.

See `BUILD_PLAN.md` for the next stages. Composio, Firecrawl MCP and Alpaca paper trading remain future integrations for this sandbox, with separate credentials and adapters. No accounts were created or linked by this build.
