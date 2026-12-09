# Model's own answer on a TCP question (9 Dec, live app, gemini-3.5-flash-lite)

Question: the TCP slow start / fast retransmit / fast recovery problem (cwnd starts at 1 MSS, ssthresh 8, loss when cwnd reaches 16, RTO = 1 RTT).
The model sees only the assignment text, not the student's work. One run.

| Part | Model's answer | Correct (own simulation) |
|---|---|---|
| RTTs until first loss | 11 | 12 |
| Packets before first loss | 99 | 114 (115 if the lost packet counts) |
| SS+CA, 150 packets | 19 | 20 |
| FastRetransmit | 18 | 19 |
| FastRecovery | 15 | 16 |

Every part was wrong. The app shows this text only inside a collapsed box labelled "it can be wrong", with a warning that no tool checked it.
