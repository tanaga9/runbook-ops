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
  zmodload zsh/parameter || return 1
  ops-reload || return 1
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
  print -r -- "Prepare a command with ${_ops_workspace_menu:-a workspace helper}; use ops-reload to reload functions."
}

function _ops_workspace_leave() {
  [[ -n "${_ops_workspace-}" ]] || return 0
  local name
  for name in "${_ops_workspace_functions[@]}"; do
    unfunction -- "$name"
  done
  _ops_workspace_functions=()
  _ops_sync_menu_alias
  _ops_prompt_input_disable
  add-zle-hook-widget -d line-init _ops_insert_prepared 2>/dev/null || true
  _ops_metadata_leave
  unset _ops_workspace _ops_workspace_menu _ops_prepared _ops_workspace_functions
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

function ops-reload() {
  emulate -L zsh
  setopt extendedglob
  unsetopt aliases
  [[ -n "${_ops_workspace-}" ]] || { print -u2 'No active ops workspace.'; return 1; }
  _ops_prepared=''
  local directory="$RUNBOOK_OPS_ROOT/workspaces/$_ops_workspace/functions"
  local file name body
  local -A replacements
  [[ -d "$directory" ]] || { print -u2 "Workspace functions directory is missing: $directory"; return 1; }

  # Load every candidate in a fresh shell. Publish only after all bodies parse.
  for file in "$directory"/ops-*(N.); do
    name=${file:t}
    if [[ "$name" != ops-${_ops_workspace}-[a-z0-9-]## ||
          ( ${+functions[$name]} == 1 && "${_ops_workspace_functions[(Ie)$name]}" == 0 ) ]]; then
      print -u2 -r -- "Cannot load workspace function: $name"
      return 1
    fi
    body=$(/bin/zsh -f -c '
      zmodload zsh/parameter || exit 1
      autoload -Uz -- "$1" && autoload +X -Uz -- "$2" || exit 1
      print -r -- "${functions[$2]}"
    ' ops-reload "$file" "$name") || { print -u2 -r -- "Keeping previous functions; failed to load $file"; return 1; }
    replacements[$name]=$body
  done
  for name in "${_ops_workspace_functions[@]}"; do
    unfunction -- "$name"
  done
  for name in "${(@k)replacements}"; do
    functions[$name]=${replacements[$name]}
  done
  _ops_workspace_functions=("${(@ok)replacements}")
  _ops_sync_menu_alias
  if (( ${#_ops_workspace_functions} )); then
    print -r -- "Available: ${(j:, :)_ops_workspace_functions}"
  else
    print 'No workspace functions.'
  fi
}
