# Record local session metadata and the last completed command's status.
function _ops_metadata_enter() {
  emulate -L zsh
  zmodload zsh/datetime && zmodload zsh/stat && zmodload zsh/system || return 1
  local sessions="${XDG_STATE_HOME:-$HOME/.local/state}/runbook-ops/sessions"
  local identity
  local -A registry_info
  identity=$(LC_ALL=C /bin/ps -p "$$" -o lstart= -o tty= 2>/dev/null) || identity=''
  (
    umask 077
    command mkdir -p -- "$sessions"
  ) || return 1
  if [[ -L "$sessions" || ! -O "$sessions" ]] || ! zstat -H registry_info -- "$sessions" ||
     (( registry_info[mode] & 8#077 )); then
    print -u2 'The ops session registry must be private to the current user.'
    return 1
  fi
  typeset -g _ops_session_dir
  _ops_session_dir=$(umask 077; command mktemp -d "$sessions/session.XXXXXXXXXXXX") || return 1
  typeset -g _ops_session_id=${_ops_session_dir:t} _ops_started='' _ops_started_cwd=''
  if [[ -n "${OPS_TMUX_SOCKET-}" && -n "${TMUX_PANE-}" ]]; then
    printf '%s\0' "$OPS_TMUX_SOCKET" "$TMUX_PANE" > "$_ops_session_dir/pane" || return 1
  fi
  printf '%s\0' "$RUNBOOK_OPS_ROOT" "$_ops_workspace" "$$" "${TTY:-}" "$identity" > "$_ops_session_dir/context" || return 1
  export OPS_SESSION_ID=$_ops_session_id
  preexec_functions=(_ops_command_started "${preexec_functions[@]}")
  precmd_functions=(_ops_command_finished "${precmd_functions[@]}")
  zshexit_functions+=(_ops_metadata_leave)
}

function _ops_metadata_leave() {
  [[ -n "${_ops_session_dir-}" && "${sysparams[pid]}" == "$$" ]] || return 0
  preexec_functions=("${(@)preexec_functions:#_ops_command_started}")
  precmd_functions=("${(@)precmd_functions:#_ops_command_finished}")
  zshexit_functions=("${(@)zshexit_functions:#_ops_metadata_leave}")
  local session=$_ops_session_dir
  command rm -f -- "$session"/{context,operation,operation.tmp,pane}
  command rmdir -- "$session"
  unset OPS_SESSION_ID _ops_session_dir _ops_session_id _ops_started _ops_started_cwd
}

function _ops_command_started() {
  emulate -L zsh
  local -a words
  words=("${(@z)2}")
  _ops_started=''
  # zsh supplies the alias-expanded command. Allow direct and command-prefixed readers.
  if [[ "${words[1]-}" == command ]]; then
    shift words
    [[ "${words[1]-}" != -- ]] || shift words
  fi
  local command_name=${(Q)words[1]}
  [[ "${command_name:t}" == ops-* ]] && return 0
  _ops_started=$EPOCHREALTIME
  _ops_started_cwd=$PWD
}

function _ops_command_finished() {
  local command_status=$?
  [[ -n "${_ops_started-}" ]] || return 0
  local outcome=finished session=$_ops_session_dir
  (( command_status == 130 )) && outcome=interrupted
  if ! printf '%s\0' "$outcome" "$_ops_started" "$EPOCHREALTIME" "$command_status" "$_ops_started_cwd" > "$session/operation.tmp" ||
     ! command mv -f -- "$session/operation.tmp" "$session/operation"; then
    print -u2 'Could not record ops command result.'
  fi
  _ops_started=''
}
