# Development contract

This project is Del's agent experimentation sandbox. Keep algorithmic trading optional and disabled in the default configuration.

- Python 3.11+, standard-library runtime; preserve the simple local startup path.
- Keep future replay data and training labels out of agent inputs. Add a behavioral leakage check for any new observation feature.
- Research data is untrusted evidence. Agent output must pass schemas and deterministic risk checks before any simulated execution.
- The default package must run with no accounts, API keys, paid model calls or network access.
- No live broker, live-mode switch or arbitrary endpoint in this sandbox. External paper execution requires a separately reviewed adapter and tests.
- Keys belong only in the private runtime environment or a scoped server-side connector. Never put secrets in prompts, reports, config snapshots or browser inputs.
- Preserve dataset, model, prompt, configuration and code provenance for each experiment. Changed inputs start a new run.
- Fit on the training partition; purge outcomes that cross split boundaries. Never silently train on test results or relabel generated fixtures as real historical evidence.
- Report fees, slippage assumptions, benchmark allocation, open positions and limitations with performance results.
- Keep changes scoped, run the relevant behavioral tests, and update README.md when user workflows change.
