# How a runbook grows

runbook-ops is a workspace for people doing work whose procedure is still taking shape. Start with an outcome you care about and one action you can understand. AI can investigate and suggest what to try. Seeing the result helps you say what counts as success, often more precisely than you could at the outset. A runbook carries that understanding into the next run.

## Who leads as the work becomes familiar?

Leadership can change within one runbook, even within one step. Someone has to decide what outcome matters, choose an action, carry it out, and judge the result. These responsibilities can have different owners. The table shows how the same procedure might develop.

| As the runbook grows | Human-led work | AI-led work |
| --- | --- | --- |
| First attempts | Describe the goal, choose among trade-offs, and judge a concrete result. Explain what would make it acceptable. | Investigate the current state, suggest a small trial, and show the evidence behind each option. |
| Repeated use | Review cases where a previous choice gives a surprising result. Decide whether the reason for an exception should apply next time. | Apply the documented criteria within the requested scope. Show where this case differs and what evidence would settle it. |
| Mature use | Set the scope for this run. Retain decisions that depend on preference, policy, or the consequences of being wrong. | Carry delegated steps through verification. Follow the documented exception path when the evidence falls outside the criteria. |

A procedure can be mature and remain largely human-led. For example, AI might gather all the evidence for a recurring decision while the operator keeps the final choice because the trade-off changes each time. In another step of the same runbook, both the choice and its verification may be routine enough to delegate together.

## How to decide what to hand over

Consider a recurring task that produces a list for someone to act on. On the first run, the operator reviews the list and notices that closed items are irrelevant. AI can help establish which field identifies a closed item. Once the criterion holds across different examples, the runbook can say how to filter the list and how to check the result. On a later run, the operator can delegate both operations. If the source introduces an unfamiliar status, AI can show the affected items and return that classification decision to the operator.

At the point where a choice matters, write down the evidence that supports it, how to tell whether the action worked, and what to do if the evidence is missing or contradictory. The operator can then delegate that part under the current request. When the goal, inputs, or consequences change, revisit the affected choice together. Other steps can continue under their established criteria wherever they are independent.

## What carries forward

During execution, follow the agreed procedure and surface gaps as improvement proposals. During authoring, keep reasons that would change a future decision. A one-time preference can stay in the conversation. A recurring judgment belongs beside the relevant step. Where a rule and its checks have proved stable, a script can take over the repetition. A Skill can help reuse a procedure that still needs contextual judgment. A readable runbook can also remain the working form.

Test the result on the next slightly different case. Can a person or AI who missed the original conversation tell which decisions they can make, what evidence to check, and when to hand a choice back? On the first run, success is an outcome the operator recognizes as useful. On later runs, it also means fewer repeated explanations and timely questions when something genuinely changes.

See the [writing policy](../plugins/runbook-ops/references/runbook-policy.md) for how to capture these decisions and the [design](design.md) for how the workspace supports them.
