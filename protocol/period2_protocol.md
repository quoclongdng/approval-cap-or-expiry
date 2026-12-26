# Protocol for Period 2

English translation of the internal record that fixed the analysis before any data of Period 2 were read. It was kept in a private repository and is not a public registration.

## Sample

- Approvals from 1 May to 3 October 2023, observed until 2 November 2023 (at least 30 days).
- Labels, the four valued tokens, and the definitions of withdrawal, approval and use are those of Period 1.
- Main attacker: withdraws the balance at the approval and every later deposit on arrival.
- The period is analysed once, with the code of Period 1.

## Hypotheses

| | Statement | Period 1 | Supported if | Period 2 |
|---|---|---|---|---|
| H1 | The rule "the spender has no contract code" covers most of the stolen value | 95.70% | at least 85% | 98.98%, supported |
| H2 | A 7-day expiry averts a substantial share | 65.38% (54.80 to 73.22) | at least 45%, lower 95% limit at least 30% | 61.25% (49.14 to 69.29), supported |
| H3 | A balance cap averts more than a 7-day expiry | 79.26% against 65.38% | lower 95% limit of the paired difference above 0 | 22.36 points (15.05 to 33.92), supported |
| H4 | The cap needs more re-approvals | 27.89 against 7.91 per 100 uses | lower 95% limit of the difference on the same wallets above 0 | 17.70 (9.99 to 24.07), supported |
| H5 | Holding an approval for 24 hours has no effect of its own | 0.15% | below 5%, counting only spenders blacklisted while waiting | 0.00%, not informative: 97.85% of the value belongs to spenders whose listing date is unknown |

H3 and H4 were formulated after Period 1 had been analysed, so Period 2 is their first test. The article uses the later design described in `period3_protocol.md`. H1 and H5 concern other defences. The value 7.91 in H4 refers to all legitimate wallets of Period 1; on the 400 sampled wallets it is 6.64.

## Computation

- 1,000 bootstrap samples, seed 17. Spenders are resampled for H2 and H3, wallets for H4. Differences are taken within the same sample.
- The cost of the cap is measured on 400 randomly drawn wallets, seed 17.
- Approvals made before the start of a period are not observed and are excluded.
- The clock of an expiry restarts when the owner uses the approval. The reference is the recorded loss, including the loss through Permit2.
