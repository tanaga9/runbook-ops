# Receive command text in the top-level editor without sending terminal keys.
function _ops_prompt_input_enable() {
  zmodload zsh/net/socket || return 0
  typeset -g _ops_prompt_socket=$1 _ops_prompt_listener=''
  add-zle-hook-widget line-init _ops_prompt_input_open &&
    add-zle-hook-widget line-finish _ops_prompt_input_close || _ops_prompt_input_disable
}

function _ops_prompt_input_disable() {
  [[ -n ${_ops_prompt_socket-} ]] || return 0
  _ops_prompt_input_close
  add-zle-hook-widget -d line-init _ops_prompt_input_open
  add-zle-hook-widget -d line-finish _ops_prompt_input_close
  unset _ops_prompt_socket _ops_prompt_listener
}

function _ops_prompt_input_open() {
  [[ $CONTEXT == start && -z $_ops_prompt_listener ]] || return 0
  local REPLY
  zsocket -l "$_ops_prompt_socket" 2>/dev/null || return 0
  _ops_prompt_listener=$REPLY
  zle -F -w "$_ops_prompt_listener" _ops_prompt_input_receive || _ops_prompt_input_close
}

function _ops_prompt_input_close() {
  [[ -n ${_ops_prompt_listener-} ]] || return 0
  zle -F "$_ops_prompt_listener"
  exec {_ops_prompt_listener}>&-
  _ops_prompt_listener=''
  command rm -f -- "$_ops_prompt_socket"
}

function _ops_prompt_input_receive() {
  emulate -L zsh
  setopt localtraps
  trap '' PIPE
  local REPLY client chunk text='' result=invalid
  local -i received=0 count read_status empty=0
  local -F deadline=$(( EPOCHREALTIME + 0.2 ))
  [[ $# == 1 ]] && zsocket -at "$1" || return 0
  client=$REPLY
  while (( received <= 4096 && EPOCHREALTIME < deadline )); do
    sysread -i "$client" -s "$((4097 - received))" -t 0.1 -c count chunk
    read_status=$?
    if (( read_status == 5 )); then
      if [[ $CONTEXT == start && $KEYMAP == (main|emacs|viins|vicmd) && -z $BUFFER ]]; then
        empty=1
      fi
      if [[ $text == $'\n' ]]; then
        # tmux's Ctrl+D query is distinct from printable ops-input requests.
        if (( empty )); then result=detach; else result=forward; fi
      elif [[ $text == $'idle\n' ]]; then
        # The picker can check for pending work without reading the command line.
        result=busy
        if (( empty && PENDING == 0 && KEYS_QUEUED_COUNT == 0 && ${#jobstates} == 0 )); then
          result=idle
        fi
      elif [[ -n $text && $text != *[[:cntrl:]]* ]]; then
        result=busy
        # A key such as Enter may have arrived while the socket was being read.
        if (( empty && PENDING == 0 && KEYS_QUEUED_COUNT == 0 )); then
          BUFFER=$text
          CURSOR=${#BUFFER}
          zle -R
          result=inserted
        fi
      fi
      break
    fi
    (( read_status == 0 )) || break
    text+=$chunk
    (( received += count ))
  done
  syswrite -o "$client" "$result" 2>/dev/null || true
  exec {client}>&-
}

zle -N _ops_prompt_input_receive
