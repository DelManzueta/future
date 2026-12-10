# Future

Future brings Dominion's crypto research agents together with the trading-sandbox simulation engine in one repository. The two components remain isolated so the higher-level research and market replay tools do not inherit the sandbox's assumptions or vice versa.

## Components

- [Dominion](dominion/README.md): public-market-data research, broad-crypto strategy experiments, deterministic quant/risk review, and a read-only MCP bridge for StarNet.
- [Trading Sandbox](sandbox/README.md): local dashboard and historical bar replay with optional simulated trading. It has no live broker connection.

## Quick start

Both components use Python 3.11+ and have separate instructions. Start with each component's README. Trading Sandbox starts at `http://127.0.0.1:8765`; Dominion's module commands run from the repository root.

## Safety and evidence

This repository is for research and simulation. It does not place trades. Synthetic fixtures and paper results are not evidence of a profitable strategy. Verify real-data provenance, fees, spread, slippage, fractional sizing, and execution assumptions before interpreting a result. Keep credentials out of the repository; current research tools use public market data and expose no order-placement capability.

## Merge layout

```text
dominion/   Dominion research and crypto-specific tools
sandbox/    Trading Sandbox replay engine, dashboard, prompts, and tests
```

The components keep their original READMEs, plans, tests, and configuration. The root README is the shared entry point.

## Dominion technical plan

[Read the technical plan](Dominion_Technical_Plan.md) for the architecture, agent roles, technology choices and delivery milestones.
