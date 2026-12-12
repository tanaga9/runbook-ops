# Restore normal startup paths so child shells do not re-enter runbook mode.
if (( OPS_LAUNCH_HAD_ZDOTDIR )); then
  export ZDOTDIR=$OPS_LAUNCH_ZDOTDIR
else
  unset ZDOTDIR
fi
# macOS /etc/zshrc chooses HISTFILE before this file restores ZDOTDIR.
if [[ $HISTFILE == "$OPS_LAUNCH_ROOT/shell/startup/.zsh_history" ]]; then
  HISTFILE="${ZDOTDIR:-$HOME}/.zsh_history"
fi
if (( _ops_launch_had_sessions_disable )); then
  SHELL_SESSIONS_DISABLE=$_ops_launch_sessions_disable
else
  unset SHELL_SESSIONS_DISABLE
fi
unset _ops_launch_had_sessions_disable _ops_launch_sessions_disable
[[ -r "${ZDOTDIR-$HOME}/.zshrc" ]] && source "${ZDOTDIR-$HOME}/.zshrc"
if cd -- "$OPS_LAUNCH_ROOT" && source "$OPS_LAUNCH_ROOT/shell/ops.zsh"; then
  source "$OPS_LAUNCH_ROOT/shell/workspace.zsh"
  _ops_workspace_enter "$OPS_LAUNCH_WORKSPACE" || ops-leave
fi
if [[ -n ${_ops_session_id-} && ! -o ignoreeof ]]; then
  # A Ctrl+D forwarded to a foreground program can outlive that program.
  # Never let a queued EOF close the shared shell as its prompt returns.
  setopt ignoreeof
  _ops_restore_eof=1
elif [[ -z ${_ops_session_id-} && -n ${OPS_TMUX_SOCKET-} ]]; then
  # A shell without registration cannot be rejoined after its last client leaves.
  [[ ${OPS_LAUNCH_DETACHED-} != 1 ]] || exit 1
  command tmux -S "$OPS_TMUX_SOCKET" set-option destroy-unattached on
fi
unset OPS_LAUNCH_ROOT OPS_LAUNCH_ZDOTDIR OPS_LAUNCH_HAD_ZDOTDIR OPS_LAUNCH_WORKSPACE OPS_TMUX_SOCKET OPS_LAUNCH_DETACHED OPS_LAUNCH_TITLE
