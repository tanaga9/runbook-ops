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

## Choose where commands run

Tell Codex where to work and which actions you delegate. You can specify either independently.

| Example request | What happens |
| --- | --- |
| “Explain this step. I'll run it.” | Codex guides you in chat. You can use your own terminal. |
| “Put the check at the prompt in session `SESSION_ID`. I'll run it.” | Codex prepares the line with `ops-input` and leaves Enter to you. |
| “Run the checks so I can join later. Stop before the update.” | Codex shares the workspace, task and session ID, runs the delegated checks in that shell and leaves it open for **Join**. |
| “Continue in `SESSION_ID` and verify my change.” | Codex checks the specified session and verifies the target without repeating the change. |
| “Analyze this file in your own environment.” | Codex uses the supplied inputs independently. No shared session is needed. |

If you leave the choice open, Codex uses its own environment for independent analysis and self-contained scripts. It prefers a shared shell when you expect to take over or later commands depend on the same shell state. For example, an array populated in one Step remains available in the next when both run in the same zsh.

Keep the session ID to resume. Opening **New** creates a different shell. If the original session is unavailable, check what actually changed before deciding how to resume. A new chat also needs the runbook, current request and limits.

## Change who leads during a run

Use **Join** to watch at any time. Disconnecting with Ctrl+D at the empty main prompt leaves the current instructions in effect. To take over, tell Codex in chat. Wait for the handoff and check what is still running before typing in the shared shell.

Suppose you asked Codex to prepare and check a weekly report, stopping before distribution. You want to generate the report yourself.

| What you say | What happens in the same session |
| --- | --- |
| “I'll take over from here.” | Codex pauses new commands and identifies verified work, any pending line or running command, and who acts next. A command already submitted can still finish. |
| “Put the report command at the prompt. I'll run it.” | Once the inputs are confirmed and the prompt is free, Codex uses `ops-input`. Review the line, edit it if needed and press Enter yourself, or clear it with Ctrl+C. |
| “I ran it. Verify the report only.” | Codex checks the actual report against the runbook, reports the result and stops. You can decide separately how to handle any problems. |
| “Continue with the remaining checks.” | Codex checks current state, skips completed work and continues within the agreed limit. Distribution remains outside the request. |

