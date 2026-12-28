# runbook-ops

runbook-ops helps you turn a task you are still figuring out into a procedure you can repeat. You set the goal. AI can investigate options and carry out the steps you delegate. As rules become reliable, scripts can handle repetitive work and flag exceptions.

The Markdown runbook explains why a choice makes sense, how to check the result, and when to bring a decision back to you. You can run a script yourself, ask Codex to verify its output, or delegate the whole step. See [how a runbook grows](docs/concept.md).

## Choose how to start

- **Try a small example.** [Prepare a weekly follow-up list](ops/runbooks/weekly-follow-up.md) from 12 fictional requests. A local Python script checks the IDs. You decide what to do with one unfamiliar status. Nothing is sent.
- **Work on your own.** Open the runbook, check its inputs, and follow the steps in your terminal.
- **Work with an agent.** [Ask directly](#use-the-skills) for guidance or delegate a specific action. You can change who leads during the run.
- **Repeat a CLI invocation.** [Optional examples](#start-codex-for-a-runbook) show how to supply the same request and different inputs on later runs.

## Enter the workspace

To use this checkout from any directory, define its absolute path in `~/.zshrc` (replace the example), then open a new terminal:

```zsh
export RUNBOOK_OPS_ROOT="/absolute/path/to/runbook-ops"
```

Prepare Python once. If `RUNBOOK_OPS_ROOT` is unset, run these setup commands from the runbook-ops checkout root:

```zsh
[ -d "${RUNBOOK_OPS_ROOT:-.}/.venv" ] ||
  python3 -m venv "${RUNBOOK_OPS_ROOT:-.}/.venv"
```

On macOS, double-click `ops.command`. Use ↑/↓ and Enter to start a **New** workspace or **Join** an existing session by workspace and session ID. Run `"${RUNBOOK_OPS_ROOT:-.}/ops.command" local` to open a fresh Local workspace directly. You can also pass `aws`, `azure`, or `salesforce`. Run from the checkout root if `RUNBOOK_OPS_ROOT` is unset.

An agent can start a workspace before you open Terminal. This command returns JSON with the new `session_id` once the prompt is ready.

```zsh
"${RUNBOOK_OPS_ROOT:-.}/ops.command" --detach local --title "Review incoming requests"
```

From another shell, use [`ops-exec`](docs/runbook-usage.md#execute-a-command-in-a-workspace) with the returned session ID to run an authorized command directly in that workspace. Reuse the ID to keep the same directory and variables. For commands the operator will review and run, use `ops-input`.

Use `ops-title "Review incoming requests"` to label a workspace. Press Ctrl+D at the empty workspace prompt to disconnect just your terminal and return to the picker. Choose **Join** to resume, even after the last terminal disconnects. Run `exit` to end the shared shell for everyone, or highlight a detached session and press Ctrl+X to review and end it.

The shell refreshes [shared workspace helpers](docs/runbook-usage.md#human-led-workspaces) before each command. To use [project helpers](docs/runbook-usage.md#load-project-helpers), review the project's `ops/functions/ops-project-*` files and run `ops-load /path/to/project` in the workspace. Run `ops-load` to see the active project or `ops-load --clear` to remove its helpers.

To activate the runbook venv, history, and prompt in your existing interactive zsh instead:

```zsh
source "${RUNBOOK_OPS_ROOT:-.}/shell/ops.zsh"
```

`ops.zsh` sets `RUNBOOK_OPS_ROOT` to the absolute checkout path when it is unset. Runbook execution uses that resolved root.

Run `ops-leave` to restore the previous environment after sourcing. The working directory and case variables stay in the current shell. Source from `.zshrc` only if you want runbook mode in every terminal.

## Tools

| Tool | Role |
| --- | --- |
| zsh | Workspace and interactive commands |
| fzf | Keyboard selection in the workspace picker, action menus, and runbook menus |
| tmux | Required by `ops.command` for one-pane workspaces and on-demand screen sharing |
| Python 3.10+ | Dedicated venv and readable inline scripts |
| Starship (optional) | Dedicated prompt; a basic prompt works without it |
| Obsidian (optional) | Edit Notes and runbooks; any Markdown editor works |

Individual runbooks declare additional tools. No package installation, CLI registry, or framework is required.

## Use the Skills

Describe the outcome in your own words. For an existing procedure, give its path, the inputs for this run, and any limits. With the plugin installed, you can name the Skill directly. With a checkout, point Codex to the linked `SKILL.md` and supply the absolute `RUNBOOK_OPS_ROOT`. You can start without a prompt file or a shared terminal.

| What you want to do | Skill | Example request |
| --- | --- | --- |
| Try an uncertain step together | [explore-runbook](plugins/runbook-ops/skills/explore-runbook/SKILL.md) | “Compare two ways to filter this sample. Show me where they disagree.” |
| [Add a workspace helper](docs/design.md#adding-a-workspace-helper) | explore-runbook | “Add a Local helper that prepares a short Git status for a directory. Test it with a temporary directory and leave execution to me.” |
| [Summarize an existing session](docs/runbook-usage.md#ask-for-a-session-summary) | [run-runbook](plugins/runbook-ops/skills/run-runbook/SKILL.md) | “Summarize SESSION_ID using metadata only. Tell me what is pending and stop.” |
| Write or review a procedure | [develop-runbook](plugins/runbook-ops/skills/develop-runbook/SKILL.md) | “Use these findings to update the draft. Check which choices still need my judgment.” |
| [Share feedback after working on your own](docs/runbook-usage.md#share-feedback-after-a-run) | develop-runbook | “I keep counting IDs by hand. What could we simplify in the weekly check?” |
| Operate the terminal yourself | [run-runbook](plugins/runbook-ops/skills/run-runbook/SKILL.md) | “Guide me through this runbook. I'll run the commands.” |
| Delegate part of the work | run-runbook | “Check the inputs and stop before the first change.” |
| Delegate the whole procedure | run-runbook | “Run this through completion and verify the results.” |
| Join a delegated run later | run-runbook | “Run this in one shared workspace. Tell me the session ID so I can join later.” |

Start exploration with a goal, a draft, or a question about an existing step. Guidance and delegated execution use a `ready` runbook.

You can [change who leads](docs/runbook-usage.md#change-who-leads-during-a-run) in the same session. Joining to watch or disconnecting leaves the current instructions in effect. Say “I'll take over” to pause new commands. Later, ask “Verify the result only” or “Verify and continue up to the agreed limit.”

You can [choose where commands run](docs/runbook-usage.md#choose-where-commands-run) or name an existing session. By default, Codex uses its own environment for independent work and keeps one shared shell when you want to join or later steps need the same shell state.

Humans and agents follow the same Steps. Headings describe the work; **Check / Act / Verify** guide the necessary checks, operations, and verification. Commands remain visible in the Markdown.

Keep one Markdown entry point per case under the project's `ops/runbooks/`. A short command can stay inline indefinitely. When an operation and its checks are stable, a [case script](docs/design.md#case-scripts) can make it easier to repeat. Keep the decision, effects, and verification visible in the runbook. See [when to extract a script](plugins/runbook-ops/references/runbook-policy.md#when-to-extract-a-script).

Start with small samples. As a rule settles, [keep a regression test](plugins/runbook-ops/references/runbook-policy.md#how-much-to-test) with the case when a mistake would be costly or hard to spot. Verify the actual result on every run.

Keep lessons that improve future decisions in the procedure. Leave execution logs and usage dates out. The project's `ops/inbox/` is optional. General Notes can remain in their Vault.

## Start Codex for a runbook

The files in `ops/prompts/` are optional examples for repeated use. Each works with the absolute `RUNBOOK_OPS_ROOT` and the relevant inputs. You can also state the same request directly.

### Explore, guide, or stop at a limit

| Example | What to supply |
| --- | --- |
| [Explore](ops/prompts/explore-runbook.md) | Goal, question, and allowed trial |
| [Guide](ops/prompts/guide-runbook.md) | Runbook, inputs, and what you will do yourself |
| [Stop at a limit](ops/prompts/run-until.md) | Runbook, inputs, permitted actions, and stopping point |

For example, launch guidance directly from a checkout. Set `runbook_file` to an absolute path and add the case inputs to your request. Set `--cd` to the target project if it differs from the checkout.

```zsh
codex -m "$(cat -- "${RUNBOOK_OPS_ROOT:?Set RUNBOOK_OPS_ROOT}/codex-model.txt")" --cd "$RUNBOOK_OPS_ROOT" \
  "Read and follow $RUNBOOK_OPS_ROOT/plugins/runbook-ops/skills/run-runbook/SKILL.md
RUNBOOK_OPS_ROOT: $RUNBOOK_OPS_ROOT
Runbook: ${runbook_file:?Set runbook_file}
Guide me through the first step. I will run the commands and share the results."
```

### Full execution

Both examples delegate the same model-pair procedure. The interactive example states the request directly. The non-interactive example reuses the [full execution sample](ops/prompts/run-runbook.md). The mode determines whether the agent can ask questions during the run. The operator retains any decisions reserved for them.

For a shortcut in chat, the [model-pair example](ops/prompts/organize-downloaded-model-pairs.md) already names the runbook and requests interactive execution. Supply the checkout and category paths.

- **Model-pair inputs:** Set the shell variable `pair_root` to the absolute category directory for this run. Both examples use it for sandbox access and pass the path in the launch prompt. See the [runbook inputs](ops/runbooks/organize-downloaded-model-pairs.md#inputs).
- **Model:** edit [codex-model.txt](codex-model.txt), containing one model name without quotes or comments. It also applies to the runbook's optional Codex recommendation.
- **Paths:** `--cd` selects the target Codex project; these bundled examples use `RUNBOOK_OPS_ROOT`. For another case, change `--cd`, the runbook path, and each `--add-dir` as needed. Keep `RUNBOOK_OPS_ROOT` pointing to the shared tools checkout. Relative runbook paths resolve from the identified target project, not the launch directory.
- **Permissions:** these examples enable automatic approval review and network access for API retrieval. Adjust them for the case; see the official [Codex configuration reference](https://developers.openai.com/codex/config-reference).

#### Interactive execution

Run the procedure and resolve operational questions in conversation.

```zsh
codex -m "$(cat -- "${RUNBOOK_OPS_ROOT:?Set RUNBOOK_OPS_ROOT}/codex-model.txt")" \
  --cd "$RUNBOOK_OPS_ROOT" \
  -c 'model_reasoning_effort="medium"' \
  -c 'sandbox_workspace_write.network_access=true' \
  --approve-for-me \
  --add-dir "$HOME/Downloads" \
  --add-dir "${pair_root:?Set pair_root to the absolute category directory}" \
  "Read and follow $RUNBOOK_OPS_ROOT/plugins/runbook-ops/skills/run-runbook/SKILL.md
RUNBOOK_OPS_ROOT: $RUNBOOK_OPS_ROOT
Category directory: $pair_root
Mode: interactive.
Runbook: $RUNBOOK_OPS_ROOT/ops/runbooks/organize-downloaded-model-pairs.md
Execute this runbook through completion and verify the results."
```

#### Non-interactive execution

Use `codex exec` when the procedure can run without a conversation.

```zsh
runbook_request=$(cat -- "${RUNBOOK_OPS_ROOT:?Set RUNBOOK_OPS_ROOT}/ops/prompts/run-runbook.md") &&
codex exec --ephemeral \
  -m "$(cat -- "$RUNBOOK_OPS_ROOT/codex-model.txt")" \
  --cd "$RUNBOOK_OPS_ROOT" \
  -c 'model_reasoning_effort="medium"' \
  -c 'sandbox_workspace_write.network_access=true' \
  --approve-for-me \
  --add-dir "$HOME/Downloads" \
  --add-dir "${pair_root:?Set pair_root to the absolute category directory}" \
  "$runbook_request
RUNBOOK_OPS_ROOT: $RUNBOOK_OPS_ROOT
Category directory: $pair_root
Mode: non-interactive.
Runbook: $RUNBOOK_OPS_ROOT/ops/runbooks/organize-downloaded-model-pairs.md"
```

### Review and improve separately

Tell `develop-runbook` what slowed you down or where you had to make a judgment. Paste a rough note in chat or point to a file in the target project's `ops/inbox/`. A review leaves files unchanged. Ask explicitly to apply changes.

For AI-assisted runs, use the lower-cost model in `codex-model.txt` for execution. If it produces a proposal, pass the path to `develop-runbook` in a separate session with a more capable model.

Example request: “Use develop-runbook to review this proposal and improve the affected procedure and related documentation: `<proposal path>`. Validate changed behavior without operating on real targets.”

## Reference

- [How a runbook grows](docs/concept.md) shows how people, AI, and scripts share the work as a procedure matures.
- [Usage](docs/runbook-usage.md): workspace settings and execution conventions.
- [Design](docs/design.md): the small responsibility boundary.
- [Policy](plugins/runbook-ops/references/runbook-policy.md): shared authoring rules.
- [Model organization](ops/runbooks/organize-downloaded-model-pairs.md): one case, not the basis of every runbook.
