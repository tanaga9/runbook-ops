# Design

| Location | Responsibility |
| --- | --- |
| `codex-model.txt` | Shared model name read by Codex invocation commands |
| `ops.command` | macOS launcher for an interactive workspace |
| `shell/` | Interactive workspace, command preparation and reload, and session metadata |
| `workspaces/` | Shell function bodies for the selected workspace |
| `bin/` | Session context, the last command result, pane snapshots, and prompt input |
| `plugins/runbook-ops/` | Skills and policy for writing and following readable procedures |
| `ops/prompts/` | Launch instructions, independent of individual runbook procedures |
| `ops/inbox/` | Optional task briefs and execution improvement proposals for review |
| `ops/runbooks/` | Case-specific goals, inputs, choices, operations, and verification |
| `src/` | Small, domain-independent utilities; no case decisions or workflow execution |
| `tests/` | Automated tests for `src/` utilities only |
| `.venv/`, `.state/` | Untracked runtime and history |

The three Skills serve different purposes. `explore-runbook` tests an uncertain assumption with the operator. `develop-runbook` turns supported findings into a readable procedure and reviews delegation. `run-runbook` guides or executes a ready procedure, reports results, and records improvement proposals. A separate authoring session reviews those proposals before editing.

Launch prompts express the operator's intent and select a Skill. The shell provides optional workspace support. Model selection belongs to Codex invocation. `RUNBOOK_OPS_ROOT` identifies the shared checkout independently of the target project and shell working directory.

Runbooks own task-specific selection, decisions, operations, and verification. A step records the evidence for a choice and the conditions that call for human judgment. The operator's request determines which of those decisions and actions are delegated on this run. In the human-led workspace, helpers prepare editable commands and the operator executes them. In AI-led execution, the agent follows the same decision criteria and verification steps within the delegated scope. See [how a runbook grows](concept.md).

An action menu is a workspace helper that uses interactive selection to prepare a command. A workspace can expose multiple action menus, and multiple workspaces can call the same menu implementation. Today, each cloud workspace advertises one short alias for its action menu.

Each workspace helper is a zsh function body in a file named after the function, without an extension. The filename begins with `ops-<workspace>-`. A zsh `preexec` hook compares the active workspace's filenames and contents with the last successful load. Changes trigger the same validation as a manual `ops-reload`. The reload command loads every candidate in a clean child shell, then replaces only the active workspace's functions after all candidates load. Helper bodies should have no effects until called. Ordinary shell changes made by calling a helper are outside reload's scope.

For interactive selection from a list, use ↑/↓ to highlight an item and Enter to select it. Use `fzf --no-mouse` for terminal menus and allow cancellation. Leave mouse dragging and copying to the terminal's own text selection. Reserve typed input for values the operator needs to supply directly.

The launcher starts each workspace in a detached session on a private tmux server. An interactive launch attaches the first client immediately. With `--detach`, the launcher waits for the workspace prompt, matches the private socket to the registered pane, and returns session metadata. The picker checks the registered checkout, socket, and pane identity both when listing and when joining. All clients share the same pane. The server keeps a registered workspace alive between connections and cleans up its sockets when the shell exits.

The tmux config keeps the terminal's normal screen buffer and native mouse selection. For Ctrl+D, tmux queries the main zsh editor through its private prompt socket using a blank line. Only tmux knows which client pressed the key, so it detaches that client at an empty prompt and forwards the key during editing or while a program runs. Session metadata and the last completed command's status are recorded separately from pane contents. `ops-observe` reads the visible pane on request from the registered socket.

`ops-input` verifies the registered pane and sends one command line through a private socket in the same directory. The workspace listens while its main zsh editor is active and inserts the text only into an empty buffer. The operator presses Enter to execute it. The picker asks the editor whether the prompt is empty and free of shell jobs before ending a detached session. It locks the session record during the final check and shutdown so `ops-input` cannot insert text between them.

See the [writing policy](../plugins/runbook-ops/references/runbook-policy.md) for procedure rules and [usage](runbook-usage.md) for workspace behavior.

`tests/` excludes shell startup and individual runbooks. Check those separately with syntax checks or temporary fixtures when needed; do not add their tests to the repository.

Validation:

```zsh
python3 -m unittest discover -s tests -v
for file in ops.command shell/*.zsh shell/startup/.zshenv shell/startup/.zshrc bin/ops-* workspaces/*/functions/*; do
  zsh -n "$file" || break
done
```

Document project-specific conventions and runnable examples. Link to official tool documentation for general settings and behavior; repeat only what is necessary to use this project.