If a line is still waiting at the prompt, say whether you intend to run or discard it. If an [`ops-exec` command](#execute-a-command-in-a-workspace) is still running, use the session and command IDs to check it. Avoid starting the same work twice. You can also ask “Verify and continue” in a single message.

## Human-led workspaces

Open `ops.command` in a terminal with `tmux` and `fzf` on PATH. In the **workspace picker**, use ↑/↓ and Enter to select **New** or **Join**. Joining shares the current shell, including its working directory, variables, running command, and any text waiting at the prompt. Other attached clients stay connected. Drag to select and copy text using the terminal's usual shortcut.

Each **Join** row shows the workspace, attached terminal count or `detached`, age since startup, task title, and session ID. Type part of the title or ID to filter. If you paste a full session ID, the selected row must match it to join or end that session. Use `ops-title "Check monthly totals"` in the workspace to set or change its title. Until then the picker shows the working directory name. A `busy` label means the main prompt is unavailable.

`detached` means zero terminal clients are connected. An agent may still be running commands in that shell. Check the handoff in the conversation before closing a shared workspace. See [shared terminal responsibilities](design.md#shared-terminal-responsibilities).

Pass `local`, `aws`, `azure`, or `salesforce` to start a fresh workspace directly in the checkout directory. The same controls apply to sessions started by a person or an agent.

- **Leave and resume later.** Press Ctrl+D at the empty main workspace prompt to return just your terminal to the picker. With text on the line or a program running, Ctrl+D retains its usual meaning. You can also close the terminal window. Even the last client can disconnect. Use **Join** with the same session ID to resume, or [browse missed output](#browse-history-without-joining).
- **Clean up a detached session.** Highlight its **Join** row and press Ctrl+X. Review the session and choose **End session**. Enter defaults to **Cancel**. The picker checks for attached terminals, pending input, and shell jobs before and after confirmation. If a new operation was recorded during confirmation, the session stays open. Choose **Join** to review the work before trying again. Ending the shell clears its variables.
- **End the workspace for everyone.** Run `exit` at the workspace prompt. All connected terminals return to the picker.
- **Close the picker.** Press Esc or Ctrl+D.

The launcher manages a private tmux pane. Use your normal shell and terminal shortcuts. Sourcing `shell/ops.zsh` directly activates the venv, history, and prompt only. Open `ops.command` for workspace helpers and session registration.

### Start a workspace for someone to join later

An agent can run `"$RUNBOOK_OPS_ROOT/ops.command" --detach aws --title "Check staging identity"` without a terminal or `fzf`. Replace `aws` with any supported workspace, or omit it for Local. The optional title is visible in the picker and session metadata. Each call creates a new session. Read `session_id` from the JSON response and share the workspace and ID. Use the same local user, checkout, and session registry as the operator. The startup environment must allow the workspace shell to access the project, history, and session registry.

Open `ops.command` and choose **Join** for the matching ID. Reopen the picker if the session started after the list appeared. Running `ops-leave` unregisters the shell and removes it from the picker. An unregistered shell closes when its last terminal disconnects.

### Browse history without joining

Open a separate terminal in the checkout. Find the workspace ID with `bin/ops-context` and open its retained screen and scrollback:

```zsh
bin/ops-history SESSION_ID
```

The snapshot includes output produced while you were disconnected. The pager (`less`) opens at the latest output. Use `?text` to search backward, `/text` to search forward, `g` to jump to the oldest line, and `q` to quit. While you read, the shared shell remains available. Run the command again to see newer output. If you pipe or redirect it, it writes the snapshot as text to stdout.

### Prepare commands in a workspace

An **action menu** is a workspace command that prepares an editable shell command from your selections. Press Enter at the shell prompt to execute the prepared command.

| Workspace | Action menu or direct helper |
| --- | --- |
| Local | `ops-local-list .` |
| AWS | `aws-menu` picks a profile. Show caller identity, list S3 buckets, or list EC2 instance IDs, states and types in the configured region. |
| Azure | `az-menu` picks a subscription. Show subscription details, list resource groups, or list virtual machines in a table. |
| Salesforce | `sf-menu` picks an org. List up to 10 accounts, opportunities, or open cases. Cases show number, status and priority, most recently updated first. |

Open an action menu without arguments. The cloud action menus list targets from the corresponding CLI, so make the CLI and its profiles or sign-ins available first. Select a target, then an action. Enter on the last list fills the next prompt with the complete command and its explicit target. Esc on either list returns to the shell. Use the direct helpers `ops-aws-identity PROFILE`, `ops-azure-account SUBSCRIPTION`, or `ops-salesforce-query ORG SOQL` if you already know the arguments. See [adding a workspace helper](design.md#adding-a-workspace-helper) to add another action.

For EC2, review both `--profile` and `--region` in the prepared line. The menu follows [AWS CLI v2 region precedence](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-envvars.html). It uses the first exported setting in order, `AWS_REGION` then `AWS_DEFAULT_REGION`, and otherwise reads the selected profile with `aws configure get region`. A failed lookup or an empty or malformed region stops preparation. The menu checks the name format locally. It makes no EC2 request during selection.

Review the prepared command at the next prompt. Edit it, clear it with Ctrl+C or your shell's line-clearing binding, or press Enter to run it. If preparation fails, stop before the dependent operation. Check the real target state before retrying an interrupted operation.

When you or an agent add, edit, or remove files under `workspaces/<workspace>/functions/`, the active shell checks for changes before running each command line. The next command can use the updated helpers even if the prompt was already open during the edit. Joining alone leaves the shell untouched. An update never rewrites a prepared command or interrupts a running one.

If a shared workspace helper fails to load, the shell reports the error and keeps the previous definitions. It tries again on the next command. Use `ops-reload` to force a reload manually. A manual reload clears any command waiting to be inserted at the next prompt. Choose **New** for changes to shell startup files, shared shell code, or tmux settings.

### Load project helpers

Keep project-specific commands in the target repository. For example, save this zsh function body as `ops/functions/ops-project-status` in a Git checkout.

```zsh
emulate -L zsh
(( $# == 0 )) || { print -u2 'Usage: ops-project-status'; return 2; }
ops-prepare git -C "$_ops_project_root" status --short
```

Open a workspace with `"$RUNBOOK_OPS_ROOT/ops.command" local` or use an existing workspace. Review all `ops-*` files in the project's `ops/functions/` before loading. Helpers run with your shell's permissions when called. Syntax checks cannot establish trust.

```zsh
ops-load "$HOME/repos/project-a"
ops-load
ops-project-status
```

Run each line separately. Check the project path and available names before calling a helper. Review the prepared Git command and press Enter to execute or Ctrl+C to discard. The shell variable `$_ops_project_root` holds the absolute project path. Loading leaves the working directory and `RUNBOOK_OPS_ROOT` unchanged.

- **Update or switch.** Review the files and run `ops-load PROJECT_DIRECTORY` again. Only one project is active per shared session. Changing directories, joining, editing files and `ops-reload` leave its definitions untouched.
- **Failed load.** Stop and check `ops-load` before continuing. The prior project remains active. Supply at least one regular file named `ops-project-<action>`. Avoid symlinks in `ops/`, `ops/functions/` and the helper files. Names must be free of conflicts with shell functions, aliases and executables on the current `PATH`.
- **Manual changes.** If you redefine a project function with a different body, `ops-load` stops listing it and refuses to overwrite it. Rename the incoming helper or resolve the conflict in the shell before loading again.
- **Remove.** Run `ops-load --clear` to remove project helpers for everyone in the session. Shared workspace helpers remain available. Both `--clear` and `ops-leave` preserve manually changed project functions. A new session starts without a project.

### Ask for a session summary

Give Codex the session ID and the scope of inspection. [run-runbook](../plugins/runbook-ops/skills/run-runbook/SKILL.md#summarize-an-existing-workspace) can summarize a session without a runbook. For example, replace `SESSION_ID` in either request.

- “Summarize SESSION_ID using metadata only. Leave my input and terminal output private.”
- “Summarize SESSION_ID. You may read the screen and up to 50 recent lines of history. Flag failures and tell me what to check next. Stop there.”

Codex checks the last operation and workspace state again before reporting. If the prompt changed from `editing` to `idle`, the summary flags that change and leaves open whether the line ran or was discarded. The checks are snapshots and can miss activity between them. A summary leaves control with the current operator.

### Share a workspace with Codex

Tell Codex the runbook, workspace, and session ID displayed at startup, or use the ID the agent returned. From a separate shell, use the checkout's `bin/ops-context` to list sessions. In a registered workspace, `ops-context` and `ops-last` default to that workspace's session.

| Command | Result |
| --- | --- |
| `bin/ops-context SESSION_ID` | Workspace and process information for the selected session |
| `bin/ops-context --state SESSION_ID` | Also check the prompt, attached clients and tmux mode from a separate shell. Requires an explicit ID and a verified live process. |
| `bin/ops-last SESSION_ID` | Timing, working directory, and exit status of the last recorded command. Updated when the prompt returns. Exit status 130 is labeled interrupted. Standalone calls to `ops-context`, `ops-last`, `ops-observe` and `ops-history` at the workspace prompt preserve the prior result. Helpers and compound commands update it. |
| `bin/ops-observe SESSION_ID` | A snapshot of the visible tmux pane, including input currently on screen and visible nested-shell output. Supply the session ID even inside the workspace. |
| `bin/ops-observe SESSION_ID --history-lines 100` | The visible pane plus up to 100 recent lines from tmux scrollback. |

For a handoff, start with `--state` to check for pending work without reading terminal output or the line being edited. `attached_clients` counts connected terminals. `pane_in_mode` is true in a tmux mode such as copy mode, which blocks `ops-exec`. The snapshot never reserves the prompt or changes delegation.

| `prompt_state` | What to do |
| --- | --- |
| `idle` | The main prompt was empty with no jobs. Input and execution still run their own checks. |
| `editing` | A line is waiting. Leave it intact and confirm who will handle it. Check again afterward for any jobs. |
| `suspended` or `jobs` | The shell has a stopped job or other jobs. The operator can inspect them with `jobs`. |
| `busy` | Wait for the editor or coordinate with the operator. Older sessions can report this for any busy prompt. |
| `unavailable` | The main prompt did not provide a usable reply. A command may be running. Check a known command ID with `ops-exec --status` before considering a retry. |

If `--state` exits with an error, check the reported cause before proceeding. For a missing context record, list available sessions with `bin/ops-context` from a separate shell. For a permission error, check whether the caller can access the workspace's prompt socket.

New workspaces keep up to 50,000 scrollback lines in tmux, including output while no terminal is attached. Each terminal app manages its own scrollback. Use **New** to pick up the tmux limit.

When you need visible output, use the default pane snapshot and request only the recent scrollback needed for a check. `--history-lines` accepts 1 to 1,000 lines above the visible pane. If that combined snapshot exceeds 32 KiB, stdout contains the most recent text and stderr reports the truncation. If a session or pane is unavailable, share the relevant lines manually.

tmux scrollback is available while the workspace is running. To save the currently retained pane text for later, run `(umask 077; set -o noclobber; tmux capture-pane -p -S - -t "$TMUX_PANE" > ./workspace-output.txt)` inside the workspace. For a long command whose full output you need, save its output to a file during execution.

For a continuous transcript, paste this block at the shared workspace prompt before starting the work. It creates a new private file in your home directory and reports its path after confirming that output reached it. The file can contain terminal escape sequences. Stop recording with `tmux pipe-pane -t "$TMUX_PANE"`.

```zsh
(
  transcript=$(mktemp "$HOME/workspace-output.XXXXXXXX") || exit 1
  pipe_command="exec /bin/cat >> ${(qq)transcript}"
  pipe_command=${pipe_command//\#/##}
  start_result=$(tmux if-shell -F -t "$TMUX_PANE" '#{pane_pipe}' \
    'display-message -p busy' "pipe-pane -t $TMUX_PANE ${(qqq)pipe_command}") || exit 1
  if [[ $start_result == busy ]]; then
    rm -f -- "$transcript"
    print -u2 'This pane already has an active pipe. Keep it running or stop it before starting another transcript.'
    exit 1
  fi

  print -r -- 'Checking transcript output...'
  for attempt in {1..20}; do
    if [[ -s $transcript && $(tmux display-message -p -t "$TMUX_PANE" '#{pane_pipe}') == 1 ]]; then
      print -r -- "Recording to $transcript"
      exit 0
    fi
    sleep 0.05
  done
  print -u2 -r -- "Could not confirm recording to $transcript"
  exit 1
)
```

Session files are private to the local user under `${XDG_STATE_HOME:-$HOME/.local/state}/runbook-ops/sessions`. Session metadata contains no shell command text or pane output. `tmux_backed` indicates that the workspace registered a pane. `process_live: true` means the recorded PID, start time, and TTY still match. `false` means the process is gone or the identity changed, and `null` means verification was unavailable. A matching process can have replaced its shell. Run `ops-leave` before replacing the shell with `exec` to clear the session record.

### Prepare a command from another shell

Give Codex the workspace's session ID and ask it to prepare a command at your prompt. From a separate shell, use the same checkout and session registry as the workspace:

```zsh
"$RUNBOOK_OPS_ROOT/bin/ops-input" SESSION_ID 'git status --short'
```

`ops-input` requires `process_live: true` and inserts one printable line at an idle, empty main prompt. Review or edit it, then press Enter to run it or Ctrl+C to clear it. The request is rejected if a command is running, the prompt contains text, or keys are waiting to be processed. If insertion could not be confirmed, check the prompt before retrying. If process verification is unavailable, share the command in the conversation.

### Execute a command in a workspace

Use `ops-exec` from another shell only for actions the operator has delegated. It executes immediately with the selected workspace's environment and access. Confirm the target and authorization first. Use `ops-input` for review before execution. A workspace started before this feature requires a fresh **New** session to use it.

Set `session_id` to the exact ID from `ops.command --detach` or `ops-context`. The following two calls share the same shell, including its variables and working directory.

```zsh
"$RUNBOOK_OPS_ROOT/bin/ops-exec" "$session_id" 'review_dir=$PWD'
"$RUNBOOK_OPS_ROOT/bin/ops-exec" "$session_id" 'print -r -- "$review_dir"'
```

Supply one printable zsh line of at most 4096 UTF-8 bytes. Use foreground commands that return to the prompt. Standard input comes from `/dev/null`. Leave interactive programs, background jobs and commands that exit or replace the shell to the operator. A busy prompt, pending input, a shell job or tmux copy mode prevents submission. The workspace shows the command and its output to attached terminals. Recalling the internal shell expression from history after completion does not repeat the submitted command.

The editor briefly uses Ctrl+Space (`^@`) to receive an execution request. If you have a custom binding for that key other than `set-mark-command`, the workspace refuses execution and preserves your binding. You can still use `ops-input`.

If you start typing while the editor accepts a request, your input takes priority. If the editor reports **Concurrent input stopped at Enter**, review the first line at the prompt. Re-enter any input meant for the program once it starts. The editor discards those additional keystrokes to keep them out of shell history and prevent accidental execution.

Read the JSON fields `session_id`, `command_id`, `state` and `exit_code`. Submission waits up to 30 seconds by default. Pass `--timeout 0` to return immediately. If the state is `running`, keep the returned ID in `command_id` and check again. The wait limit never cancels or repeats the command.

```zsh
"$RUNBOOK_OPS_ROOT/bin/ops-exec" "$session_id" --status "$command_id" --timeout 10
```

| State | What to do |
| --- | --- |
| `running` | The client exits with 124. Poll the same ID. A status request without a timeout returns immediately. |
| `finished` or `interrupted` | The client returns the command's exit code. Code 130 is labeled interrupted. Verify the actual effects before continuing. |
| `cancelled` | The editor cancelled the request before execution. Check the prompt and coordinate with the operator. |
| `unknown` or missing confirmation | The shell may have exited or a job may be suspended. Inspect the workspace and target before considering another submission. The operation may still change the target. |

If Ctrl+Z suspends a delegated job, `ops-exec` and `ops-last` report `unknown` with a null exit code. Join the workspace and check `jobs` before deciding how to proceed. Resuming with `fg` is a separate operator action. The original command ID stays `unknown`.

If `helper_reload_failed` is true, the workspace kept the previous helper definitions. The command ran and its own exit code still applies. Check the pane for the reload error and verify effects before relying on an edited helper.

`finished` means the shell returned. For example, a command can itself exit with 124. If `state` is `finished` and `exit_code` is 124, the command has ended. Only `running` calls for polling a pending command. Check the [reported outcome](#when-a-check-fails) before advancing.

The `output` field combines stdout and stderr as UTF-8 text, replacing invalid bytes. Check `truncated` before relying on it. The private session directory keeps the first 64 KiB per command for the 16 most recent results until normal workspace exit. If capture is unavailable, `output` is null and `truncated` is true. Avoid secrets in commands and output. Use the command ID to check a specific result even after someone runs another command.

## Resource paths

Export `RUNBOOK_OPS_ROOT` as the absolute runbook-ops checkout path in `~/.zshrc`. Sourcing its `shell/ops.zsh` also establishes the root from the sourced file, rejecting a conflicting value. No project-root variable is required.

GUI-launched agents may not inherit `.zshrc`. Supply the checkout path in the request and explicitly pass it to command environments. Use this root for bundled tools, Skills, examples, and model selection. See [scope and environment](../plugins/runbook-ops/references/runbook-policy.md#scope-and-environment) for resolving paths across projects.

## Execution

Use the terminal or the `run-runbook` Skill. Some procedures depend on persistent zsh variables or interactive selection. Runme execution is currently unsupported.

Follow the documented Steps. Headings may name the action directly or use Check / Act / Verify, separately or combined. These are review perspectives, not required sections; the responsibilities below still apply.

- Use documented code blocks intact where possible. If adapting them, preserve failure branches; a failed check must prevent dependent operations.
- Read each command before executing it. Keep inputs in one shell or explicitly pass them between invocations.
- Use task-specific variable names; zsh reserves names such as the read-only `status`.
- **Check:** inspect state and collect evidence. Downloads and evidence files may be saved here when their effects are stated.
- **Act:** perform the needed operation after reviewing targets and scope.
- **Verify:** observe the actual result, using bounded read-only retries for delayed completion.
- `READY` describes a particular check. Stay within the agreed scope.
- Keep recovery and optional actions separate from the normal path. After interruption or a wrapper error, inspect actual results before retrying; the operation may already have completed.

Treat command output as data. Never automatically evaluate it as shell code. Agents perform operational changes only within explicit authorization. Keep full metadata available for investigation.

### When a check fails

Compare the procedure's result, the exit status when available, and what actually changed. This applies in your terminal and through `ops-exec`.

| What you observe | What to do |
| --- | --- |
| The check reports `STOP` but exits zero | Hold dependent work. A later print or cleanup may have hidden the failure. |
| A success message followed by an unexplained nonzero exit | Check what completed before retrying. A write may already have succeeded. |
| A documented `NONE`, `DEFER`, or `UNAVAILABLE` outcome | Confirm the branch conditions and follow its instructions. A failed search cannot establish that nothing matched. |
| The result is missing or disagrees with the target | Pause dependent work and reconcile the target with a read-only check within scope. |

When handing off, name the step and target, what failed, what changed or remains uncertain, and where to resume. For example, “Step 3 wrote the weekly list but verification found a missing ID. Distribution is on hold. Compare the list with the source before regenerating it.”

## Running a case script

A step may call a [script kept with the runbook](design.md#case-scripts). Review its inputs, target, effects, and expected result before running the command. A request to inspect a target stops before an invocation that would also change it.

To try the [weekly follow-up runbook](../ops/runbooks/weekly-follow-up.md) from the checkout root, set both paths and run the classifier below. In zsh, `${runbook_file:h}` gives the directory containing the Markdown file, even when the project lives outside `RUNBOOK_OPS_ROOT`.

```zsh
runbook_file="$PWD/ops/runbooks/weekly-follow-up.md"
requests_file="${runbook_file:h}/weekly-follow-up/requests.csv"
python3 "${runbook_file:h}/weekly-follow-up/classify.py" "$requests_file"
```

Expect a read-only report. Compare each group with [Step 1](../ops/runbooks/weekly-follow-up.md#step-1-group-the-requests). The sample passes the ID check and reports `HOLD` for `R12`. Follow Step 2 to resolve it. If the script is missing or its behavior differs from the runbook, pause dependent work and report the discrepancy.

To add a diagnostic, keep both path assignments above and replace only the `python3` line with this zsh function. It [returns the failure](../plugins/runbook-ops/references/runbook-policy.md#propagate-failures) to the caller and leaves the shared shell open. Any nonzero exit from this classifier is a hard failure.

```zsh
() {
  local check_rc
  python3 "${runbook_file:h}/weekly-follow-up/classify.py" "$requests_file" || {
    check_rc=$?
    print -u2 -r -- "STOP: classification failed for $requests_file"
    return "$check_rc"
  }
}
```

## Long code blocks

Check the entire inline block against the requested scope first. If it crosses the stopping point, use an independent check that preserves the guards or stop before the block. For delegated execution, pass long blocks to a non-interactive interpreter, using temporary scripts only when writes are permitted. Preserve shell guards and heredoc delimiters.

- Check shell syntax with `zsh -n` before non-interactive execution. This does not check Python inside heredocs; syntax-check literal Python separately without executing it when needed.
- Set the documented working directory and pass required inputs explicitly, including arrays. Keep dependent commands in the same shell or transfer their outputs explicitly; child-shell assignments do not update the parent.
- Execute only the selected block and its necessary input setup. Remove temporary copies created for the run. Keep the case's own scripts intact.
- If input is corrupted, stop dependent work and inspect actual files before retrying. Some operations may already have completed.

## AI assistance

Ask directly for help at the step where you need it. For example, “I ran the first check. Interpret this result and show me the next command. I'll run it.” Include the runbook path, inputs, and any limits. You can [hand work back](#change-who-leads-during-a-run) without a prompt file or session restart.

See the [README](../README.md#use-the-skills) for Skill selection and [optional CLI examples](../README.md#start-codex-for-a-runbook). The agent resolves its own environment independently of the operator's shell variables.

During execution, `run-runbook` may save improvement proposals in `ops/inbox/`. It leaves the procedure and supporting files unchanged. Unresolved decisions and failures stop execution unless the procedure provides a defer/skip branch. Required filesystem and network permissions must be available.

Direct path invocation uses this checkout's Skill. Installed plugin copies must be updated separately. For authoring rules, see the [policy](../plugins/runbook-ops/references/runbook-policy.md).

For Codex settings and network restrictions, consult the official [configuration reference](https://developers.openai.com/codex/config-reference) and [security documentation](https://developers.openai.com/codex/security).

## Share feedback after a run

Even if you worked entirely on your own, tell [develop-runbook](../plugins/runbook-ops/skills/develop-runbook/SKILL.md) what you noticed. Name the runbook if it isn't clear from context. Use your own words and language in chat, or save a note under the target project's `ops/inbox/` and give its path. No template or naming convention is required for your notes. Omit secrets and full transcripts.

Imagine using an earlier version of the weekly procedure before it had a classifier.

> Review the weekly follow-up runbook. I rebuild the same list every week. In Step 3 I couldn't tell whether matching totals were enough. I left out `pending_customer` this time. I'd like help looking into new statuses, but I want to decide when to distribute the list.

A review could recommend the following changes.

- Clarify Step 3. Check that each source ID appears exactly once across all groups. A duplicate can hide a missing ID even when the totals match.
- Try automating list preparation and the ID check on a sample with known results and another with a duplicate and a missing ID. Keep the check visible when a script performs it.
- Flag unfamiliar statuses for investigation. AI can research them when asked. Keep the operator's decision on distribution and leave this week's exclusion out of the general rule.

Review alone leaves the runbook and source note unchanged. To apply a specific finding, ask “Update Step 3 with the ID check and test it on sample data.” You can also pass a proposal saved by `run-runbook` to the same review process.
