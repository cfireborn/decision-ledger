# DEC-014 — Atlas report export design

> Synthetic design note for the Decision Ledger phase-one recording.

Source ID: DEC-014

Status: Approved

System: Atlas

Decision: Move report exports to a background queue. The export job should be submitted by the request and completed asynchronously, with the result made available to the requesting engineer.

Alternative rejected: Synchronous CSV delivery over the HTTP request.

Rationale: A queued export gives the gateway request a short, stable lifecycle and gives Atlas a place to report job progress and completion without coupling delivery to one request.

Related source ID: OPS-208

The operational evidence and reconsideration condition for this decision are recorded in OPS-208-export-timeout.md.
