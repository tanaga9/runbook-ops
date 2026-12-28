"""Read ops session state and prepare input in a selected workspace."""

import argparse
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import re
import socket
import stat
import subprocess
import sys


CHECKOUT = Path(__file__).resolve().parents[1]
SESSION_ID = re.compile(r"session\.[A-Za-z0-9]{12}\Z")
OPS_SOCKET = re.compile(r"/tmp/runbook-ops\.[A-Za-z0-9]{8}/socket\Z")
OBSERVE_HISTORY_LINE_LIMIT = 1000
OBSERVE_HISTORY_BYTE_LIMIT = 32 * 1024


def read_fields(path, count):
    fields = path.read_bytes().split(b"\0")
    if len(fields) != count + 1 or fields[-1]:
        raise ValueError(f"Incomplete session record: {path.name}")
    return [os.fsdecode(field) for field in fields[:-1]]


def read_session(directory):
    try:
        info = directory.lstat()
    except FileNotFoundError as error:
        raise ValueError(f"Session {directory.name} was not found. Check the registry and run ops-context.") from error
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError("Session directory is not private to the current user.")
    try:
        checkout, workspace, pid, tty, identity = read_fields(directory / "context", 5)
    except FileNotFoundError as error:
        raise ValueError(
            f"Session {directory.name} has no context record. Check available sessions with ops-context."
        ) from error
    if checkout != str(CHECKOUT) or not pid.isdecimal() or int(pid) < 1:
        raise ValueError("Session does not belong to this checkout or has invalid identity.")
    process_live = None
    if identity.strip():
        try:
            process = subprocess.run(
                ["/bin/ps", "-p", pid, "-o", "lstart=", "-o", "tty="],
                env={**os.environ, "LC_ALL": "C"}, capture_output=True, text=True, timeout=5,
            )
        except (OSError, subprocess.SubprocessError):
            pass
        else:
            if process.returncode == 0:
                process_live = process.stdout.strip() == identity.strip()
            elif not process.stderr.strip():
                process_live = False
    try:
        title = (directory / "title").read_text(encoding="utf-8")
    except FileNotFoundError:
        title = ""
    return {
        "session_id": directory.name,
        "workspace": workspace,
        "title": title,
        "pid": int(pid),
        "tty": tty,
        "process_live": process_live,
        "tmux_backed": (directory / "pane").is_file(),
    }


def require_live(session):
    if session["process_live"] is False:
        raise ValueError("The workspace ended or its process identity changed. Check ops-context before continuing.")
    if session["process_live"] is not True:
        raise ValueError("Cannot verify the workspace process. Check /bin/ps access in the workspace and caller.")


def read_operation(directory):
    try:
        state, started, ended, exit_code, cwd = read_fields(directory / "operation", 5)
    except FileNotFoundError:
        return {"state": "unknown"}
    if not ended or (not exit_code and state != "unknown"):
        return {"state": "unknown"}
    started_at, ended_at = float(started), float(ended)
    return {
        "state": state,
        "started_at": started_at,
        "ended_at": ended_at,
        "duration_seconds": max(0, ended_at - started_at),
        "exit_code": int(exit_code) if exit_code else None,
        "cwd": cwd,
    }


def pane_address(directory, session):
    if not session["tmux_backed"]:
        raise ValueError("The workspace was opened without tmux.")
    socket_path, pane_id = read_fields(directory / "pane", 2)
    if not OPS_SOCKET.fullmatch(socket_path) or not re.fullmatch(r"%[0-9]+", pane_id):
        raise ValueError("Invalid ops pane record.")
    address = Path(socket_path)
    parent = address.parent.lstat()
    info = address.lstat()
    if (not stat.S_ISDIR(parent.st_mode) or parent.st_uid != os.getuid() or parent.st_mode & 0o077
            or not stat.S_ISSOCK(info.st_mode) or info.st_uid != os.getuid()):
        raise ValueError("The ops socket is not private to the current user.")
    return address, pane_id


def session_registry():
    if os.environ.get("OPS_SESSION_REGISTRY"):
        return Path(os.environ["OPS_SESSION_REGISTRY"])
    state_home = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
    return state_home / "runbook-ops/sessions"


def sessions():
    for directory in sorted(session_registry().glob("session.*")):
        if not SESSION_ID.fullmatch(directory.name):
            continue
        try:
            session = read_session(directory)
        except (OSError, ValueError, subprocess.SubprocessError):
            continue
        if session["process_live"] is not False:
            yield directory, session


def tmux(address, *args):
    result = subprocess.run(
        ["tmux", "-u", "-S", str(address), *args], capture_output=True, encoding="utf-8", timeout=5,
    )
    if result.returncode:
        raise ValueError(result.stderr.strip() or "The ops pane is unavailable.")
    return result.stdout


def verified_pane(directory, session):
    address, pane_id = pane_address(directory, session)
    description = tmux(address, "display-message", "-p", "-t", pane_id,
                       "#{pane_id}\t#{pane_pid}\t#{pane_tty}\t#{pane_dead}")
    expected = f"{pane_id}\t{session['pid']}\t{session['tty']}\t0"
    if description.rstrip("\n") != expected or not (directory / "context").is_file():
        raise ValueError("The pane does not match the recorded workspace process.")
    return address, pane_id


def read_pane(directory, session, start_line=None):
    address, pane_id = verified_pane(directory, session)
    capture = ["capture-pane", "-p", "-t", pane_id]
    if start_line is not None:
        capture.extend(("-S", start_line))
    output = tmux(address, *capture)
    if verified_pane(directory, session) != (address, pane_id):
        raise ValueError("The workspace changed during capture.")
    return output


