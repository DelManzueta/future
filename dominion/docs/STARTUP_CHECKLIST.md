# Dominion morning startup checklist — Intel Mac

Run from the future repository root. All steps are paper/research only. Do not add exchange keys or real money.

## 1. Prepare the machine
- [ ] Open Terminal. Check `uname -m`, `sw_vers`, `python3 --version`, `git --version`.
- [ ] Install a supported Intel macOS Python 3.11+ from python.org if missing. Install Git/Apple command-line tools if missing.
- [ ] Connect power, keep the machine awake while collecting and check disk space (`df -h ~`).
- [ ] Clone if necessary: `git clone https://github.com/DelManzueta/future.git`; then `cd future`. If already cloned, go to its folder, check `git status` and preserve your changes.
- [ ] Update: `git switch main` then `git pull --ff-only origin main`.
- [ ] Create environment: `python3 -m venv .venv`; `source .venv/bin/activate`. New integrated runtime uses the standard library, so no pip install required.
- [ ] `python -m dominion doctor` — confirm Python support, disk and architecture.

## 2. Verify before network use
- [ ] `python -m unittest discover -s dominion/tests -t . -v`
- [ ] `(cd sandbox && python -m unittest discover -s tests -v)`
- [ ] `python -m dominion demo` — synthetic report, audit PASS, no live execution. Review account balances, fills and risk events. This is not proof of profitability.
- [ ] `python -m dominion.departments.research demo` — synthetic evidence/investigation demo, no real publication.
- [ ] `python -m dominion status` — confirm crypto paper mode and stock research-only mode.

## 3. Public-source smoke checks
- [ ] `python -m dominion.departments.research once` — check coverage and source issues; missing authorized social export is expected.
- [ ] `python -m dominion worker --cycles 1` — one public quote cycle; check that quote count increases and investigate incidents. No live orders.
- [ ] `python -m dominion audit --mode prospective_paper` — must pass.
- [ ] `python -m dominion report --mode prospective_paper` — review observed quotes, modeled fills, pending orders, risk flags and allocation proposals.
- [ ] `python -m dominion.departments.research inbox --department crypto` and repeat for stocks. Check real coverage; inbox publication does not establish signal quality.

## 4. Continuous paper research (only after smoke checks pass)
- [ ] Terminal 1, repository root: `source .venv/bin/activate`, then `python -m dominion.departments.research worker`.
- [ ] Terminal 2, repository root: `source .venv/bin/activate`, then `python -m dominion worker`.
- [ ] Terminal 3: activate environment; use `python -m dominion report --mode prospective_paper`, `python -m dominion audit --mode prospective_paper`, and `python -m dominion status` for monitoring. Stop workers with Ctrl+C before a final audit for a stable snapshot.
- [ ] Keep one worker per database; don't change system clock or move the running database. Data persists at ~/.dominion/research.sqlite and ~/.dominion/paper.sqlite.
- [ ] If a provider fails, check the incidents and coverage; do not bypass validation, assume missing prices or force execution. After sleep/restart, check gaps and audit. No automatic login launch is configured.

## 5. Do NOT enable yet
- [ ] No exchange/broker credentials or funded accounts.
- [ ] No automatic rank-based capital changes, strategy promotion or stock funding.
- [ ] Ollama and social/news provider extensions are optional later; not prerequisites for this pilot.
- [ ] Review actual results and fees with frozen prospective evaluation before considering any further trading capability.

See [DEPARTMENT_RUNTIME.md](DEPARTMENT_RUNTIME.md) for architecture, defaults and limits. Linux CI cannot substitute for this Mac and network smoke test.
