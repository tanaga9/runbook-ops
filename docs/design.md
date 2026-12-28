# Design

## Keep the workspace simple

An operator should be able to run, inspect, and resume work in an ordinary terminal even when no agent is present. Keep the shared layer small enough that an operator can explain what a command did and decide what to do next.

- **Start with a concrete need.** Try composing existing commands first. Put guidance about delegation in a Skill and workspace shortcuts in a helper. Extend an existing interface when several workflows need the same behavior. Add a command only when it has a distinct responsibility.
- **Give each fact one owner.** Ask zsh about jobs and pending input, and tmux about panes and clients. Reuse the existing operation and command records for past results. Check live state again at the point of action.
- **Keep judgment visible.** The operator and Skills decide who acts. The shell enforces checks that must hold even if two callers act at once. Keep case-specific decisions with the procedure.
- **Report uncertainty.** When completion cannot be established, return `unknown` and preserve the evidence available for inspection. Leave retries and recovery to an explicit decision after checking actual effects.
- **Limit maintenance costs.** Before adding a dependency, persistent file, or background service, identify what the existing tools cannot do and who will handle failures and cleanup. Look for behavior the change can consolidate or remove. Test the failure that motivated it and the nearest normal case.

## Responsibilities

| Location | Responsibility |
| --- | --- |
| `codex-model.txt` | Shared model name read by Codex invocation commands |
| `ops.command` | macOS launcher for an interactive workspace |
| `shell/` | Interactive workspace, command preparation and reload, and session metadata |
| `workspaces/` | Shell function bodies for the selected workspace |
| `ops/functions/` | Optional helpers owned by the target project, loaded explicitly in a workspace |
| `bin/` | Session context, pane snapshots, command preparation, execution and results |
| `plugins/runbook-ops/` | Skills and policy for writing and following readable procedures |
| `ops/prompts/` | Optional examples of requests for chat or CLI use |
| `ops/inbox/` | Optional task briefs, operator notes, and execution proposals in the target project |
| `ops/runbooks/` | One Markdown entry point per case and optional scripts for stable operations |
| `src/` | Small, domain-independent utilities; no case decisions or workflow execution |
| `tests/` | Regression tests for shared utilities and terminal workspace behavior |
| `.venv/`, `.state/` | Untracked runtime and history |

