# Receive command text at the top-level editor through a private socket.
function _ops_prompt_input_enable() {
  zmodload zsh/net/socket || return 0
  typeset -g _ops_prompt_socket=$1 _ops_prompt_listener=''
  typeset -g _ops_exec_python=$VIRTUAL_ENV/bin/python
  typeset -ga _ops_exec_records=()
  bindkey -N _ops_exec_wait
  bindkey -M _ops_exec_wait -R '^@-\M-^?' _ops_accept_exec
  add-zle-hook-widget line-init _ops_prompt_input_open &&
    add-zle-hook-widget line-finish _ops_prompt_input_close || _ops_prompt_input_disable
}

function _ops_prompt_input_disable() {
  [[ -n ${_ops_prompt_socket-} ]] || return 0
  _ops_prompt_input_close
  add-zle-hook-widget -d line-init _ops_prompt_input_open
  add-zle-hook-widget -d line-finish _ops_prompt_input_close
  bindkey -D _ops_exec_wait
  unset _ops_prompt_socket _ops_prompt_listener _ops_exec_records _ops_exec_python
}

function _ops_prompt_input_open() {
  [[ $CONTEXT == start && -z $_ops_prompt_listener ]] || return 0
  local REPLY
  zsocket -l "$_ops_prompt_socket" 2>/dev/null || return 0
  _ops_prompt_listener=$REPLY
  zle -F -w "$_ops_prompt_listener" _ops_prompt_input_receive || _ops_prompt_input_close
  # Publish only when the next prompt can accept a follow-up command.
  if [[ -n ${_ops_exec_id-} ]]; then
    _ops_finish_exec "$_ops_exec_id" "${_ops_exec_status:-unknown}"
  fi
}

