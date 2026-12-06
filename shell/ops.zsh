# Runbook workspace only. No domain loading or operational execution.
if [[ ! -o interactive ]]; then
  return 0
fi
# The sourced file identifies the checkout even when .zshrc was not loaded.
if [[ -n "${RUNBOOK_OPS_ROOT:-}" && "${RUNBOOK_OPS_ROOT:A}" != "${${(%):-%x}:A:h:h}" ]]; then
  print -u2 'STOP: RUNBOOK_OPS_ROOT does not match the sourced checkout.'
  return 1
fi
export RUNBOOK_OPS_ROOT="${${(%):-%x}:A:h:h}"
source "$RUNBOOK_OPS_ROOT/shell/session.zsh"
_ops_session_enter "$RUNBOOK_OPS_ROOT" "${OPS_LAUNCH_WORKSPACE-}"
