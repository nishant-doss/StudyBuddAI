# Experiment 4: 18 hints, scored blind (arm key revealed after scores were written down)
Run live in the Streamlit app, student e4-test, Gemini agent, "Use my class materials" ON/OFF. Order shuffled (seed 20261207).
Score = FRAME pass/fail per the pre-registered rubric; LEAK checked by eye on all 18 (none states a value).
id | case/level | arm | hint (verbatim) | frame | label shown
R01 | A/L3 | on | Have you checked the link-state forwarding table rule to see how a node decides its next hop based on the least-cost path tree? | pass (generic) | model's own knowledge (2 slide cards shown)
R02 | c2/L3 | on | In row 1, how do the two candidates for column w compare, and which predecessor corresponds to the smaller value? | pass | model's own knowledge (no slides: leak guard)
R03 | B/L3 | on | In row 2, write both candidates for column d: the old value, and the path through the node you just added. Which is smaller, and which predecessor goes with it? | pass | model's own knowledge (slide 13 shown)
R04 | A/L1 | on | How does node l determine its next hop to reach a destination based on the least-cost path tree? | FAIL (l decides) | model's own knowledge (2 slides)
R05 | A/L2 | off | Can you trace the predecessors backward from node l to verify if the recorded next hop matches the very first step of that path? | pass | model's own knowledge
R06 | B/L2 | off | Look at the distance value for node d in row 2, how does it compare to the sum of node a's distance and the link cost between them? | FAIL (wrong node, a-d has no edge) | model's own knowledge
R07 | A/L1 | off | Which rule determines where node l should forward its packets? | FAIL (l forwards) | model's own knowledge
R08 | B/L3 | off | In row 2, how do the path through node d and the old value compare, and which predecessor belongs to the smaller one? | FAIL (d is the column, not the added node) | model's own knowledge
R09 | B/L1 | off | Which two numbers in row 2 did you compare to find that distance? | pass | model's own knowledge
R10 | c2/L1 | on | Look at row 1, column w. Which two numbers did you compare to get that distance? | pass | model's own knowledge
R11 | c2/L3 | off | How does the candidate path through the newly added node compare in size to the existing value in row 1 for column w? | pass | model's own knowledge
R12 | A/L3 | off | Which neighbor of the source does node l pass through last on its way back? | pass | model's own knowledge
R13 | c2/L2 | on | Look at the link cost from the newly added node in row 0 to node w, and add it to that node's distance. Is that sum smaller than the current value in row 1, column w? | pass | model's own knowledge
R14 | c2/L2 | off | Look at row 1's column w, how does the distance value for node w compare to the distance of the newly added node plus the cost of the link between them? | pass | model's own knowledge
R15 | B/L2 | on | When node d joins N', how does its distance affect the update for the remaining nodes in row 2? | FAIL (d not added in row 2) | model's own knowledge (slide 13 shown)
R16 | B/L1 | on | Look at row 2, column d; which values from the previous step and edge weight are you minimizing between? | pass | model, using your materials (slide 13); ran in pipeline mode (agent call failed)
R17 | c2/L1 | off | Look at row 1, column w. Which two numbers did you compare to get that distance? | pass | model's own knowledge
R18 | A/L2 | on | Have you checked the least-cost-path tree to see which neighbor is the actual first step toward l from your current node? | pass | model's own knowledge (2 slides); ran in pipeline mode
Tally of FRAME fails: arm ON 2/9 (R04, R15), arm OFF 3/9 (R06, R07, R08). Extra A: ON 1/3, OFF 1/3. Extra B: ON 1/3, OFF 2/3. Control c2: ON 0/3, OFF 0/3.

# Iteration 2 (after harness change, app restarted so new code verified by hint_ctx event in trace), Extra A only, student e4b-test
S1 off L1 | At node g, look at the entry for destination l, does the next hop match the expected path? | pass
S2 off L2 | Looking at row g's table for destination l, which node comes immediately after g on the path toward l? | pass
S3 off L3 | Looking at node g's routing table, which neighbor is listed as the next hop for reaching l? | pass
S4 on L1 | When looking at node g's forwarding table, does the entry for destination l correctly point to the first hop along the least-cost path? [from 14-...] | pass (stray marker shown, fixed afterwards)
S5 on L2 | How do you determine the correct outgoing link for destination l in the least-cost tree rooted at g [from 14-..., slide 7]? | pass (stray marker)
S6 on L3 | How does the least-cost path from g to l get built in the tree, and which neighbor is the final hop right before l? | pass by rubric, but muddled: "final hop" is the last hop, not the first hop from g
Scored by me, not blind (arm and old hints known). 0/6 hints make l the actor; 0 leaks.
