# OPS-208 — Atlas export timeout support issue

> Synthetic support issue for the Decision Ledger phase-one recording.

Source ID: OPS-208

System: Atlas

Observed issue: A 100,000-row export took 37 seconds against a 10-second gateway limit.

Reconsideration condition: The team will reconsider synchronous delivery only after end-to-end p95 stays under 3 seconds for seven consecutive days on that workload.

Related decision ID: DEC-014