The three Skills serve different purposes. `explore-runbook` tests an uncertain assumption with the operator. `run-runbook` guides or executes a ready procedure, reports results, and records improvement proposals. In a separate authoring session, `develop-runbook` reviews [operator feedback](runbook-usage.md#share-feedback-after-a-run) from chat or a note alongside any relevant proposals. It reviews delegation and incorporates supported findings when asked to edit.

All three Skills start from the same [shared rules](../plugins/runbook-ops/references/runbook-policy.md#shared-rules) for scope, decisions, and failures. Only `develop-runbook` needs the full policy. The other Skills link to additional guidance where a task calls for it.

## Where instructions belong

An operator can follow the runbook directly or ask an agent for help in their own words. No sample file is required. When changing a rule, update the place that owns it.

| Question | Where to put the answer |
| --- | --- |
| What do I want this time, with which inputs and limits? | The current request. A reusable example may name the Skill, runbook, and typical delegation. |
| How should the agent guide, execute, pause, or hand work back? | The relevant Skill. Shared writing conventions and resource paths live in the [policy](../plugins/runbook-ops/references/runbook-policy.md). |
| What evidence justifies this decision, what changes, and how do we verify or recover? | The case runbook, next to the affected step. |

For example, a request can delegate a single item. The Skill stops at that limit even during recovery. The runbook defines how to identify and verify an item. Changing the matching rule should require no edits to sample requests.

The shell provides optional workspace support. Model selection belongs to Codex invocation. `RUNBOOK_OPS_ROOT` identifies the shared checkout independently of the target project and shell working directory.

## Judgment and repeatable work

Human-led and AI-led describe who leads a particular decision or action. Either can use a script for a predictable part of the work. The runbook explains when to use it, what it can change, how to check the result, and which exceptions need judgment. The script implements the repeatable operation and exposes evidence of success or failure.

For example, an operator can run a check and delegate only the investigation of unmatched records. In another run, an agent can run the same check within the requested scope. Neither the existence of a script nor a successful check authorizes a subsequent change. See [how a runbook grows](concept.md).

## Case scripts

Start with a Markdown file. When a particular operation meets the [extraction criteria](../plugins/runbook-ops/references/runbook-policy.md#when-to-extract-a-script), keep its script with the case. The [weekly follow-up example](../ops/runbooks/weekly-follow-up.md) keeps a single Markdown entry point.

```text
ops/runbooks/
├── weekly-follow-up.md
└── weekly-follow-up/
    ├── classify.py
    ├── requests.csv
    └── tests/test_classify.py
```

In this example, the runbook links to `weekly-follow-up/classify.py` and explains the status rules. The script reads a supplied list, groups the IDs, and flags unfamiliar statuses. It makes no changes to the source and sends nothing. The runbook explains when to hold the list for a decision and how to check for missing or duplicated IDs before distribution.

The directory is optional. Keep existing layouts when they work. Case scripts belong to the project that owns the runbook. Shared utilities in `src/` handle domain-independent mechanics. Workspace helpers prepare commands for review. A script saved temporarily to run an inline block has no role in the next run.

## Shared terminal responsibilities

The operator can choose the execution environment. Otherwise [run-runbook](../plugins/runbook-ops/skills/run-runbook/SKILL.md#choose-the-execution-environment) selects it from the need for a shared view or persistent shell state. An independent script with explicit inputs can run in the agent's own environment. Its commands do not appear in the shared terminal (ops-tmux).

An agent can start a shared shell before anyone connects. The session ID identifies that shell across Steps and handoffs. Its zsh process owns the working directory, variables and history. A second launch creates a separate shell even with the same workspace and title. Within a session, the command ID identifies one `ops-exec` request so another command can run without changing which result the agent checks.

| Signal | What it tells you | What to verify separately |
| --- | --- | --- |
| `Join`, attached count, or `detached` | Which shell is available and how many terminal clients are connected | Whether an agent is still working or expects to use the session |
| `ops-context --state` | Current tmux mode, attached clients and the main editor's response to the picker's idle check | Who may act next and whether a pending action took effect |
| Successful `ops-input` | One editable line reached the prompt | The operator reviews it and presses Enter to execute it |
| Completed `ops-exec` | The specific command returned to the prompt with an exit code and captured output | Whether the runbook's success criteria hold |
| `ops-last` or `ops-observe` | The last recorded command result or the visible pane | Whether the intended change actually happened |

The runbook defines decision criteria and verification steps. The operator's instructions determine who acts next. [Handoffs](../plugins/runbook-ops/skills/run-runbook/SKILL.md#hand-off-work-during-a-run) happen in the conversation. Joining or leaving changes which clients are connected. The terminal preserves shell state across disconnects and tracks individual command results. It does not track runbook progress, schedule steps or assign control.

At a handoff, a prepared line can still be edited or discarded, and a submitted command can still be running. Check the specific command's status when available and verify the current target before deciding what remains to do.

## Workspace helpers

In a human-led workspace, helpers prepare editable commands and the operator executes them. A prepared command can invoke a script. The operator can still review its target and effects before pressing Enter.

An action menu is a workspace helper that uses interactive selection to prepare a command. A workspace can expose multiple action menus, and multiple workspaces can call the same menu implementation. Today, each cloud workspace advertises one short alias for its action menu.

Each helper is a zsh function body in a file named after the function, without an extension. Choose its location by who owns the command.

| Owner | Path | When definitions change |
| --- | --- | --- |
| Shared workspace | `workspaces/<workspace>/functions/ops-<workspace>-<action>` | Before the next command or on `ops-reload` |
| Target project | `ops/functions/ops-project-<action>` | Only on [explicit load](runbook-usage.md#load-project-helpers) with `ops-load PROJECT_DIRECTORY` |

The zsh `preexec` hook compares only the shared files with the last successful load. Project helpers are executable code from another checkout. Keep one reviewed set per session, independent of the working directory. Both paths use the same loader to parse each candidate in a clean child shell and replace the corresponding set only after all candidates pass. Removing definitions cannot undo effects of earlier calls.

The shell keeps the installed project function bodies in memory. Only definitions that still match the recorded zsh bodies belong to the loader. An explicit load checks the current `PATH` for name conflicts, including commands installed after startup.

For interactive selection from a list, use ↑/↓ to highlight an item and Enter to select it. Use `fzf --no-mouse` for terminal menus and allow cancellation. Leave mouse dragging and copying to the terminal's own text selection. Reserve typed input for values the operator needs to supply directly.

### Adding a workspace helper

Start with a command the operator already uses. Identify the fixed arguments, the target that changes, and any lookup that runs during preparation. For an action on a target already selected by a menu, add a label and matching branch to that menu. For an action also used directly, share one helper between the menu and the prompt.

1. Choose the path above and use lowercase letters, digits and hyphens for the action. Write a zsh function body starting with `emulate -L zsh`. See [ops-local-list](../workspaces/local/functions/ops-local-list) for a small example.
2. Check arguments and return nonzero on failure. In a menu, clear `_ops_prepared` before selecting, use `_ops_pick` and propagate cancellation. Keep display labels separate from target identifiers. Use local `pipefail` for lookup pipelines.
3. Pass the executable and each argument separately to `ops-prepare`. The operator reviews the resulting line and presses Enter. Avoid building shell text or evaluating output.
4. Test with a temporary directory and fake CLIs. Check spaces in arguments, invalid targets, empty lists, cancellation and failed lookups. Confirm that only the expected lookups ran and no stale line was prepared.

Run this check from the checkout root. It substitutes a printer for `ops-prepare` and passes a directory followed by a regular file to the helper. It never executes `ls`.

```zsh
zsh -f -c '
  ops-prepare() { print -rl -- "$@"; }
  ops-local-list() { source workspaces/local/functions/ops-local-list; }
  ops-local-list . || exit 1
  ops-local-list README.md
  [[ $? == 2 ]]
'
```

Expect `ls`, `-la`, `--` and the absolute checkout path on separate lines, then a usage error for `README.md`. In a disposable workspace, check that the helper reloads and leaves the line editable. Clear it with Ctrl+C. If the shell reports a reload failure, the previous definitions remain active.

## Session lifecycle

The launcher starts each workspace in a detached session on a private tmux server. An interactive launch attaches the first client immediately. With `--detach`, the launcher waits for the workspace prompt, matches the private socket to the registered pane, and returns session metadata. The picker checks the registered checkout, socket, and pane identity both when listing and when joining. All clients share the same pane. The server keeps a registered workspace alive between connections and cleans up its sockets when the shell exits.

The tmux config keeps the terminal's normal screen buffer and native mouse selection. For Ctrl+D, tmux queries the main zsh editor through its private prompt socket using a blank line. Only tmux knows which client pressed the key, so it detaches that client at an empty prompt and forwards the key during editing or while a program runs. Session metadata and the last completed command's status are recorded separately from pane contents. `ops-observe` reads the visible pane on request from the registered socket and includes bounded scrollback when requested.

`ops-history` captures the retained scrollback and visible pane through the same verified socket. Interactive calls open the snapshot in the caller's terminal without attaching a client or sending input to the workspace.

`ops-input` verifies the registered pane and sends one command line through a private socket in the same directory. The workspace listens while its main zsh editor is active and inserts the text only into an empty buffer. The operator presses Enter to execute it.

The picker checks for an empty prompt and no shell jobs before and after confirmation. A command can finish while the dialog is open and leave the prompt idle again. The picker compares the last operation across that interval and rejects a stale confirmation. It locks the session record during the final check and shutdown to exclude new submissions.

`ops-exec` uses the same lock and pane checks. An execution request carries a random command ID and a single line over the private socket. The editor checks for jobs and pending input, then temporarily binds a dedicated widget. Outside copy mode, tmux sends a single NUL to wake the widget. A temporary keymap holds competing keystrokes until the widget consumes the NUL, so it cannot become input to a program the operator starts. The widget restores the original bindings and checks the editor again before accepting a guarded expression that evaluates the submitted line in the current zsh.

The output relay mirrors combined output to the pane and saves a bounded prefix. The next main prompt publishes the result under the command ID. Waiting for a result holds no workspace lock. See [execution and retention](runbook-usage.md#execute-a-command-in-a-workspace).

See the [writing policy](../plugins/runbook-ops/references/runbook-policy.md) for procedure rules and [usage](runbook-usage.md) for workspace behavior.

## Validation

Use the [testing policy](../plugins/runbook-ops/references/runbook-policy.md#how-much-to-test) to decide what to exercise and what is worth keeping.

- **Early trials and individual workspace macros.** Use temporary fixtures. Exercise shared helper loading with disposable functions.
- **Case regressions.** Keep durable tests in the project that owns the runbook. Follow its conventions or put them beside the case script, as in the [weekly follow-up tests](../ops/runbooks/weekly-follow-up/tests/test_classify.py). Document how to run them there. Keep real exports, credentials, and run history out of fixtures.
- **Shared infrastructure.** Reserve the runbook-ops root `tests/` for shared `src/` utilities, `ops.command`, `shell/`, and `bin/`. Test shared behavior independently of any particular case.

Run case tests separately in their owning project. For the weekly follow-up example, run this from the checkout root.

```zsh
python3 -B -m unittest discover -s ops/runbooks/weekly-follow-up/tests -v
```

Run the shared suite and shell syntax checks from the checkout root. The [workspace tests](../tests/test_ops_workspace.py) use real tmux and fzf clients with a temporary checkout, home, history, and session registry. They require macOS, access to pseudoterminals and `/bin/ps`, and both tools on `PATH`. On other platforms or when either tool is missing, unittest reports the workspace tests as skipped.

```zsh
python3 -m unittest discover -s tests -v
for file in ops.command shell/*.zsh shell/startup/.zshenv shell/startup/.zshrc bin/ops-* workspaces/*/functions/*; do
  zsh -n "$file" || break
done
```

To run just the workspace tests, use `python3 -m unittest discover -s tests -p test_ops_workspace.py -v`.

Document project-specific conventions and runnable examples. Link to official tool documentation for general settings and behavior; repeat only what is necessary to use this project.
