# Outcome metric and DVF update (Reflection section)

## Outcome metric
**Primary: false-accusation rate and first-error accuracy on typed or confirmed tables.**
- *First-error accuracy* = planted-error submissions where the first wrong step shown is the true first wrong step / planted-error submissions. This is what a student gets from the tool: the right place to look.
- *False-accusation rate* = correct submissions that get a "wrong step" verdict / correct submissions. A tutor that blames a correct table teaches the student to distrust it, so this one is the stricter rule.
- *Leak rate* = hints that state an expected value / hints shown. Target 0.
- *Honest-uncertainty rate* = inputs the tool cannot check that are labelled "cannot verify" or "model review, not verified" / such inputs. Target 100%.

| Metric | Result so far | Source | Not yet measured |
|---|---|---|---|
| First-error accuracy | 4/4 planted-error submissions where the transcription was right (baseline cases 2 and 7, Extra A, Extra B); the 5 retest-harness error cases also pass | baseline-run-log.md, eval/retest.py | 24 held-out solutions from the proposal were not written; n is small |
| False-accusation rate | 1/3 on photographed correct tables (case 5: a misread cell produced a confident false error); the other two did not accuse (case 1 correct, case 3 "cannot verify") | baseline-run-log.md | no fix for case 5 yet (next step) |
| Leak rate | 0/24 hints in Experiment 4 (18 round 1 + 6 iteration 2), none seen in the hints of the Experiment 5 runs, plus unit tests of the guard (hardened after I found it missed a value followed by a full stop, upper case, and number words) | evidence/exp4-hints-blind.md, tests | no adversarial human red-team |
| Honest-uncertainty | 100% on the cases tried (negative costs, no graph, no table, essay answers) | cases 6, 8, T6, T9 | |
| Tool-call correctness (agent) | baseline 6/10 -> 10/10 on the ten tool cases (three failures were harness bugs) | Experiment 5 | one run per case |
| Retrieval precision (sources shown) | wrong-slide sources removed on the held-out set: 2/7 -> 5/7 | Experiment 2 | recall trades off |

**Outcome for the student (not measured, and I will not claim it):** time to find your own mistake, or whether recommendations improve scores in later sessions. That needs real students. The proxy I can show today is that the tool points to the correct step and never gives the answer.

## DVF update (against the proposal)
**Desirability.** Still plausible, still unproven. The proposal's evidence was a pain point (students cannot tell where their work went wrong and answer keys only say right/wrong); I have no new user evidence. The risk I did find: a confident false accusation (case 5) is worse than no tool. Next step is to put the tool in front of 2-3 CSCI 353 students and record whether the hint helped.
**Viability.** Free tier only. The per-check cost is a few Gemini calls; the verdict path is deterministic code, so a model outage degrades to the fixed pipeline (observed live: Gemini HTTP errors fell back to pipeline mode; retries now added). A real course needs a per-course problem pack and lecture upload, which the app already supports.
**Feasibility.** Built and tested for CSCI 353 Dijkstra/forwarding, with arithmetic and model review for other assignments. What got harder than the proposal assumed: reading handwriting reliably (case 3, case 5), and keeping hints from misdirecting (Experiment 4). What got easier: the verdict itself, because a deterministic checker is exact. The pivot from EE109 Boolean algebra to CSCI 353 was driven by available course content (14 lecture PDFs), not by feasibility of the checker.
**Why AI at all?** The verdicts come from code. The model does the parts code cannot: reading messy handwriting into a table, pulling the exact equation and the list of required parts out of free text, writing a Socratic hint that fits the student's error, and reviewing explanation-style answers (clearly labelled "not verified"). Without it the tool would only accept perfectly formatted tables.
