# Interactive command preparation and workspace functions.
source "$RUNBOOK_OPS_ROOT/shell/session-metadata.zsh"
source "$RUNBOOK_OPS_ROOT/shell/prompt-input.zsh"

function _ops_workspace_enter() {
  emulate -L zsh
  typeset -g _ops_workspace=$1 _ops_workspace_menu='' _ops_prepared=''
  case "$_ops_workspace" in
    aws) _ops_workspace_menu=aws-menu ;;
    azure) _ops_workspace_menu=az-menu ;;
    salesforce) _ops_workspace_menu=sf-menu ;;
  esac
  typeset -ga _ops_workspace_functions=()
  typeset -gA _ops_workspace_sources=()
  typeset -gA _ops_project_functions=()
  typeset -g _ops_project_root=''
  zmodload zsh/parameter || return 1
  ops-reload || return 1
  preexec_functions+=(_ops_refresh_helpers)
  autoload -Uz add-zle-hook-widget
  add-zle-hook-widget line-init _ops_insert_prepared || return 1
  path=("$RUNBOOK_OPS_ROOT/bin" "${path[@]}")
  _ops_session_prompt
  unset OPS_SESSION_ID
  if _ops_metadata_enter; then
    print -r -- "Workspace: $_ops_workspace | Session: $_ops_session_id"
    [[ -z ${OPS_TMUX_SOCKET-} ]] || _ops_prompt_input_enable "${OPS_TMUX_SOCKET:h}/prompt"
  else
    _ops_metadata_leave
    print -r -- "Workspace: $_ops_workspace"
    print -u2 'Session metadata unavailable. Share selected output manually.'
  fi
  print -r -- "Prepare a command with ${_ops_workspace_menu:-a workspace helper}. Shared helpers refresh automatically before commands."
}

function _ops_workspace_leave() {
  [[ -n "${_ops_workspace-}" ]] || return 0
  local name
  _ops_prune_project_functions
  for name in "${_ops_workspace_functions[@]}" "${(@k)_ops_project_functions}"; do
    unfunction -- "$name"
  done
  _ops_workspace_functions=()
  _ops_sync_menu_alias
  # After ops-leave the picker can no longer reconnect to this shell.
  if [[ -n ${_ops_prompt_socket-} ]]; then
    command tmux -S "${_ops_prompt_socket:h}/socket" set-option destroy-unattached on
  fi
  _ops_prompt_input_disable
  if [[ ${_ops_restore_eof-} == 1 ]]; then
    unsetopt ignoreeof
    unset _ops_restore_eof
  fi
  add-zle-hook-widget -d line-init _ops_insert_prepared 2>/dev/null || true
  _ops_metadata_leave
  preexec_functions=("${(@)preexec_functions:#_ops_refresh_helpers}")
  unset _ops_workspace _ops_workspace_menu _ops_prepared _ops_workspace_functions _ops_workspace_sources
  unset _ops_project_root _ops_project_functions
}

