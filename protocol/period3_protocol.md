# Protocol for Period 3

English translation of the internal record that fixed the design before the controls were computed for Period 3. It was kept in a private repository and is not a public registration.

## Status of the periods

The results of Periods 1 and 2 were known when this design was fixed, so the results for these periods are descriptive. For Period 3 (approvals from 3 November 2023 to 30 January 2024, observed until 29 February 2024), no control had been computed. Only the total loss per token and results on unrelated questions were known.

## Design

- Main scope: cases in which all loss went through approvals sent by the owner. All direct approvals are a secondary analysis.
- Reference: the loss without a limit against the same attacker, who withdraws the balance at the approval and every later deposit on arrival.
- Expiry: fixed clock from the approval (ERC-8255), not extended by a withdrawal.
- Cost: all legitimate wallets with at least one use.
- 1,000 bootstrap samples, seed 17, by spender (benefit) and by wallet (cost).
- The delays of the delayed attacker come from Period 1.

## Criteria

| | Statement | Met if |
|---|---|---|
| K1 | The 7-day expiry averts a substantial share | at least 45%, lower 95% limit at least 30% |
| K2 | The cap averts more than the 7-day expiry | lower 95% limit of the difference above 0 |
| K3 | The cap needs more re-approvals than the 7-day expiry | lower 95% limit of the difference above 0 |

The results are in `output/tables.txt`. All three criteria were met.

The cap at twice the balance, the cost on the four valued tokens, the unaware attacker, the USD 100 floor, the count of USDT resets and the other additional checks were not part of these criteria. They are exploratory.

Known in advance: the blacklist has received few new addresses since 2 December 2023, so Period 3 contains fewer cases and mostly spenders that were already active.
