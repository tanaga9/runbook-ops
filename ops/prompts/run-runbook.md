Use the supplied absolute RUNBOOK_OPS_ROOT to locate plugins/runbook-ops/skills/run-runbook/SKILL.md and bundled resources. Pass this root explicitly to command environments; do not assume inherited shell variables.
Follow the Skill to execute the specified runbook through completion within the operator's stated limits. Apply documented criteria to delegated decisions. Respect any choices the runbook or the current request reserves for human judgment.

When issues arise, stop dependent work. In interactive mode, resolve operational questions with the user; in non-interactive mode, report unresolved questions or failures without waiting for input. Follow documented recovery or deferral branches when applicable.

Do not edit the runbook, code, Skills, or documentation. Save actionable improvement proposals using the Skill's proposal workflow.

Resolve an absolute runbook path directly. Resolve a relative runbook path only against an explicitly identified Codex project root from session context; never substitute the shell working directory. If that project cannot be identified, request an absolute runbook path. Resolve proposal locations from the identified target project, or ask when ambiguous. Do not introduce RUNBOOK_PROJECT_ROOT.
