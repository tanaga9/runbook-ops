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

Open `ops.command` in a terminal with `tmux` and `fzf` on PATH. Use ↑/↓ and Enter to choose a workspace, or pass the workspace name as the first argument to enter it directly. Workspace selection loads helpers. Supply an explicit profile, subscription, or org for cloud commands.

Each workspace runs in a child zsh. At an empty prompt, Ctrl+D (or the `exit` command) ends that workspace and returns to the menu. Esc or Ctrl+D at the menu exits the launcher. A new selection starts a fresh shell and session in the checkout directory.

`ops.command` attaches the child shell to a private tmux pane and closes the pane when the shell exits. To enter runbook mode in an existing zsh without tmux, source `shell/ops.zsh` directly as shown above.

| Workspace | Menu or direct helper |
| --- | --- |
| Local | `ops-local-list .` |
| AWS | `aws-menu` picks a profile and prepares a caller identity check or an S3 bucket listing. |
| Azure | `az-menu` picks a subscription and prepares a details query or a resource group listing. |
| Salesforce | `sf-menu` picks an org and prepares a query for up to 10 accounts or opportunities. |

Run a menu command without arguments. The short menu aliases take precedence over same-named commands in the workspace's child zsh. Select the target and then the action. Enter on the last menu puts the complete command in the prompt, with the target shown in the command line. Esc on either list returns to the shell. The direct AWS, Azure, and Salesforce helpers remain available when you already know the arguments.

Review the prepared command at the next prompt. Edit it, clear it with Ctrl+C or your shell's line-clearing binding, or press Enter to run it. If preparation fails, stop before the dependent operation. Check the real target state before retrying an interrupted operation. Run `ops-reload` after reviewing changes to the current workspace's functions. A failed load keeps the current functions. Reload clears any command still waiting to be inserted into the prompt.

For assisted execution, tell Codex the runbook, workspace, and the session ID displayed at startup. From a separate shell use the checkout's `bin/ops-context` to list sessions and `bin/ops-last SESSION_ID` to read the last recorded command result. In the workspace, the reference commands default to its own session. Each result is written when the prompt returns and contains timing, working directory, and exit status. A recorded status of 130 is labeled interrupted. If session setup fails, keep using the workspace and share relevant output manually.

To share the current screen of a tmux-backed workspace, tell Codex the session ID and ask it to run `bin/ops-observe SESSION_ID`. The snapshot includes everything currently visible in that pane, including any typed input or nested shell. It does not include scrollback. For a workspace opened directly, share the relevant lines manually.

Session files are private to the local user under `${XDG_STATE_HOME:-$HOME/.local/state}/runbook-ops/sessions`. Session metadata contains no shell command text or pane output. `tmux_backed` indicates that the workspace registered a pane. `process_live: true` means the recorded PID, start time, and TTY still match. `false` means the process is gone or the identity changed, and `null` means verification was unavailable. A matching process can have replaced its shell. Run `ops-leave` before replacing the shell with `exec` to clear the session record.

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

For agent execution, extract long blocks verbatim into temporary scripts using file tools, rather than pasting them into an interactive terminal. Preserve the whole block, including shell guards and heredoc delimiters.

- Check shell syntax with `zsh -n` before non-interactive execution. This does not check Python inside heredocs; syntax-check literal Python separately without executing it when needed.
- Set the documented working directory and pass required inputs explicitly, including arrays. Keep dependent commands in the same shell or transfer their outputs explicitly; child-shell assignments do not update the parent.
- Execute only the selected block and its necessary input setup, not the entire runbook. Remove temporary scripts afterward.
- If input is corrupted, stop dependent work and inspect actual files before retrying. Some operations may already have completed.

## AI assistance

See the [README](../README.md#use-the-skills) for Skill selection and CLI examples. Inputs and decision criteria come from the runbook; supply only overrides or narrower limits. The agent resolves its own environment rather than inheriting the operator's shell variables.

Execution uses `run-runbook` and may save improvement proposals in `ops/inbox/`; it does not edit the procedure or supporting files. A separate `develop-runbook` session reviews proposals and implements warranted changes. Unresolved decisions and failures stop execution unless the procedure provides a defer/skip branch. Required filesystem and network permissions must be available.

Direct path invocation uses this checkout's Skill. Installed plugin copies must be updated separately. For authoring rules, see the [policy](../plugins/runbook-ops/references/runbook-policy.md).

For Codex settings and network restrictions, consult the official [configuration reference](https://developers.openai.com/codex/config-reference) and [security documentation](https://developers.openai.com/codex/security).
