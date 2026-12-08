# Verification results

27 automated behavioral tests passed. 60 built-in strategy experiments completed with zero agent errors. All included market data is synthetic.

| Policy | Runs | Mean return | Worst return | Best return |
|---|---:|---:|---:|---:|
| momentum | 15 | -0.88% | -3.63% | 0.91% |
| mean_reversion | 15 | -2.26% | -10.37% | 2.72% |
| buy_hold | 15 | -3.51% | -11.39% | 2.61% |
| cash | 15 | 0.00% | 0.00% | 0.00% |

These are software experiments, not real-market profitability evidence.

The local statistical model trained on 357 examples. Validation accuracy was 49.61%; its test replay returned -3.13% versus -3.52% for the benchmark. No API model was fine-tuned.

A three-step conversation-assisted file-exchange run completed with no errors and retained cash. See experiments/ASSISTED_AGENT.md.

The HTTP dashboard workflow passed: configuration, authorized run submission, background execution, result retrieval, and partial-fill verification. JavaScript syntax validation passed. Visual browser verification was not completed because the remote browser could not reach the local server.

OpenAI and Ollama adapters were tested with mocked responses; credential-backed network calls were not performed. Historical CSV ingestion was tested with a clearly labeled synthetic fixture. No genuine historical dataset has been supplied yet.
