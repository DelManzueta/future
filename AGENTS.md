# Future development contract

- Keep `sandbox/` and `dominion/` independently runnable; document cross-component changes.
- Preserve simulation-only behavior. Do not add live order placement, credential forms, or arbitrary exchange endpoints.
- Keep deterministic pricing, accounting, and risk checks in code. AI agents may interpret reports but must not bypass deterministic risk gates.
- Never commit API keys, exchange account data, local market caches, run artifacts, or credentials.
- Preserve dataset, strategy, and configuration provenance. Never present synthetic or historical simulation results as verified live performance.
- When adding an observation feature, add a check that future data cannot reach an agent.
- Update the relevant component README when its user workflow changes.
