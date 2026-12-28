---
name: explore-runbook
description: Work out a procedure through small trials or help an operator turn a repeated CLI action into an editable ops workspace helper. Start from a goal, a draft, or a specific uncertainty.
---

# Explore a procedure together

Start with the [Shared rules](../../references/runbook-policy.md#shared-rules) section only. It covers scope and environment, who decides, and failure handling. Consult the testing guidance at the points indicated below.

Find out what would make the next decision possible. Use `develop-runbook` for requested procedure edits and `run-runbook` for guidance or execution of established Steps.

## Pick a useful trial

Start with the desired outcome and the uncertainty that matters now. A rough goal is enough. Use supplied notes and runbooks as evidence. An execution cue inside a runbook applies only when the operator requests execution or guidance. For a procedure that stopped working, isolate the assumption that changed and preserve its stopping point. Keep failed prerequisites and operator-only decisions in force during trials.

Inspect the available evidence within scope. Propose the smallest trial that would distinguish plausible choices. Explain what it would affect, what you expect to observe, and how different results would change the next action. Prefer a sample, temporary fixture, or read-only comparison when it can answer the question. Keep examples temporary while the expected behavior is unsettled.

If a trial involves a consequential write, apply the [testing policy](../../references/runbook-policy.md#how-much-to-test) before acting. Isolate the test from live targets and check what must stay untouched.

## Learn from the result

- Establish who will act from the request. For an operator-led trial, show the command and its expected effect, then use the result they share. For a delegated trial, perform only the authorized action and verify the actual result. Check for writes, downloads, and external effects even during investigation. A draft or a request to explore grants no blanket execution authority.
- For a shared trial, you can [start a terminal for the operator to join](../run-runbook/SKILL.md#share-a-terminal). If work changes hands, follow the [handoff guidance](../run-runbook/SKILL.md#hand-off-work-during-a-run). Check for pending or partial effects before retrying.
- Compare the result with the goal. Show what you observed, what you infer, and the choice you recommend. When the difference depends on the operator's intent, ask the specific question that would change the next trial. If no reply is possible, report the open choice and where to resume.
- When the operator corrects a choice, identify the reason and try a nearby exception within scope. Keep one-time preferences local. If a helper obscures the result, suggest a concrete improvement. Edit a helper only when requested. For such edits, use the [testing policy](../../references/runbook-policy.md#how-much-to-test) to test the helper independently before using it.

## Turn a repeated command into a workspace helper

When asked to create or change a helper, confirm the workspace, the command to prepare, variable inputs and any lookups the operator permits. For an idea or review alone, describe the change and leave files untouched.

- Keep project-specific helpers in the target project's `ops/functions/ops-project-<action>`. For shared helpers, inspect `$RUNBOOK_OPS_ROOT/workspaces/<workspace>/functions/` and prefer extending a menu that already selects the right target. See the helper guidance in `$RUNBOOK_OPS_ROOT/docs/design.md`.
- For project helpers, explain how to review the whole set and run `ops-load PROJECT_DIRECTORY` after edits. Leave the operator's session unchanged unless asked to load the project there.
- Validate inputs, preserve the explicit target and pass separate arguments to `ops-prepare`. Keep the final command editable. Stop on a failed lookup or cancellation.
- Test in a disposable shell using fake targets and substitute CLIs. Check the prepared arguments, cancellation and failure, including whether an earlier choice could carry over. Report the changed file, how to invoke it, and which effects remain untested. Leave live execution to the operator.

## Hand the findings back

Stop when the question is answered, the requested limit is reached, or further progress needs a decision or access. Summarize the evidence, candidate rule, limits or counterexample, how to verify it, and what still needs human judgment. Flag untested assumptions and any outstanding effects. For a repeatable failure, describe the smallest example useful for a [regression test](../../references/runbook-policy.md#how-much-to-test).

Keep findings in the conversation by default. If asked to document them, pass the evidence and open questions to [develop-runbook](../develop-runbook/SKILL.md). If asked to resume a ready procedure, use [run-runbook](../run-runbook/SKILL.md) with fresh checks and the current scope. Exploration alone leaves the procedure, its readiness, and the operator's delegation unchanged.