function _ops_prompt_input_close() {
  [[ -z ${_ops_exec_pending-} ]] || _ops_finish_exec "$_ops_exec_pending" cancelled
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
  # Allow 38 framing bytes for "exec " + 32 hex digits + newline.
  while (( received <= 4134 && EPOCHREALTIME < deadline )); do
    sysread -i "$client" -s "$((4135 - received))" -t 0.1 -c count chunk
    read_status=$?
    if (( read_status == 5 )); then
      if [[ $CONTEXT == start && $KEYMAP == (main|emacs|viins|vicmd) && -z $BUFFER && -z ${_ops_exec_pending-} ]]; then
        empty=1
      fi
      if [[ $text == $'\n' ]]; then
        # tmux's Ctrl+D query is distinct from printable ops-input requests.
        if (( empty )); then result=detach; else result=forward; fi
      elif [[ $text == $'idle\n' ]]; then
        # Only "idle" permits shutdown. Give ops-context a reason for a busy
        # prompt without exposing input or job text.
        result=busy
        if [[ -n $BUFFER ]]; then
          result=editing
        elif [[ -n ${(M)jobstates:#suspended:*} ]]; then
          result=suspended
        elif (( ${#jobstates} )); then
          result=jobs
        elif (( empty && PENDING == 0 && KEYS_QUEUED_COUNT == 0 )); then
          result=idle
        fi
      elif [[ $text == 'exec '*$'\n'* ]]; then
        local id=${${text%%$'\n'*}#exec } line=${text#*$'\n'}
        if [[ ${#id} == 32 && $id != *[^0-9a-f]* && $line == *[^[:space:]]* && $line != *[[:cntrl:]]* ]]; then
          result=busy
          if (( empty && PENDING == 0 && KEYS_QUEUED_COUNT == 0 && ${#jobstates} == 0 )); then
            if _ops_queue_exec "$id" "$line"; then
              result=accepted
            elif (( $? != 2 )); then
              result=invalid
            fi
          fi
        fi
      elif [[ $received -le 4096 && -n $text && $text != *[[:cntrl:]]* ]]; then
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

function _ops_queue_exec() {
  local record="$_ops_session_dir/exec.$1" reply binding
  setopt localoptions noclobber
  [[ $TMUX_PANE == %<-> ]] || return 1
  binding=$(bindkey -M "$KEYMAP" '^@') || return 1
  [[ $binding == ('"^@" undefined-key'|'"^@" set-mark-command') ]] || return 1
  (( PENDING == 0 && KEYS_QUEUED_COUNT == 0 )) || return 2
  print -rn -- running > "$record" || return 1
  typeset -g _ops_exec_pending=$1 _ops_exec_line=$2 _ops_exec_map=$KEYMAP _ops_exec_binding=${binding##* }
  # ZLE's file handler cannot complete a line until the editor reads a key.
  # The current key lookup still uses the original map. The temporary map
  # holds subsequent keystrokes until the wake byte has been consumed.
  # Check copy mode on the server before dispatching the key.
  if ! bindkey -M "$KEYMAP" '^@' _ops_accept_exec ||
     ! zle -K _ops_exec_wait ||
     ! reply=$(command tmux -S "${_ops_prompt_socket:h}/socket" if-shell -F -t "$TMUX_PANE" \
         '#{pane_in_mode}' 'display-message -p busy' "send-keys -t $TMUX_PANE -H 00") ||
     [[ -n $reply ]]; then
    # A rejected submission has no caller-visible ID and must not evict
    # a result belonging to an earlier, accepted request.
    _ops_restore_exec_key
    unset _ops_exec_pending _ops_exec_line
    command rm -f -- "$record"
    [[ $reply != busy ]] || return 2
    return 1
  fi
}

function _ops_restore_exec_key() {
  [[ -n ${_ops_exec_map-} ]] || return 0
  bindkey -M "$_ops_exec_map" '^@' "$_ops_exec_binding"
  zle -K "$_ops_exec_map"
  unset _ops_exec_map _ops_exec_binding
}

function _ops_finish_exec() {
  local record="$_ops_session_dir/exec.$1" result=$2
  _ops_restore_exec_key
  [[ -z ${_ops_exec_reload_failed-} ]] || result+=' helper-reload-failed'
  print -rn -- "$result" > "$record.tmp" && command mv -f -- "$record.tmp" "$record"
  unset _ops_exec_reload_failed
  unset _ops_exec_pending _ops_exec_line _ops_exec_id _ops_exec_status _ops_exec_typed
  _ops_exec_records+=("$record")
  if (( ${#_ops_exec_records} > 16 )); then
    command rm -f -- "$_ops_exec_records[1]" "$_ops_exec_records[1].out"
    shift _ops_exec_records
  fi
}

function _ops_accept_exec() {
  [[ -n ${_ops_exec_pending-} ]] || return 0
  # An operator's Enter may start a program that reads the wake byte as
  # stdin. Consume that byte before handing the operator's keys back to ZLE.
  if [[ $KEYS != $'\0' ]]; then
    _ops_exec_typed+=$KEYS
    (( PENDING > 0 )) && return 0
  fi
  _ops_restore_exec_key
  if [[ -n ${_ops_exec_typed-} ]]; then
    # Keys following Enter might be input for a program. Never replay
    # them as shell commands or display them in the terminal.
    local newline=$'\r\n'
    if [[ $_ops_exec_typed == *[$newline]?* ]]; then
      _ops_exec_typed=${_ops_exec_typed%%[$newline]*}
      zle -M 'Concurrent input stopped at Enter. Review the line and re-enter any subsequent input.'
    fi
    [[ -z $_ops_exec_typed ]] || zle -U "$_ops_exec_typed"
    _ops_finish_exec "$_ops_exec_pending" cancelled
    return 0
  fi
  if [[ $CONTEXT != start || -n $BUFFER ]] || (( PENDING || KEYS_QUEUED_COUNT || ${#jobstates} )); then
    _ops_finish_exec "$_ops_exec_pending" cancelled
    return 0
  fi
  typeset -g _ops_exec_id=$_ops_exec_pending
  unset _ops_exec_pending
  # Accept a complete, fixed line. Parse the submitted text exactly once in
  # the top-level shell, including assignments, arrays and directory changes.
  # The fixed expression may be recalled from history after the request ends.
  BUFFER='[[ -n ${_ops_exec_id-} ]] && builtin eval "$_ops_exec_line" </dev/null > >(_ops_capture_exec) 2>&1'
  CURSOR=${#BUFFER}
  zle .accept-line
}
zle -N _ops_accept_exec

function _ops_capture_exec() {
  exec "$_ops_exec_python" -IB "$_ops_session_root/shell/ops_capture.py" "$_ops_session_dir/exec.$_ops_exec_id.out"
}
