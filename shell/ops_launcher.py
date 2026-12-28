"""Find registered workspaces for the launcher without reading terminal contents."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from ops_context import (
    SESSION_ID, pane_address, prompt_access, prompt_request, read_operation, read_session,
    session_registry, sessions, tmux, verified_pane,
)


def join_target(directory, session):
    address, pane_id = verified_pane(directory, session)
    current_socket = os.environ.get("TMUX", "").rsplit(",", 2)[0]
    if current_socket and Path(current_socket).resolve() == address.resolve():
        raise ValueError("Already inside this workspace. Join from a separate terminal.")
    return address, pane_id


def summary(session, address, pane_id):
    details = tmux(address, "display-message", "-p", "-t", pane_id,
                   "#{session_attached}\t#{session_created}\t#{b:pane_current_path}")
    clients, created, folder = details.rstrip("\n").split("\t", 2)
    minutes = max(0, int(time.time() - int(created)) // 60)
    age = f"{minutes}m" if minutes < 60 else f"{minutes // 60}h"
    label = session["title"] or folder or session["workspace"]
    label = "".join(c if c.isprintable() else " " for c in label)
    state = f"{clients} attached" if int(clients) else "detached"
    if not address.with_name("prompt").is_socket():
        state += " (busy)"
    return f"{session['workspace']:<10} {state:<10} {age:>4}  {label}  {session['session_id']}"


def list_workspaces():
    for directory, session in sessions():
        if not session["tmux_backed"] or not session["workspace"].isalpha():
            continue
        try:
            address, pane_id = join_target(directory, session)
            print("Join  " + summary(session, address, pane_id))
        except (OSError, ValueError, subprocess.SubprocessError):
            continue


def selected_workspace(session_id):
    if not SESSION_ID.fullmatch(session_id):
        raise ValueError("Invalid session ID.")
    directory = session_registry() / session_id
    session = read_session(directory)
    if session["process_live"] is False:
        raise ValueError("This workspace has ended.")
    address, pane_id = join_target(directory, session)
    return session, address, pane_id


def join_workspace(session_id):
    _, address, pane_id = selected_workspace(session_id)
    os.environ.pop("TMUX", None)
    os.environ.pop("TMUX_PANE", None)
    os.execvp("tmux", ["tmux", "-u", "-S", str(address), "attach-session", "-E", "-t", pane_id])


def require_idle(address):
    if not address.with_name("prompt").is_socket() or prompt_request(address, b"idle\n") != b"idle":
        raise ValueError("Join the workspace to check for running jobs or pending input before exiting.")


def end_workspace(session_id):
    session, address, pane_id = selected_workspace(session_id)
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise ValueError("End a workspace from the interactive picker.")
    if tmux(address, "display-message", "-p", "-t", pane_id, "#{session_attached}").strip() != "0":
        raise ValueError("This workspace still has attached terminals.")
    directory = session_registry() / session_id
    operation = read_operation(directory)
    require_idle(address)
    choice = subprocess.run(
        ["fzf", "--sync", "--height=7", "--layout=reverse", "--no-sort", "--no-multi", "--no-mouse",
         "--disabled", "--info=hidden", "--prompt=End session? ",
         "--header=" + summary(session, address, pane_id) + "\nClosing this shell discards its variables and working state."],
        input="Cancel\nEnd session\n", text=True, stdout=subprocess.PIPE,
        env={**os.environ, "FZF_DEFAULT_OPTS": "", "FZF_DEFAULT_OPTS_FILE": ""},
    )
    if choice.returncode or choice.stdout.strip() != "End session":
        return

    # The operator may have spent time at the confirmation prompt.
    with prompt_access(directory):
        if selected_workspace(session_id) != (session, address, pane_id):
            raise ValueError("The workspace changed. Review it again.")
        require_idle(address)
        if read_operation(directory) != operation:
            raise ValueError("A command completed during confirmation. Review the workspace again.")
        message = tmux(address, "if-shell", "-F", "-t", pane_id, "#{session_attached}",
                       "display-message -p 'A terminal joined the workspace.'", "kill-session -t =ops")
    if message.strip():
        raise ValueError(message.strip())


def wait_for_workspace(address):
    # The shell registers before its first ZLE prompt. Match this launch by
    # private socket, even when other agents start the same workspace.
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline and address.is_socket():
        if address.with_name("prompt").is_socket():
            break
        time.sleep(0.1)
    else:
        raise ValueError("Workspace startup failed. Check the venv, shell startup and session registry.")

    for directory, session in sessions():
        if not session["tmux_backed"]:
            continue
        try:
            registered, _ = pane_address(directory, session)
        except (OSError, ValueError):
            continue
        if registered == address:
            verified_pane(directory, session)
            print(json.dumps(session, indent=2))
            return
    raise ValueError("Workspace registration unavailable. Check XDG_STATE_HOME in your shell startup.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--list", action="store_true")
    action.add_argument("--join", metavar="SESSION_ID")
    action.add_argument("--end", metavar="SESSION_ID")
    action.add_argument("--wait", type=Path, metavar="SOCKET")
    args = parser.parse_args()
    try:
        if args.list:
            list_workspaces()
        elif args.join is not None:
            join_workspace(args.join)
        elif args.end is not None:
            end_workspace(args.end)
        else:
            wait_for_workspace(args.wait)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
