# How a runbook grows

Start with an outcome you care about and one action you can understand. Try it on a small example. Seeing the result often helps you explain why one choice works and another looks wrong. A runbook carries that reasoning into the next run.

As the procedure matures, **people and AI can spend less time repeating work and more time on the decisions that still need judgment.** A script can take over a well-understood operation. The runbook keeps its purpose, effects, and checks visible to whoever leads the work.

## Who leads as the work becomes familiar?

Consider two questions for each step. **Who makes the judgment?** **Which operations can a script repeat and check reliably?**

- **People** set the goal and the limits for this run. They retain choices that depend on preference, policy, or the consequences of being wrong.
- **AI** can investigate unfamiliar cases, compare options, and explain uncertainty. Within the scope you delegate, it can apply the documented criteria, act, and verify the result.
- **Scripts** carry out defined operations on explicit inputs. They check predictable conditions and flag exceptions for review.

A human or an agent can run the same script. Its availability grants no permission to act. Leadership can change within a step, even while the commands stay the same.

## One task over time

Suppose you prepare a [weekly list of requests that need follow-up](../ops/runbooks/weekly-follow-up.md). You can recognize a useful list, but you are still working out which fields tell you what belongs on it.

| Stage | Human | AI | Script |
| --- | --- | --- | --- |
| Exploration | Review a sample and point out that closed requests need no follow-up. | Compare examples to find a reliable status field. | Optional. A simple query can show the sample. |
| Repeated use | Resolve borderline cases and explain which choices should carry forward. | Try the rule on another week, show mismatches, and propose a check. | Extract the same fields for comparison. |
| Stabilization | Confirm which statuses to include, exclude, or set aside. | With permission, prepare the list and verify it against the source. | Apply the tested rules, flag unknown statuses, and account for every request ID. |
| Mature use | Set this week's scope and decide whether an exception changes the rule. | Investigate unexpected results when needed. A routine week may need no AI involvement. | Produce the list and report any missing, duplicated, or unclassified IDs. |

Different parts of the same runbook can be at different stages. Filtering may be routine while prioritizing the remaining requests stays human-led. A `ready` runbook can include a human decision and explain exactly when to ask for it. The stages need no separate tracking.

## How to decide what to hand over

**Keep a decision human-led** when reasonable people could choose differently based on priorities the evidence cannot settle. AI can still gather the evidence and explain the trade-off.

**Delegate to AI** when the runbook explains the evidence to use, the limits of the choice, and how to verify the outcome. You can delegate verification alone after making a change yourself.

**Use a script** when the same inputs and rules reliably lead to the same action, failures are detectable, and maintaining the script saves work. A short command in the runbook may already be enough.

## When an assumption changes

Revisit a decision when the goal, evidence, or consequences change. Keep using the parts of the procedure whose assumptions still hold.

This week the script lists eight open requests, excludes three closed ones, and flags one marked `pending_customer`. It verifies that each of the 12 source IDs appears exactly once across those groups. That check passes. The new status still needs a decision.

You can ask AI to investigate what the new status means and decide for yourself whether to include the request. If the list must be complete before distribution, hold it until the choice is resolved. Then recheck the affected request and verify the list.

## What carries forward

After working on your own, you can [share a rough observation](runbook-usage.md#share-feedback-after-a-run). An agent helping with execution can also flag a gap in a proposal. Either can lead to a clearer check, less repetition, or a decision returning to a person.

For example, “I left out `pending_customer` this week” explains one choice. Before making that a rule, check when a request waiting on a customer still needs follow-up. Test the proposed rule against a matching case and a nearby exception. Record a reusable decision and its rationale beside the affected step.

A readable runbook can remain the working form. A Skill can help reuse an approach that still needs contextual judgment. A script can take over repetition once the rule and its checks have proved reliable.

## Which tests are worth keeping?

At first, a few sample requests may be enough to learn what belongs on the list. Later, try a week with an unfamiliar status. Can someone following the runbook see which request needs a decision and when to hold distribution?

Once the ID check is stable, a small regression test can catch a mistake that totals hide. Given source IDs `A, B, C`, the output `A, A, C` must flag duplicate `A` and missing `B`. The test can also check that an unfamiliar status reaches review while the operator still decides whether to include it. Each week, verify the actual list against that week's source.

On the next run, can someone who missed the conversation explain the result, spot an exception, and know when to ask for help? Fewer repeated explanations and fewer manual checks of predictable results are useful signs of progress.

See the [writing policy](../plugins/runbook-ops/references/runbook-policy.md) for how to capture these decisions and the [design](design.md) for how the workspace supports them.
