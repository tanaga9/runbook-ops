#!/bin/zsh

# Open a workspace from Finder, a terminal, or a headless agent.
detached=0
if [[ ${1-} == --detach ]]; then
  detached=1
  shift
fi
workspace=''
workspace_title=''
if [[ ${1-} == (aws|azure|salesforce|local) ]]; then
  workspace=$1
  shift
fi
if (( $# == 2 )) && [[ $1 == --title && -n $2 && $2 != *[[:cntrl:]]* ]]; then
  workspace_title=$2
  shift 2
fi
if (( $# )) || [[ -n $workspace_title && -z $workspace && $detached == 0 ]]; then
  print -u2 'Usage: ops.command [--detach] [aws|azure|salesforce|local] [--title "Task description"]'
  exit 2
fi
if (( ! detached )) && [[ ! -t 0 || ! -t 1 ]]; then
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
launcher="$OPS_LAUNCH_ROOT/shell/ops_launcher.py"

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
    if [[ -d "$socket_dir" ]]; then
      rm -f -- "$socket_dir/prompt"
      rmdir -- "$socket_dir"
    fi
  ' EXIT
  trap 'exit 129' HUP
  trap 'exit 143' TERM
  # A new zsh needs its own history stack, prompt hooks and session identity.
  unset TMUX TMUX_PANE OPS_RUNBOOK_ACTIVE OPS_SESSION_ID
  # Use the launcher's registry even if the interactive .zshrc changes XDG paths.
  export OPS_SESSION_REGISTRY=${OPS_SESSION_REGISTRY:-${XDG_STATE_HOME:-$HOME/.local/state}/runbook-ops/sessions}
  export OPS_TMUX_SOCKET="$socket_path" OPS_LAUNCH_WORKSPACE="$1" OPS_LAUNCH_DETACHED=$detached
  export OPS_LAUNCH_TITLE=$workspace_title
  export ZDOTDIR="$OPS_LAUNCH_ROOT/shell/startup"
  # The server owns the shared shell. Closing any one client only detaches it.
  local cleanup="/bin/rm -f $socket_path $socket_dir/prompt && /bin/rmdir $socket_dir"
  tmux -S "$socket_path" -f "$OPS_LAUNCH_ROOT/shell/tmux.conf" \
    new-session -d -s ops -c "$OPS_LAUNCH_ROOT" -x 120 -y 36 /bin/zsh -i \; \
    set-option -s exit-empty off \; \
    set-hook -g session-closed "run-shell \"$cleanup\" ; kill-server" || return 1
  if (( detached )); then
    python3 -B "$launcher" --wait "$socket_path" || return 1
  fi
  trap - EXIT
  if (( ! detached )); then
    exec tmux -S "$socket_path" attach-session -E -t '=ops'
  fi
)

if (( detached )); then
  launch_workspace "${workspace:-local}"
  exit $?
fi

while true; do
  if [[ -z "$workspace" ]]; then
    if (( ! $+commands[fzf] )); then
      print -u2 'The workspace menu requires fzf on PATH.'
      exit 127
    fi
    selection=$({
      printf 'New   %s\n' Local AWS Azure Salesforce
      python3 -B "$launcher" --list
    } |
      FZF_DEFAULT_OPTS= FZF_DEFAULT_OPTS_FILE= fzf --sync --height=12 --layout=reverse --no-sort --no-multi --no-mouse \
        --info=hidden --prompt='Workspace > ' --header='↑/↓ Move  Enter Select  Ctrl+X End detached session  Esc Exit' \
        --print-query --expect=ctrl-x --bind='ctrl-d:abort')
    picker_status=$?
    case "$picker_status" in
      0)
        picker_query=${selection%%$'\n'*}
        selection=${selection#*$'\n'}
        picker_key=${selection%%$'\n'*}
        selection=${selection#*$'\n'}
        # A pasted session ID can arrive before fzf finishes filtering its rows.
        if [[ $picker_query =~ '^session\.[a-zA-Z0-9]{12}$' && ${selection##* } != "$picker_query" ]]; then
          print -u2 'The selected row does not match the session ID. Please select it again.'
          continue
        fi
        if [[ $picker_key == ctrl-x ]]; then
          if [[ $selection == 'Join  '* ]]; then
            python3 -B "$launcher" --end "${selection##* }"
          fi
          continue
        fi
        if [[ $selection == 'Join  '* ]]; then
          python3 -B "$launcher" --join "${selection##* }" || print -u2 'Could not join workspace. Refreshing the list.'
          continue
        fi
        workspace=${selection##* }
        workspace=${(L)workspace}
        ;;
      1|130) exit 0 ;;
      *) exit "$picker_status" ;;
    esac
  fi
  launch_workspace "$workspace" || exit $?
  workspace=''
  workspace_title=''
done
