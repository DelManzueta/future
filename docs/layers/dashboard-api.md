# Dashboard and API

## Purpose

A single local interface lets Del go from a briefing to the evidence for one number. Slow replay jobs need a persistent ID so closing the browser does not lose the result.

## Setup and implementation

Use the existing sandbox dashboard at port 8765 for experiments today. For the proposed integrated dashboard, add FastAPI routes under app/api/ and React/TypeScript views under web/. Serve the production RSBuild assets from the same local origin on port 8780.

## Inputs and outputs

Start with POST /api/runs and GET /api/runs/{id}. Accept a strategy and cutoff, return a queued job ID, and poll for its status. Render the saved report, source IDs, ledger entries and failure reason. Bind the pilot to loopback.

## Acceptance check

Submit a run, close the tab, reopen by ID and trace a displayed number to the saved report. Stop the worker and check that the dashboard shows a pending or failed run.
