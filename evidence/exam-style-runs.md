# Exam-style runs (live app, student "exam-demo", 2026-12-09)

Question types taken from the CS 353 sample final (the exam files are not in the repo). Student answers had planted mistakes. App output copied verbatim from the result screen.

## Q4 count-to-infinity, no poison reverse (planted: round 3, node C written as 4, correct 5)
First wrong step: distance-vector trace: round 3, D_C(X) is not what the protocol gives (1 of 20 cells checked are off). [verified by tool]
Hint: Recheck that round for that node: which neighbours' vectors did it actually receive in the previous round? (rule-based hint)

## Q5 BGP paths (planted: path F C D B E J called valid, it is invalid)
First wrong step: path F C D B E J: your valid/invalid call disagrees with the export rules (the path is invalid: D learned the route from its peer C and exports it to its provider B (segment C D B)). [verified by tool]
Hint: Recheck the export rule at each AS along that path. (rule-based hint)
Other four paths: valid/invalid call matches the export rules (preferred-ness not checked) [verified by simulation]

## Q1 True/False (planted: statements 4 and 6 answered True, both are False)
Statement check: 8 of 8 answers compared with your class slides; 1 may disagree with a slide, 3 could not be checked (no slide settles them). This is model review, not verification.
Model review (not verified): Statement 4: a lecture slide may bear on your answer. Re-read it and decide again. From your materials: 15-inter-domain-routing, slide 38 (BGP Feature Summary)
Statement 6 (spanning tree) was not flagged: no slide was retrieved for it (known retrieval gap).
