---
status: ready
---

# Prepare a weekly follow-up list

Decide which requests need a reminder this week. Use only the [12 fictional requests](weekly-follow-up/requests.csv). Report the list in the terminal or conversation. Neither command writes files or sends messages.

Start at the runbook-ops checkout root with Python 3.10+ and a shell. No packages, workspace, or network access are needed. Follow the steps yourself or ask [run-runbook](../../plugins/runbook-ops/skills/run-runbook/SKILL.md) for help. For example, “Classify the sample and stop at the first decision I need to make.”

## Step 1. Group the requests

Run the read-only [classifier](weekly-follow-up/classify.py). The UTF-8 CSV starts with `id,status`. Each row needs a unique ID and a status. Both fields use ASCII letters, digits, underscores or hyphens.

```zsh
python3 ops/runbooks/weekly-follow-up/classify.py ops/runbooks/weekly-follow-up/requests.csv
```

Check the IDs in each group before asking for a decision. `VERIFIED` confirms that each input ID appears exactly once. Swapping two statuses can still leave the counts unchanged.

| Status rule | Expected group in this sample |
| --- | --- |
| `open` → Include | `R01`–`R08` (8) |
| `closed` → Exclude | `R09`–`R11` (3) |
| Any other status → Review | Only `R12=pending_customer` (1) |

Expect `HOLD` after `VERIFIED`. The check succeeded and Step 2 needs a decision. On `STOP`, a command failure, or any mismatch, discard the list. Check the working directory and input against the table. Restart at Step 1 once the discrepancy is resolved.

## Step 2. Decide who needs a reminder

The sample flags `R12` as `pending_customer`. The customer owes a reply, but the status alone cannot tell us whether a reminder is due. An agent can explain the options. The operator decides for this week.

| Operator's decision | Action |
| --- | --- |
| A reminder is due this week | Include `R12` in the proposed list. |
| Wait for the customer | Exclude `R12` this week. |
| Undecided or unavailable | Report `HOLD` with the ID and status. Leave the list provisional and pause here. |

Use only the operator's explicit choice for this run. If the agent was asked to stop at the decision, the answer alone does not delegate verification. To hand back both the choice and the next task, the operator might say “Wait for the customer on R12 this week. Verify the list and report it.”

When resuming, repeat the read-only check in Step 1 within the agreed scope. If the ID or status changed, discard the old decision and resolve the discrepancy before asking again.

## Step 3. Verify the list

Compare the proposed groups with the source. From the checkout root, display the rows without changing them.

```zsh
cat ops/runbooks/weekly-follow-up/requests.csv
```

Check that every source row still matches the Step 1 table. Keep the open and closed groups intact and count `R12` only on the chosen side. Every source ID must appear exactly once across the final two groups. A duplicate can hide a missing ID even when totals match.

If the read fails or any check fails, hold the list and restart at Step 1 after investigating the discrepancy. Otherwise report the follow-up IDs, the operator's decision for `R12`, and the counts (9 included and 3 excluded, or 8 and 4). Stop here. Distribution is outside this runbook.
