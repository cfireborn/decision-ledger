# BUILD-001 — Decision Ledger citation checkpoint

Source ID: BUILD-001

System: Decision Ledger

Decision: We decided to retrieve runtime graph passages, have Ollama select quotations, and show a claim only when both source ID and exact quote match those passages.

Rationale: Baseline be6bec0 tried Cognee completion prose plus reference metadata. Live, the prose cited OPS-028, but its metadata identified OPS-208.

Operational evidence: Entire checkpoint 01M9XJ35XNDA9AAZGXQCGT6EWV records the change in commit afd0cb8, Verify citations against recalled graph passages.

The Decision and Rationale above are excerpts from the scoped prompt shown by `entire checkpoint explain 01M9XJ35XNDA9AAZGXQCGT6EWV`.
