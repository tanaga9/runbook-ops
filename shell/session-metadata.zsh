# Record local session metadata and the last completed command's status.
function ops-title() {
  emulate -L zsh
  if [[ -z ${_ops_session_dir-} || $# != 1 || -z $1 || $1 == *[[:cntrl:]]* ]]; then
    print -u2 'Usage in a registered workspace: ops-title "Task description"'
    return 2
  fi
  print -rn -- "$1" > "$_ops_session_dir/title.tmp" &&
    command mv -f -- "$_ops_session_dir/title.tmp" "$_ops_session_dir/title"
}

function _ops_metadata_enter() {
  emulate -L zsh
  zmodload zsh/datetime && zmodload zsh/stat && zmodload zsh/system || return 1
  local sessions=${OPS_SESSION_REGISTRY:-${XDG_STATE_HOME:-$HOME/.local/state}/runbook-ops/sessions}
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
  if [[ -n ${OPS_LAUNCH_TITLE-} ]]; then
    ops-title "$OPS_LAUNCH_TITLE" || return 1
  fi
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
  command rm -f -- "$session"/exec.*(N.)
  command rm -f -- "$session"/{context,operation,operation.tmp,pane,title,title.tmp}
  command rmdir -- "$session"
  unset OPS_SESSION_ID OPS_SESSION_REGISTRY _ops_session_dir _ops_session_id _ops_started _ops_started_cwd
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
  # A reader alone preserves the previous result. Record helpers and compound
  # lines even when their first command happens to be a reader.
  if [[ ${command_name:t} == (ops-last|ops-context|ops-observe|ops-history) &&
        $2 != *[$';&|<>()\n`']* ]]; then
    return 0
  fi
  _ops_started=$EPOCHREALTIME
  _ops_started_cwd=$PWD
  if [[ -n ${_ops_exec_id-} ]]; then
    print -r -- "ops-exec [$_ops_exec_id] $_ops_exec_line"
  fi
}

function _ops_command_finished() {
  local command_status=$?
  local outcome=finished session=$_ops_session_dir
  (( command_status == 130 )) && outcome=interrupted
  if [[ -n ${_ops_exec_id-} ]]; then
    # ops-exec starts with no jobs. A suspended job can still change the
    # target after the operator resumes it, regardless of the shell status.
    if [[ -n ${(M)jobstates:#suspended:*} ]]; then
      outcome=unknown
      command_status=''
    fi
    typeset -g _ops_exec_status=${command_status:-unknown}
  fi
  [[ -n "${_ops_started-}" ]] || return 0
  if ! printf '%s\0' "$outcome" "$_ops_started" "$EPOCHREALTIME" "$command_status" "$_ops_started_cwd" > "$session/operation.tmp" ||
     ! command mv -f -- "$session/operation.tmp" "$session/operation"; then
    print -u2 'Could not record ops command result.'
  fi
  _ops_started=''
}
