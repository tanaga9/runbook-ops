#!/bin/zsh

# Open an interactive runbook workspace from Finder or a terminal.
if (( $# > 1 )) || [[ -n "${1-}" && "$1" != (aws|azure|salesforce|local) ]]; then
  print -u2 'Usage: ops.command [aws|azure|salesforce|local]'
  exit 2
fi
export OPS_LAUNCH_ROOT=${0:A:h}
export OPS_LAUNCH_ZDOTDIR=${ZDOTDIR-}
export OPS_LAUNCH_HAD_ZDOTDIR=${+ZDOTDIR}
cd -- "$OPS_LAUNCH_ROOT" || exit 1

workspace=${1-}
if [[ ! -t 0 ]]; then
  OPS_LAUNCH_WORKSPACE="${workspace:-local}" ZDOTDIR="$OPS_LAUNCH_ROOT/shell/startup" exec /bin/zsh -i
fi

while true; do
  if [[ -z "$workspace" ]]; then
    if (( ! $+commands[fzf] )); then
      print -u2 'The workspace menu requires fzf on PATH.'
      exit 127
    fi
    workspace=$(printf '%s\n' Local AWS Azure Salesforce |
      FZF_DEFAULT_OPTS= FZF_DEFAULT_OPTS_FILE= fzf --sync --height=8 --layout=reverse --no-sort --no-multi \
        --info=hidden --prompt='Workspace > ' --header='↑/↓ Move  Enter Select  Esc Exit' \
        --bind='ctrl-d:abort')
    picker_status=$?
    case "$picker_status" in
      0) workspace=${(L)workspace} ;;
      1|130) exit 0 ;;
      *) exit "$picker_status" ;;
    esac
  fi
  OPS_LAUNCH_WORKSPACE="$workspace" ZDOTDIR="$OPS_LAUNCH_ROOT/shell/startup" /bin/zsh -i
  workspace=''
done
