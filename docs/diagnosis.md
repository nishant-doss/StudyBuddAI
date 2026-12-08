# Real-run diagnosis: why the hint for a wrong forwarding entry blamed the wrong node

**Run:** Extra A (item 10), assignment "Run Dijkstra from g and give the forwarding table at g". The student wrote the Dijkstra table correctly and `l=h` in the forwarding table (correct next hop is `i`).
**Traces:** evidence/traces/exp4-d2-20261207-180459-33a78d.jsonl (materials ON), exp4-d2-20261207-180543-db9fd9.jsonl and exp4-d2-20261207-180926-eff4b0.jsonl (materials OFF); the original baseline run is in evidence/baseline-run-log.md (Extra A, D2).

## What the trace shows
1. `check_dijkstra_table` returned verdict error, 1 finding: `wrong_forwarding`, node l. This part is correct and verified by the tool.
2. Retrieval (when materials were ON) returned lecture 14 slide 7 ("Updating Forwarding Tables") and lecture 13 slide 13: right slides.
3. The report's hint was "How does node l determine its next hop to reach a destination..." (ON) and "Which rule determines where node l should forward its packets?" (OFF). Both make l the actor. In link-state forwarding, the table belongs to the source g; l is a destination row in g's table. The student's actual error is the l row of g's table.

## Which layer failed
| Layer | Evidence | Verdict |
|---|---|---|
| Model | Gemini can describe forwarding tables correctly (the later hints "at node g, look at the entry for destination l" came from the same model) | Not the root cause |
| Prompt | The hint prompt gave "finding wrong_forwarding, node l" and a template idea "Check your forwarding entry for l." Nothing said whose table it is | **Root cause (part 1)**: the prompt left out the one fact that decides the framing |
| Context | With materials ON the right slide was in the prompt, yet the model did not use it (basis "model", cited []). 5 of 6 slide-bearing runs in Experiment 4 were labelled "model's own knowledge" | Missing context was NOT the cause; adding it did not fix it (Experiment 4 round 1) |
| Harness | The finding carried no source node; the leak guard only checks for answer values, so a hint that is wrong but contains no value passes | **Root cause (part 2)**: no check that the hint is coherent with the table's owner |
| Loop | One generation, no review of the hint before showing it | Contributing: nothing could catch the misframing |

## Fix and evidence
Harness change: pass the source node into the finding's hint step, tell the model the table belongs to the source and that the node is only a destination, make the template name the source, and block a hint that makes the destination the actor (fall back to the template). Retest of the same case, 6 runs: 0/6 misframed, 0 leaks (evidence/exp4-hints-blind.md, Experiment 4 iteration 2). The first attempt to retest ran stale code in the Streamlit process; I proved which code ran by adding a `hint_ctx` trace event, and discarded those runs.

## What I would not claim
The block rule never fired in the live retest, so it is untested outside unit tests; the improvement came from the prompt context. Six runs, one case. S6 still said "final hop right before l" (first vs last hop confusion), so the hints are better framed, not fully correct.