@contextmanager
def prompt_access(directory):
    # Serialize prompt submissions with the final idle check and shutdown.
    with (directory / "context").open("rb") as record:
        fcntl.flock(record, fcntl.LOCK_EX)
        yield


def prompt_request(address, payload):
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(2)
        try:
            connection.connect(str(address.with_name("prompt")))
        except (FileNotFoundError, ConnectionRefusedError) as error:
            raise ValueError("The main prompt is unavailable. Check pending work before retrying in this session.") from error
        connection.sendall(payload)
        connection.shutdown(socket.SHUT_WR)
        with connection.makefile("rb") as response:
            return response.read(16)


def workspace_state(directory, session):
    """Check a single workspace without capturing the pane or the edit buffer."""
    require_live(session)
    address, pane_id = verified_pane(directory, session)
    clients, mode = tmux(address, "display-message", "-p", "-t", pane_id,
                         "#{session_attached} #{pane_in_mode}").split()
    try:
        response = prompt_request(address, b"idle\n")
    except PermissionError as error:
        raise PermissionError("Permission denied accessing the workspace prompt socket.") from error
    except (ConnectionError, TimeoutError, ValueError):
        # The socket closes whenever the main editor leaves the prompt.
        response = None
    if verified_pane(directory, session) != (address, pane_id):
        raise ValueError("The workspace changed during the state check.")
    states = (b"idle", b"editing", b"jobs", b"suspended", b"busy")
    return {
        "attached_clients": int(clients),
        "pane_in_mode": bool(int(mode)),
        "prompt_state": response.decode() if response in states else "unavailable",
    }


def input_prompt(directory, session, command):
    if not command.strip() or not command.isprintable() or len(command.encode("utf-8")) > 4096:
        raise ValueError("Supply one printable command line of at most 4096 bytes.")
    require_live(session)
    with prompt_access(directory):
        address, _ = verified_pane(directory, session)
        try:
            result = prompt_request(address, command.encode("utf-8"))
        except (TimeoutError, ConnectionError) as error:
            raise ValueError("Could not confirm input. Check the workspace prompt before retrying.") from error
    if result == b"busy":
        raise ValueError("The prompt is busy. Leave pending input intact and wait for an empty main prompt.")
    if result == b"invalid":
        raise ValueError("The workspace rejected the command line.")
    if result != b"inserted":
        raise ValueError("Could not confirm input. Check the workspace prompt before retrying.")
    print("Command inserted at the workspace prompt. Review or edit it before pressing Enter.")


def main():
    mode = sys.argv[1]
    parser = argparse.ArgumentParser(prog=mode)
    if mode == "ops-input":
        parser.description = "Insert one command line at an empty ops prompt without pressing Enter."
        parser.add_argument("session_id")
        parser.add_argument("command")
    elif mode == "ops-history":
        parser.description = "Browse a snapshot of a workspace's retained terminal history without joining it."
        parser.add_argument("session_id")
    else:
        parser.add_argument("session_id", nargs="?")
    if mode == "ops-context":
        parser.add_argument("--state", action="store_true",
                            help="Check clients, pane mode and prompt state for one explicit session ID.")
    if mode == "ops-observe":
        parser.description = "Read the visible ops pane and optionally its recent scrollback."
        parser.add_argument("--history-lines", type=int, metavar="N",
                            help=f"Include up to N recent scrollback lines (1-{OBSERVE_HISTORY_LINE_LIMIT}).")
    args = parser.parse_args(sys.argv[2:])
    if mode == "ops-context" and args.state and not args.session_id:
        parser.error("supply an explicit session ID from ops-context for --state")
    if mode == "ops-observe":
        if args.session_id is None:
            parser.error("supply the session ID of the pane to read")
        if args.history_lines is not None and not 1 <= args.history_lines <= OBSERVE_HISTORY_LINE_LIMIT:
            parser.error(f"--history-lines must be between 1 and {OBSERVE_HISTORY_LINE_LIMIT}")
    session_id = args.session_id or os.environ.get("OPS_SESSION_ID")
    if session_id is None and mode == "ops-context":
        print(json.dumps([session for _, session in sessions()], indent=2))
        return
    if session_id is None or not SESSION_ID.fullmatch(session_id):
        parser.error("supply a session ID from ops-context")
    directory = session_registry() / session_id
    session = read_session(directory)
    if mode == "ops-context" and args.state:
        session.update(workspace_state(directory, session))
    if mode == "ops-input":
        input_prompt(directory, session, args.command)
        return
    if mode == "ops-history":
        output = read_pane(directory, session, start_line="-").encode("utf-8")
        if sys.stdin.isatty() and sys.stdout.isatty():
            subprocess.run(["less", "+G"], input=output, check=True)
        else:
            try:
                sys.stdout.buffer.write(output)
                sys.stdout.buffer.flush()
            except BrokenPipeError:
                # Discard buffered output if Python flushes again at exit.
                with open(os.devnull, "wb") as sink:
                    os.dup2(sink.fileno(), sys.stdout.fileno())
        return
    if mode == "ops-observe":
        start_line = None if args.history_lines is None else str(-args.history_lines)
        output = read_pane(directory, session, start_line=start_line).encode("utf-8")
        if args.history_lines is not None and len(output) > OBSERVE_HISTORY_BYTE_LIMIT:
            print(f"Pane output truncated to the most recent {OBSERVE_HISTORY_BYTE_LIMIT // 1024} KiB.",
                  file=sys.stderr)
            # The byte cutoff may fall inside a UTF-8 character.
            output = output[-OBSERVE_HISTORY_BYTE_LIMIT:].decode("utf-8", errors="ignore").encode("utf-8")
        sys.stdout.buffer.write(output)
        return
    if mode == "ops-last":
        session["operation"] = read_operation(directory)
    print(json.dumps(session, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
