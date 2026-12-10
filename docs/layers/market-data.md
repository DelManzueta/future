# Market data and alert intake

## Purpose

A collector records what Dominion could actually know at a decision time. A late article or edited alert can otherwise make a replay look stronger than it was.

## Setup and implementation

Start with the existing BTC observer: from the repository root run `python3 -m dominion.agents.arbitrageur --demo`. Then run the same command without `--demo` for a public snapshot. For streaming capture, install the pinned dependency from dominion/docs/RESEARCH_SUPPORT.md in a virtual environment.

## Inputs and outputs

Add one adapter per source. Emit instrument, source ID, revision, publication, first-seen and received times, plus quote age or missing-data reason. Keep raw evidence linked to its normalized record. For private alerts start with manual text; process screenshots through OCR and confirm uncertain digits.

## Acceptance check

Replay an alert followed by a later correction. The earlier decision may see only the original revision. Flag a disconnected feed and a late import distinctly.
