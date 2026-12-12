# Runbook usage

## Workspace

Follow [setup](../README.md#enter-the-workspace). `source "$RUNBOOK_OPS_ROOT/shell/ops.zsh"` enters interactive mode; `ops-leave` restores PATH, Python environment, history options, and prompt hooks. It does not change directories or clear case variables. Non-interactive sourcing does nothing.

| Override (export before entry) | Default |
| --- | --- |
| `OPS_VENV` | Checkout `.venv` |
| `OPS_HISTORY_FILE` | Checkout `.state/runbook-history` for direct sourcing, or `.state/runbook-history-<workspace>` for `ops.command` |

History is separate, not secret: commands and arguments are recorded. Entry can remain in normal history; third-party history plugins may keep their own logs. Avoid switching venvs or starting nested interactive shells while active. Re-entry does not stack modes; leave and re-enter after configuration changes.

The macOS launcher disables Terminal's session save/restore for its dedicated shell to avoid a second history store. Runbook history stays in `.state/` (or `OPS_HISTORY_FILE`); `ops-leave` restores the normal history path.

The bundled Starship profile is used only for this prompt. Existing prompt hooks remain active. Leaving removes the hooks installed by ops. Prompt rendering makes no network requests or file hashes.

## Human-led workspaces

Open `ops.command` in a terminal with `tmux` and `fzf` on PATH. Use ↑/↓ and Enter in the **workspace picker**, or pass `local`, `aws`, `azure`, or `salesforce` to open a workspace directly. In `fzf` menus, drag to select text and copy it using the terminal's usual shortcut. Use Esc to cancel a menu.

Each workspace runs in a child zsh. At an empty prompt, Ctrl+D (or the `exit` command) ends that workspace and returns to the workspace picker. Esc or Ctrl+D in the picker exits the launcher. A new selection starts a fresh shell and session in the checkout directory.

The launcher manages a private tmux pane. Use your normal shell and terminal shortcuts. Sourcing `shell/ops.zsh` directly activates the venv, history, and prompt only. Open `ops.command` for workspace helpers and session registration.

An **action menu** is a workspace command that prepares an editable shell command from your selections. Press Enter at the shell prompt to execute the prepared command.

| Workspace | Action menu or direct helper |
| --- | --- |
| Local | `ops-local-list .` |
| AWS | `aws-menu` picks a profile and prepares a caller identity check or an S3 bucket listing. |
| Azure | `az-menu` picks a subscription and prepares a details query or a resource group listing. |
| Salesforce | `sf-menu` picks an org and prepares a query for up to 10 accounts or opportunities. |

Open an action menu without arguments. The cloud action menus list targets from the corresponding CLI, so make the CLI and its profiles or sign-ins available first. Select a target, then an action. Enter on the last list fills the next prompt with the complete command and its explicit target. Esc on either list returns to the shell. Use the direct helpers `ops-aws-identity PROFILE`, `ops-azure-account SUBSCRIPTION`, or `ops-salesforce-query ORG SOQL` if you already know the arguments.

Review the prepared command at the next prompt. Edit it, clear it with Ctrl+C or your shell's line-clearing binding, or press Enter to run it. If preparation fails, stop before the dependent operation. Check the real target state before retrying an interrupted operation.

After editing functions, run `ops-reload` to reload only the current workspace's helpers in the same shell and session. A failed load keeps the current functions. Reload clears any command waiting to be inserted at the next prompt. To start a fresh session, exit the child shell and choose the workspace again.

### Share a workspace with Codex

Tell Codex the runbook, workspace, and session ID displayed at startup. From a separate shell, use the checkout's `bin/ops-context` to list sessions. In a registered workspace, `ops-context` and `ops-last` default to that workspace's session.

| Command | Result |
| --- | --- |
| `bin/ops-context SESSION_ID` | Workspace and process information for the selected session |
| `bin/ops-last SESSION_ID` | Timing, working directory, and exit status of the last recorded command. Updated when the prompt returns. Exit status 130 is labeled interrupted. |
| `bin/ops-observe SESSION_ID` | A snapshot of the visible tmux pane, including input currently on screen and visible nested-shell output. Supply the session ID even inside the workspace. |

Pane snapshots omit scrollback. If a session or pane is unavailable, share the relevant lines manually.

Session files are private to the local user under `${XDG_STATE_HOME:-$HOME/.local/state}/runbook-ops/sessions`. Session metadata contains no shell command text or pane output. `tmux_backed` indicates that the workspace registered a pane. `process_live: true` means the recorded PID, start time, and TTY still match. `false` means the process is gone or the identity changed, and `null` means verification was unavailable. A matching process can have replaced its shell. Run `ops-leave` before replacing the shell with `exec` to clear the session record.

### Prepare a command from another shell

Give Codex the workspace's session ID and ask it to prepare a command at your prompt. From a separate shell, use the same checkout and session registry as the workspace:

```zsh
"$RUNBOOK_OPS_ROOT/bin/ops-input" SESSION_ID 'git status --short'
```

`ops-input` inserts one printable line at an idle, empty main prompt. Review or edit it, then press Enter to run it or Ctrl+C to clear it. The request is rejected if a command is running, the prompt contains text, or keys are waiting to be processed. If insertion could not be confirmed, check the prompt before retrying. Reopen workspaces that were started before `ops-input` was added.

## Resource paths

Export `RUNBOOK_OPS_ROOT` as the absolute runbook-ops checkout path in `~/.zshrc`. Sourcing its `shell/ops.zsh` also establishes the root from the sourced file, rejecting a conflicting value. No project-root variable is required.

GUI-launched agents may not inherit `.zshrc`; supply the root in their prompt and explicitly pass it to command environments. The README launch examples do this. Use this root for bundled tools, Skills, prompts, and model selection; keep case data paths separate. Relative runbook paths require a reliably identified Codex project, not a guessed working directory. Ask for an absolute path if unavailable, and clarify the proposal destination if the target project is ambiguous.

## Execution

Runme execution is not currently supported. These runbooks assume a persistent interactive zsh session, including shell variables and interactive selection; Runme-specific session setup and block execution have not been adapted or verified. Use the terminal or the `run-runbook` Skill.

Follow the documented Steps. Headings may name the action directly or use Check / Act / Verify, separately or combined. These are review perspectives, not required sections; the responsibilities below still apply.

- Use documented code blocks intact where possible. If adapting them, preserve failure branches; a failed check must prevent dependent operations.
- Read each command before executing it. Keep inputs in one shell or explicitly pass them between invocations.
- Use task-specific variable names; zsh reserves names such as the read-only `status`.
- **Check:** inspect state and collect evidence. Downloads and evidence files may be saved here when their effects are stated.
- **Act:** perform the needed operation after reviewing targets and scope.
- **Verify:** observe the actual result, using bounded read-only retries for delayed completion.
- `READY` describes a particular check; it is not blanket approval. Stop on `STOP`; follow the stated branch on `DEFER` or `UNAVAILABLE`.
- Keep recovery and optional actions separate from the normal path. After interruption or a wrapper error, inspect actual results before retrying; the operation may already have completed.

Use short native commands or visible Python. Helpers print data or reports; do not automatically evaluate their output. Agents perform operational changes only within explicit authorization. Full metadata is for AI investigation, not a checklist humans must read line by line.

## Long code blocks

Check the entire block against the requested scope first. If it crosses the stopping point, use an independent check that preserves the guards or stop before the block. For delegated execution, pass long blocks to a non-interactive interpreter, using temporary scripts only when writes are permitted. Preserve shell guards and heredoc delimiters.

- Check shell syntax with `zsh -n` before non-interactive execution. This does not check Python inside heredocs; syntax-check literal Python separately without executing it when needed.
- Set the documented working directory and pass required inputs explicitly, including arrays. Keep dependent commands in the same shell or transfer their outputs explicitly; child-shell assignments do not update the parent.
- Execute only the selected block and its necessary input setup, not the entire runbook. Remove temporary scripts afterward.
- If input is corrupted, stop dependent work and inspect actual files before retrying. Some operations may already have completed.

## AI assistance

See the [README](../README.md#use-the-skills) for Skill selection and CLI examples. Start `explore-runbook` with a goal or a specific uncertainty. Use `develop-runbook` to turn findings into a procedure or review delegation. For a ready runbook, choose guidance, a stopping point, or execution through completion. Supply the case inputs and any limits. The agent resolves its own environment independently of the operator's shell variables.

Execution uses `run-runbook` and may save improvement proposals in `ops/inbox/`; it does not edit the procedure or supporting files. A separate `develop-runbook` session reviews proposals and implements warranted changes. Unresolved decisions and failures stop execution unless the procedure provides a defer/skip branch. Required filesystem and network permissions must be available.

Direct path invocation uses this checkout's Skill. Installed plugin copies must be updated separately. For authoring rules, see the [policy](../plugins/runbook-ops/references/runbook-policy.md).

For Codex settings and network restrictions, consult the official [configuration reference](https://developers.openai.com/codex/config-reference) and [security documentation](https://developers.openai.com/codex/security).
