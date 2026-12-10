# Storage, worker and scheduling

## Purpose

SQLite records jobs before execution and gives every desk a shared point-in-time history. A persistent queue lets a Mac resume work after sleep or a restart.

## Setup and implementation

Use Python sqlite3 on a local SSD with WAL and foreign keys. In the proposed worker, migrate the schema, then claim jobs with an expiring lease. Store large captures separately by checksum. Launch manually in Terminal for development. For login startup use a launchd LaunchAgent in ~/Library/LaunchAgents with absolute program, working-directory and log paths.

## Inputs and outputs

Feed each job an idempotency key, role, evidence cutoff and payload. In one transaction commit the result and follow-up job. Use UTC due times and record gaps when the Mac sleeps. Use SQLite backup APIs for consistent snapshots.

## Acceptance check

Interrupt between receipt and processing. On restart reclaim the lease and verify one ledger entry. Restore a backup to a separate directory and reconcile balances before trusting unattended runs.
