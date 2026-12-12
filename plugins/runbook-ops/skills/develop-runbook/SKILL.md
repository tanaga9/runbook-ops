---
name: develop-runbook
description: Write, review, or improve a runbook from a goal, exploration findings, or an execution proposal. Check decision criteria, delegation, and recovery before marking it ready.
---

# Develop a runbook

Read the [shared policy](../../references/runbook-policy.md). Keep domain logic in the case. For review alone, apply the review checks below and report findings without editing files or changing readiness. Use the following steps when asked to write or revise the procedure.

1. Resolve the goal, target project, references, and runbook path. Check for an existing procedure for the same case before creating one. A rough goal is enough; ask only questions that affect the next useful step.
2. Draft the smallest useful procedure with a purpose, scope, inputs, and Steps grouped by meaningful outcomes. Prefer verb + object headings. Use Check / Act / Verify as completeness checks. Use `status: draft` while essential decisions remain unresolved. Start with visible commands.
3. Compare the intended result with available observations. If a question needs a collaborative trial, identify what to test with [explore-runbook](../explore-runbook/SKILL.md). Authoring covers document edits and requested investigation. For execution of a ready procedure, follow `run-runbook` within the user's authorized scope.
4. Apply lessons directly to prerequisites, commands, decision criteria, and recovery. Keep usage dates, execution results, and logs out of the document. Preserve valid rationale and concurrent edits.
5. Review the decisions, delegation, and authoring checks below. Mark `ready` when the procedure is sufficiently specified for its intended use. Disclose untested parts in the conversation. Readiness is not evidence of past success or permission to execute.

Return the path, material improvements, remaining uncertainty, and next useful action. If editing is blocked, report the proposed change without creating a replacement elsewhere. Do not require a complete questionnaire or add infrastructure for hypothetical reuse.

## Review decisions and delegation

Review consequential choices where they occur, including changes suggested by exploration or execution. For each affected choice, check the following against the [policy](../../references/runbook-policy.md#who-decides).

- What current evidence supports each outcome? Which choice can an agent make when delegated, and which requires the operator's judgment? Keep permission to act separate from selecting a target.
- What does the operator need to see? If evidence is missing, contradictory, or stale after a handoff, specify when to recheck, ask, defer, or stop and where to resume.
- How can the next operator verify that the intended result occurred and recover from partial completion?

Walk through a matching case and a nearby exception using the runbook alone. Flag any decision that depends on a rule found only in a sample prompt or the original conversation. Keep one-time inputs and delegation limits in the request. Check whether a narrower request still stops at its limit. Report which decisions the evidence supports, which remain human-led, and what is untested. A clear handoff to a human can be ready. Keep essential gaps in the draft until the procedure covers them.

Treat one-off choices and tentative explanations as leads. Preserve a reusable rule only where the evidence supports it, including its exceptions. A successful trial alone cannot expand future authorization.

## Review a possible script extraction

Apply the [extraction criteria](../../references/runbook-policy.md#when-to-extract-a-script) to the operation under review. Identify the evidence that its rule is stable, the review point that must remain visible, and what becomes easier to maintain. If the rule is still uncertain, keep the choice in the runbook and identify a useful trial. A review request alone leaves files unchanged.

When extracting, replace the inline implementation with a linked, runnable command and its expected effects. Keep one implementation. Check that the operator can still inspect the target, stop before a change, and verify or recover afterward. Update affected references if paths change.

## Review execution proposals

Assess the proposal against current evidence, the affected runbook, and relevant policy, documentation, Skills, and utilities. Identify whether the cause is the procedure, execution technique, or environment. Explain which suggestions to accept or reject. When edits are requested, make the smallest coherent correction within scope and report changed files and validation. Keep the proposal intact unless asked to update it.

## Authoring checks

Use the shared policy's code-block and human-review guidance before handing over a new or edited runbook:

- Can the operator understand target selection, decisions, effects, and verification from the runbook itself, including steps that call scripts?
- Does each block finish a meaningful unit? Combine mechanical intermediate steps, but preserve user choices and consequential review boundaries. Make merged failures stop dependent work.
- Is the normal path executable in order without accidentally entering recovery? Give optional branches clear triggers, skip paths, and return points.
- Are inputs derived from current state, choices populated automatically, stale state cleared, and success/failure visible without reading shell exit codes?
- Can the operator choose from a terminal list with the keyboard, copy visible text, and cancel safely? Apply the shared policy's interactive selection guidance.
- Does the human see only the information needed for the next decision? Keep detailed evidence available for AI without dumping it into routine output.
- Are explanations short, plain English, using bullets or compact tables? Keep status-only Front Matter and omit usage history.

Validate changed blocks and scripts with small temporary fixtures. For an extraction, compare the original and new behavior on equivalent inputs, including a normal result and a relevant failure or exception. Check actual effects, including what stayed untouched. For writes, also check recovery from partial completion where applicable. Do not operate on real targets just to test authoring. Report what was tested and what remains untested in the conversation.

Use existing runbooks as examples of writing choices, not templates for required tools, data types, or Steps. Start each case from its own goal and smallest useful action.
