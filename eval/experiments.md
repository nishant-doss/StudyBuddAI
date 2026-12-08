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

## Experiment 2
(to be defined from case 5: transcription flags do not point at the cells that are actually misread)
