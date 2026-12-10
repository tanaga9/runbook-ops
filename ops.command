#!/bin/zsh

# Open an interactive runbook workspace from Finder or a terminal.
if (( $# > 1 )) || [[ -n "${1-}" && "$1" != (aws|azure|salesforce|local) ]]; then
  print -u2 'Usage: ops.command [aws|azure|salesforce|local]'
  exit 2
fi
if [[ ! -t 0 || ! -t 1 ]]; then
  print -u2 'ops.command requires an interactive terminal.'
  exit 2
fi
if (( ! $+commands[tmux] )); then
  print -u2 'ops.command requires tmux on PATH.'
  exit 127
fi
export OPS_LAUNCH_ROOT=${0:A:h}
export OPS_LAUNCH_ZDOTDIR=${ZDOTDIR-}
export OPS_LAUNCH_HAD_ZDOTDIR=${+ZDOTDIR}
cd -- "$OPS_LAUNCH_ROOT" || exit 1

function launch_workspace() (
  local socket_dir socket_path
  # Keep the socket pathname short enough for macOS Unix sockets.
  socket_dir=$(umask 077; mktemp -d /tmp/runbook-ops.XXXXXXXX) || return 1
  socket_path="$socket_dir/socket"
  trap '
    if [[ -S "$socket_path" ]]; then
      tmux -S "$socket_path" kill-server 2>/dev/null
      rm -f -- "$socket_path"
    fi
    rm -f -- "$socket_dir/prompt"
    rmdir -- "$socket_dir"
  ' EXIT
  trap 'exit 129' HUP
  trap 'exit 143' TERM
  unset TMUX TMUX_PANE
  OPS_TMUX_SOCKET="$socket_path" OPS_LAUNCH_WORKSPACE="$1" ZDOTDIR="$OPS_LAUNCH_ROOT/shell/startup" \
    tmux -S "$socket_path" -f "$OPS_LAUNCH_ROOT/shell/tmux.conf" \
    new-session -s ops -c "$OPS_LAUNCH_ROOT" /bin/zsh -i
)

workspace=${1-}
while true; do
  if [[ -z "$workspace" ]]; then
    if (( ! $+commands[fzf] )); then
      print -u2 'The workspace menu requires fzf on PATH.'
      exit 127
    fi
    workspace=$(printf '%s\n' Local AWS Azure Salesforce |
      FZF_DEFAULT_OPTS= FZF_DEFAULT_OPTS_FILE= fzf --sync --height=8 --layout=reverse --no-sort --no-multi --no-mouse \
        --info=hidden --prompt='Workspace > ' --header='↑/↓ Move  Enter Select  Esc Exit' \
        --bind='ctrl-d:abort')
    picker_status=$?
    case "$picker_status" in
      0) workspace=${(L)workspace} ;;
      1|130) exit 0 ;;
      *) exit "$picker_status" ;;
    esac
  fi
  launch_workspace "$workspace" || exit $?
  workspace=''
done
