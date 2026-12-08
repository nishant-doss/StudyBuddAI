# Experiments (from observed failures only)
Method: baseline = git tag v1-baseline (5/8). For every experiment: write observation, hypothesis, success criteria BEFORE running; change one thing; retest ALL cases on the same inputs
(`python -m eval.retest`, photo cases use the saved baseline transcriptions in eval/fixtures so only the code differs); then decide keep / revise / revert.

## Experiment 1: derive N' from the finished cells when the handwritten row label is unreliable
**Observation (case 3, evidence/baseline-run-log.md):** a correct table with a valid tie order got "Cannot verify", because the transcriber misread the handwritten N' labels
(v read as r: uxyv -> uxyr; first letter read as v: uxy -> vxy). Every number was read right. With the 4 label letters corrected by hand the same table was "Verified correct".
**Hypothesis:** the N' label is redundant with the table (a node is finished exactly when its cell is blank/checked), but the checker trusts the label letters. If, when a label is
implausible, the checker rebuilds N' from the blank cells (and tells the student it did), case 3 will pass without hurting any other case.
**Plausible label** = only real nodes, contains the previous N', adds exactly one node. A plausible label is always trusted exactly as before. Only an implausible label triggers the rebuild.
**Success criteria (fixed before scoring):**
1. Case 3 passes (verdict valid, no wrong-step claim).
2. Cases 1, 2, 4, 7, 8 and extras A, B keep their baseline result (no regressions).
3. The student is told when a label was rebuilt (a note, not an error).
4. Cases 5 and 6 are NOT expected to change (different cause); if 5 changes, explain why.
**Change:** studybudd/dijkstra.py (label rebuild + note), app note display. **Retest:** all 8 cases + 2 extras, before vs after.
**Result (evidence/exp1-before-after.txt, same saved inputs, only the code differs):** baseline 5/8 -> 6/8.
Case 3: cannot_verify -> valid, and the student sees 4 notes saying which labels were rebuilt (criteria 1 and 3 met).
Cases 1, 2, 4, 7, 8 and extras A, B: identical to baseline (criterion 2 met). Cases 5 and 6: unchanged, as predicted (criterion 4).
Unit tests: 28 -> 31 (misread label rebuilt + noted; a real wrong-number-added error is still flagged; a plausible-but-wrong label is never overridden).
**Side effect to watch:** a label error is no longer a hard stop, so a student whose label is wrong AND whose blanks happen to form a plausible N' gets a note instead of "cannot verify". The note tells them what the checker assumed.
**Decision: KEEP.** Every other number is still checked against the true Dijkstra run; only the redundant label is inferred.

## Experiment 2: retrieval precision for grounded hints (class-materials RAG)
**Context:** the docs section (BM25 over per-slide passages) was added after the v2-exp1 tag. It is a new capability, not a fix, so it has no "baseline" in v1. Its first measurable weakness comes from its first run.
**Observation (first run on the 10 saved cases, before any tuning):** for case 2 (d1 old cost kept) the sources shown were lecture 14 slide 26 "Avoiding Count-to-Infinity" and slide 9 "Routing Convergence": real slides, wrong topic. The only on-topic text-rich Dijkstra slide (13/13, the worked example) is correctly withheld for d1 because d1 *is* that example, and slide 12 (the pseudocode) has almost no extractable text. So for d1 the right behaviour is to show nothing, but the system showed unrelated slides, which would mislead a student.
**Hypothesis:** the retrieval floor is too low. Short queries ("Dijkstra update D(v) min") let any slide that happens to contain 2 of the 3-4 query words through (count-to-infinity mentions "update" and "Dijkstra"). Slide titles name the topic in this deck, so requiring the query to match the slide's title, or else cover >=75% of the query terms, should remove off-topic slides without losing the right ones.
**Relevant slides, fixed BEFORE scoring** (from reading lecture 12-14 slide text):
- table-step findings (relaxation_error, initial_cost_error, wrong_pick, wrong_predecessor, missing_predecessor, wrong_number_added, n_not_cumulative, bad_start, table_incomplete, missing_cell): lecture 13 slide 12 or 13.
- forwarding findings (missing_forwarding_table, missing_forwarding_entry, wrong_forwarding): lecture 14 slide 7, or lecture 13 slide 3 or 8.
**Scored on:** the findings of cases 2, 4, 5, 7, A, B (the ones with an error or omission). Cases 1, 3 (no finding), 6 and 8 ("related" material, no fixed relevant list) are not scored.
**Success criteria (fixed before scoring):**
1. P1: number of cases showing at least one irrelevant source (a shown slide outside the relevant list) goes to 0.
2. P2: cases 4, 5, A, B (relevant slide available, not withheld) still show at least one relevant slide.
3. P3: cases 2 and 7 (d1, relevant slide withheld) show no source at all.
4. No change to any checker verdict (retest.py stays 6/8, the same 8 baseline results).
**Change:** studybudd/docs.py search(): a passage qualifies only if the query shares a term with its title, or covers >=75% of the query's terms (was: >=40% coverage). Nothing else.
**Result:** (to fill in)
**Decision:** (to fill in)

## Experiment 3 (planned): model-review tier for non-Dijkstra work (baseline case 6)
Observation O7 (case 6 failed: requirements extracted but never compared with the work). Success criteria were already fixed in the baseline: "omission named, findings labelled correctly". Needs a live Gemini run.

## Experiment 4 (planned): ground the hint in the retrieved slide (baseline Extra A, defect D2: hint misattributed the forwarding table). Needs live Gemini runs; judge blind to arm.

## Experiment 5 (candidate): two-pass transcription disagreement flags (baseline case 5).
