# Limit the Amount or Limit the Time? Token Approval Controls Against Approval Phishing on Ethereum

Code and case-level results for the article of the same title. This is a release repository transferred from an internal development repository.

The study replays real approval-phishing thefts on Ethereum under two default limits, an approval capped at the wallet balance and an approval that expires, against the same attacker, and counts the extra approvals that the same limits would require from legitimate wallets.

## Reproduce the article

```
pip install -r requirements.txt
python reproduce.py
```

This takes less than a minute and needs no network. It writes `output/results.json` (all averted shares, costs and intervals), `output/tables.txt` and the trade-off figure. The added transactions in the figure and in the article are `cost_four_tokens_net_transactions` in `output/results.json`: re-approvals plus USDT resets to zero, minus approvals made with an empty wallet, which would only be postponed.

## Contents

| Path | What it is |
|---|---|
| `reproduce.py` | Rebuilds the result tables and the trade-off figure from `data/`. |
| `data/cases_*.csv` | One row per case (one token in one victim wallet), without addresses. |
| `data/wallets_*.csv` | One row per legitimate wallet with at least one use, without addresses. |
| `data/totals.json` | Total loss per period, including the loss through Permit2 that neither control covers. |
| `protocol/` | The two records that fixed the criteria before Period 2 and before Period 3 were analysed. |
| `pipeline/` | Scripts that build `data/` from public blockchain records. |

`period1` is June 2022 to April 2023, `period2` is May to November 2023, and `period3` is November 2023 to February 2024.

### Columns of `cases_*.csv`

| Column | Meaning |
|---|---|
| `token` | USDT, USDC, DAI or WETH |
| `spender_group` | Anonymous number of the spender that took the most value in the case; the unit of the bootstrap. Numbers are not comparable between periods. |
| `signed_share` | Share of the loss that went through approvals given by signature (0 = all sent by the owner) |
| `loss_recorded` | Recorded loss in US dollars. The article excludes the 15 cases with a value of 0, whose recorded transfers moved no tokens; only `registered_averted` in `output/results.json` keeps them. |
| `loss_none`, `loss_cap`, `loss_expiry_*` | Loss without a limit and under each control, with an attacker who withdraws the balance and every later deposit immediately |
| `loss_cap_double`, `loss_cap_x*` | Cap at twice (or another multiple of) the balance |
| `loss_*_floor100` | The cap is never below USD 100, or below the requested amount if that is smaller |
| `loss_cap_double_and_expiry_7d` | Cap at twice the balance combined with a 7-day expiry |
| `*_delayed` | The attacker withdraws with delays drawn from Period 1 and knows the expiry; mean of 100 draws |
| `*_delayed_unaware` | Same delays, but the attacker does not know the expiry |
| `*_recorded` | The attacker only makes the recorded withdrawals |
| `*_30days` | Main attacker, observation cut 30 days after the first approval |
| `*_requested` | Finite requested amounts are kept as an additional limit, and events in one block follow their order in the block |
| `*_linked` | Payments of the owner that the replay blocks are deducted from later deposits |
| `spender_seen_before` | Period 3 only: 1 if the spender also appears in the thefts of Period 1 or 2 |

### Columns of `wallets_*.csv`

`uses` is the number of legitimate uses, `reapprovals_*` the extra approvals under each control, and `reapprovals_cap_first_use` those that occur at the first use of an approval. `reapprovals_idle_expiry_7d` uses a clock that restarts when the owner uses the approval, and `in_registered_sample` marks the 400 wallets per period of the design that was fixed before Period 2. Columns ending in `_four_tokens` count only USDT, USDC, DAI and WETH, and those ending in `_usdt` only USDT. `resets_*_usdt` counts the re-approvals that need a preceding reset to zero because part of the old cap is left. `approvals_while_empty*` counts approvals made with a zero balance and used later. `*_unlimited_four_tokens` counts only uses of approvals with an unlimited amount (at least 2^96 units), and `*_30days_four_tokens` only uses within 30 days of the approval. `empty_usdt_group` marks the wallets of Period 1 that approved USDT with a zero balance in February or March 2023.

## Rebuild the data

The pipeline reads public records and needs about 10 GB of memory. It expects three inputs, whose locations are set by environment variables:

| Variable | Content |
|---|---|
| `LABELS_FILE` | Parquet table (`address`, `first_seen`, `in_current`, `source`) made from the Scam Sniffer list, https://github.com/scamsniffer/scam-database. The list is not redistributed here (GPL-3.0). |
| `APPROVALS_DIR` | Daily files (`date=YYYY-MM-DD.parquet`) with all approval events of the period, from the AWS Public Blockchain data set |
| `ACTIVITY_DIR` | Daily files with the active sender addresses, from the same source (used only for descriptive counts) |

`WORK_DIR` holds intermediate files, including `price/` with daily ETH/USDT closing prices. Set `P17_KY` to `kp` (Period 1), `xn` (Period 2) or `m3` (Period 3), create `results/`, `results_xn/` or `results_m3/` next to `pipeline/`, and run the steps from inside `pipeline/` in the order given in the first line of each script. Some keys of the intermediate JSON files are in Vietnamese. The final tables in `data/` are in English.

## Data and privacy

All records are derived from the public Ethereum blockchain. The released tables contain no wallet addresses and no transaction hashes.

## Licence

MIT for the code, see `LICENSE`. Third-party data keep their own licences.

## Contact

Quoc Long Nguyen, School of Data & Artificial Intelligence (SDA), Duy Tan University, Da Nang, Viet Nam.
nguyenquoclong1@dtu.edu.vn (primary), quoclongdng@gmail.com. ORCID 0009-0004-3407-1728.
