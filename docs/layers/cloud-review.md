# Optional cloud review

## Purpose

An independent model can critique a completed experiment. Keeping it optional makes the recurring local workflow usable at zero cloud API spend.

## Setup and implementation

Start with a manually reviewed, redacted report. For an eventual paid adapter configure server-side provider credentials and explicit model and rate settings. Enable it only after choosing a shared budget. The built-in sandbox already supports OpenAI as an optional provider.

## Inputs and outputs

Send the research question, frozen assumptions, summary metrics and permitted citations. Require a critique with evidence IDs and gaps. Cache the result using report hash, role, prompt and model versions. Keep private Discord content local by default.

## Acceptance check

Set the budget to zero and confirm a review cannot start. Exercise parallel requests and retries against a small test budget; reserve cost before sending and verify local jobs continue at the limit.