function _ops_insert_prepared() {
  [[ -n "${_ops_prepared-}" ]] || return 0
  if [[ -z "$BUFFER" ]]; then
    BUFFER=$_ops_prepared
    CURSOR=${#BUFFER}
  fi
  _ops_prepared=''
}

function ops-prepare() {
  emulate -L zsh
  if [[ -z "${_ops_workspace-}" || ! -o zle || ! -t 0 || -z "${1-}" ]]; then
    print -u2 'Usage in an interactive ops workspace: ops-prepare COMMAND [ARG ...]'
    return 2
  fi
  _ops_prepared="${(j: :)${(@qqqq)@}}"
}

function _ops_pick() {
  local prompt=$1 choices=$2
  shift 2
  if [[ -z "$choices" ]]; then
    print -u2 -r -- "No choices available for ${prompt% > }."
    return 1
  fi
  if (( ! $+commands[fzf] )); then
    print -u2 'The selection menu requires fzf on PATH.'
    return 127
  fi
  print -r -- "$choices" |
    FZF_DEFAULT_OPTS= FZF_DEFAULT_OPTS_FILE= command fzf --sync --height=12 \
      --layout=reverse --no-sort --no-multi --no-mouse --prompt="$prompt" "$@"
}

function _ops_sync_menu_alias() {
  local shortcut=$_ops_workspace_menu entrypoint="ops-$_ops_workspace-menu"
  [[ -n "$shortcut" ]] || return 0
  if (( ${_ops_workspace_functions[(Ie)$entrypoint]} )); then
    alias -- "$shortcut=$entrypoint"
  elif [[ "${aliases[$shortcut]-}" == "$entrypoint" ]]; then
    unalias -- "$shortcut"
  fi
}

function _ops_refresh_helpers() {
  # The editor may have been idle while another process edited a helper.
  # Keep later hooks running even if the new definitions fail validation.
  if [[ $2 != ops-reload ]] && ! ops-reload --if-changed; then
    # preexec diagnostics reach the pane before ops-exec starts capturing.
    if [[ -n ${_ops_exec_id-} ]]; then
      typeset -g _ops_exec_reload_failed=1
    fi
  fi
}

function ops-reload() {
  emulate -L zsh
  [[ -n "${_ops_workspace-}" ]] || { print -u2 'No active ops workspace.'; return 1; }
  _ops_load_helpers "$RUNBOOK_OPS_ROOT/workspaces/$_ops_workspace/functions" "$_ops_workspace" "${1-}"
}

# A function removed or redefined in the shell no longer belongs to the loader.
function _ops_prune_project_functions() {
  emulate -L zsh
  local name
  for name in "${(@k)_ops_project_functions}"; do
    if (( ! ${+functions[$name]} )) || [[ ${functions[$name]} != "${_ops_project_functions[$name]}" ]]; then
      unset "_ops_project_functions[$name]"
    fi
  done
}

function ops-load() {
  emulate -L zsh
  [[ -n "${_ops_workspace-}" ]] || { print -u2 'No active ops workspace.'; return 1; }
  if (( $# > 1 )) || [[ ${1-.} == (''|-*) && $1 != --clear ]]; then
    print -u2 'Usage: ops-load [PROJECT_DIRECTORY | --clear]'
    return 2
  fi
  _ops_prune_project_functions
  if [[ ${1-} == --clear ]]; then
    _ops_prepared=''
    (( ! ${#_ops_project_functions} )) || unfunction -- "${(@k)_ops_project_functions}"
    _ops_project_functions=()
    _ops_project_root=''
  elif (( $# )); then
    _ops_prepared=''
    local root=${1:P}
    if [[ ! -d $1 || -L $root/ops || -L $root/ops/functions ]]; then
      print -u2 -r -- "Expected a project directory with a non-symlink ops/functions: $1"
      return 1
    fi
    _ops_load_helpers "$root/ops/functions" project || return 1
    _ops_project_root=$root
  fi
  if [[ -n $_ops_project_root ]]; then
    local -a names=("${(@ok)_ops_project_functions}")
    print -r -- "Project: $_ops_project_root"
    print -r -- "Available: ${(j:, :)names:-none}"
  else
    print 'No project helpers loaded.'
  fi
}

# Project code is read only on an explicit load. Only workspace helpers
# participate in the preexec content cache and menu alias.
function _ops_load_helpers() {
  emulate -L zsh
  setopt extendedglob
  unsetopt aliases
  local directory=$1 scope=$2 mode=${3-}
  local file name body
  local -a previous candidates
  local -A replacements sources
  local -i changed=0 project=0
  [[ -d "$directory" ]] || { print -u2 -r -- "Missing functions directory: $directory"; return 1; }
  if [[ $scope == project ]]; then
    project=1
    previous=("${(@k)_ops_project_functions}")
    candidates=("$directory"/ops-*(N))
    if (( ! ${#candidates} )); then
      print -u2 -r -- "No project helpers found in $directory"
      return 1
    fi
  else
    previous=("${_ops_workspace_functions[@]}")
    candidates=("$directory"/ops-*(N.))
  fi

  # Compare contents without running a subprocess or relying on mtime resolution.
  for file in "${candidates[@]}"; do
    name=${file:t}
    if [[ "$name" != ops-${scope}-[a-z0-9-]## || -L $file || ! -f $file ]]; then
      print -u2 -r -- "Expected a regular ops-$scope-<action> file: $file"
      return 1
    fi
    # The command hash can miss executables installed since the shell started.
    if (( (${+functions[$name]} && ! ${previous[(Ie)$name]}) ||
          (project && (${+aliases[$name]} || ${+galiases[$name]})) )) ||
       { (( project )) && builtin whence -p -- "$name" >/dev/null; }; then
      print -u2 -r -- "Helper name already in use: $name"
      return 1
    fi
    sources[$name]=$(<"$file") || return 1
    if [[ $mode == --if-changed && ( ${+_ops_workspace_sources[$name]} == 0 ||
          ${_ops_workspace_sources[$name]} != "${sources[$name]}" ) ]]; then
      changed=1
    fi
  done
  if [[ $mode == --if-changed ]]; then
    (( changed || ${#sources} != ${#_ops_workspace_sources} )) || return 0
  else
    _ops_prepared=''
  fi

  # Parse the saved contents in a fresh shell. An editor may already have
  # changed the file again. Never publish a different version from the cache.
  for name in "${(@ok)sources}"; do
    body=$(/bin/zsh -f -c '
      zmodload zsh/parameter || exit 1
      functions[$1]=$(<&0)
      # zsh can report success on a syntax error without defining the function.
      (( ${+functions[$1]} )) || exit 1
      print -r -- "${functions[$1]}"
    ' ops-reload "$name" <<< "${sources[$name]}") || {
      print -u2 -r -- "Keeping previous functions; failed to load $directory/$name"
      return 1
    }
    replacements[$name]=$body
  done
  for name in "${previous[@]}"; do
    unfunction -- "$name"
  done
  if (( project )); then
    _ops_project_functions=()
  fi
  for name in "${(@k)replacements}"; do
    functions[$name]=${replacements[$name]}
    if (( project )); then
      _ops_project_functions[$name]=${functions[$name]}
    fi
  done
  (( project )) && return 0
  _ops_workspace_functions=("${(@ok)replacements}")
  _ops_workspace_sources=("${(@kv)sources}")
  _ops_sync_menu_alias
  if (( ${#_ops_workspace_functions} )); then
    print -r -- "Available: ${(j:, :)_ops_workspace_functions}"
  else
    print 'No workspace functions.'
  fi
}
