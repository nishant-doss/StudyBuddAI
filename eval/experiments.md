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
**Result:** (to fill in)
**Decision:** (to fill in)

## Experiment 2
(to be defined from case 5: transcription flags do not point at the cells that are actually misread)
