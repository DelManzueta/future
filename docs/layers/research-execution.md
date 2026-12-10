# Research, risk and paper execution

## Purpose

The quant desk tests a hypothesis against a frozen baseline. Deterministic risk and accounting make it possible to reproduce the result even when the explanatory model changes.

## Setup and implementation

Use the existing Dominion research and support guide for the historical run and the sandbox UI for a synthetic replay. Add separate instrument handlers for fractional crypto and whole option contracts before connecting those desks to one worker.

## Inputs and outputs

Pass a proposal with instrument ID, time, size, evidence IDs and policy version. The risk check reads cash, exposure and eligible quotes. The simulator records fees, modeled fills or a skipped decision in the appropriate desk account.

## Acceptance check

Replay saved inputs twice and compare the ledger. Test a one-contract half-trim, stale quote, duplicate alert and insufficient cash. Report unresolved positions and compare results after costs.
