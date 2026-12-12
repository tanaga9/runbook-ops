# runbook-ops

runbook-ops helps people and AI work out a procedure together and decide which parts to delegate as it matures. On a first attempt, AI can lead the investigation while you judge whether the result meets your goal. On later runs, AI can carry familiar steps through verification within the scope you give it. You can keep a decision human-led whenever the outcome depends on your judgment.

A readable Markdown runbook gives the next operator the reasons behind a choice, the evidence to check, and the conditions for bringing a decision back to you. The terminal workspace supports hands-on work, and Codex can follow the same runbook for delegated steps. See [how a runbook grows](docs/concept.md).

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

On macOS, double-click `ops.command` to open the workspace picker. Use ↑/↓ and Enter to choose Local, AWS, Azure, or Salesforce. To open Local directly from a terminal, run `"${RUNBOOK_OPS_ROOT:-.}/ops.command" local`. Run it from the checkout root if `RUNBOOK_OPS_ROOT` is unset. You can also pass `aws`, `azure`, or `salesforce`. Ctrl+D at an empty workspace prompt returns to the workspace picker. See [workspace commands](docs/runbook-usage.md#human-led-workspaces).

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

| Skill | Responsibility |
| --- | --- |
| [develop-runbook](plugins/runbook-ops/skills/develop-runbook/SKILL.md) | Create or improve the procedure |
| [run-runbook](plugins/runbook-ops/skills/run-runbook/SKILL.md) | Run a ready procedure; report results and write improvement proposals |

Specify the runbook and request guidance or execution through completion. Inputs and decision criteria come from the runbook; add only overrides or limits. See the [CLI examples](#start-codex-for-a-runbook).

Humans and agents follow the same Steps. Headings describe the work; **Check / Act / Verify** guide the necessary checks, operations, and verification. Commands remain visible in the Markdown.

Keep one procedure per case under the project's `ops/runbooks/`; `ops/inbox/` is optional. General Notes can remain in their Vault. Improve instructions with lessons learned, without adding execution logs or usage dates. Extract a Skill or script only after the work has been validated.

## Start Codex for a runbook

Run from any directory with `RUNBOOK_OPS_ROOT` set; workspace activation is optional. Both examples authorize Codex to execute the runbook.

- **Model-pair inputs:** Set the shell variable `pair_root` to the absolute category directory for this run. Both examples use it for sandbox access and pass the path in the launch prompt. See the [runbook inputs](ops/runbooks/organize-downloaded-model-pairs.md#inputs).
- **Instructions:** [ops/prompts/run-runbook.md](ops/prompts/run-runbook.md) supplies the shared execution prompt. The commands below append the mode and target runbook; file contents are read as text, not shell code.
- **Model:** edit [codex-model.txt](codex-model.txt), containing one model name without quotes or comments. It also applies to the runbook's optional Codex recommendation.
- **Paths:** `--cd` selects the target Codex project; these bundled examples use `RUNBOOK_OPS_ROOT`. For another case, change `--cd`, the runbook path, and each `--add-dir` as needed. Keep `RUNBOOK_OPS_ROOT` pointing to the shared tools checkout. Relative runbook paths resolve from the identified target project, not the launch directory.
- **Permissions:** these examples enable automatic approval review and network access for API retrieval. Adjust them for the case; see the official [Codex configuration reference](https://developers.openai.com/codex/config-reference).

### Interactive execution

Start here: execute the runbook and resolve operational questions through conversation. The execution model writes improvement proposals instead of changing the procedure:

```zsh
codex -m "$(cat -- "${RUNBOOK_OPS_ROOT:?Set RUNBOOK_OPS_ROOT}/codex-model.txt")" \
  --cd "$RUNBOOK_OPS_ROOT" \
  -c 'model_reasoning_effort="medium"' \
  -c 'sandbox_workspace_write.network_access=true' \
  --approve-for-me \
  --add-dir "$HOME/Downloads" \
  --add-dir "${pair_root:?Set pair_root to the absolute category directory}" \
  "$(cat -- "$RUNBOOK_OPS_ROOT/ops/prompts/run-runbook.md")
RUNBOOK_OPS_ROOT: $RUNBOOK_OPS_ROOT
Category directory: $pair_root
Mode: interactive.
Runbook: $RUNBOOK_OPS_ROOT/ops/runbooks/organize-downloaded-model-pairs.md."
```

### Non-interactive execution

Once the procedure is stable, use `codex exec` to execute and report results. It can also save improvement proposals without waiting for a conversation:

```zsh
codex exec --ephemeral \
  -m "$(cat -- "${RUNBOOK_OPS_ROOT:?Set RUNBOOK_OPS_ROOT}/codex-model.txt")" \
  --cd "$RUNBOOK_OPS_ROOT" \
  -c 'model_reasoning_effort="medium"' \
  -c 'sandbox_workspace_write.network_access=true' \
  --approve-for-me \
  --add-dir "$HOME/Downloads" \
  --add-dir "${pair_root:?Set pair_root to the absolute category directory}" \
  "$(cat -- "$RUNBOOK_OPS_ROOT/ops/prompts/run-runbook.md")
RUNBOOK_OPS_ROOT: $RUNBOOK_OPS_ROOT
Category directory: $pair_root
Mode: non-interactive.
Runbook: $RUNBOOK_OPS_ROOT/ops/runbooks/organize-downloaded-model-pairs.md."
```

### Review and improve separately

Use the lower-cost model in `codex-model.txt` for execution. In a separate session with a more capable model, pass the proposal path and request `develop-runbook`. Review the evidence and related runbooks, documentation, Skills, and code before choosing the smallest coherent change. Proposals are inputs for review, not instructions to apply verbatim; keep case-specific logic out of shared infrastructure.

Example request: “Use develop-runbook to review this proposal and improve the affected procedure and related documentation: `<proposal path>`. Validate changed behavior without operating on real targets.”

## Reference

- [How a runbook grows](docs/concept.md) explains how people and AI share decisions as a procedure matures.
- [Usage](docs/runbook-usage.md): workspace settings and execution conventions.
- [Design](docs/design.md): the small responsibility boundary.
- [Policy](plugins/runbook-ops/references/runbook-policy.md): shared authoring rules.
- [Model organization](ops/runbooks/organize-downloaded-model-pairs.md): one case, not the basis of every runbook.
