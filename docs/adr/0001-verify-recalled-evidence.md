# Verify quoted evidence before displaying an answer

## Context

The first milestone used Cognee Graph Completion to generate prose and then rendered the retriever's reference descriptors. The descriptors showed which context was offered to the model. They did not establish which passage supported each sentence or whether a design note supplied the exact threshold kept in its linked issue. In the first live recording, the generated answer cited OPS-028 while the retriever correctly identified OPS-208.

## Decision

Get the context from Cognee Graph Completion at runtime. Let the local model select exact passages, then check the source ID and quotation against that recalled text before rendering them. A reconsideration condition must come from a passage that explicitly states one. Keep the workspace sources separate from conversation state.

## Consequences

A fresh conversation can reproduce a decision using the persistent graph. An engineer can open the source behind each quoted claim. Recall may omit useful information when no matching passage is retrieved or a quotation fails verification. The app surfaces the gap and the engineer can add the missing source.
