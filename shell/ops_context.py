"""Read ops session metadata and the last completed command's status."""

import argparse
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys


CHECKOUT = Path(__file__).resolve().parents[1]
SESSION_ID = re.compile(r"session\.[A-Za-z0-9]{12}\Z")


def read_fields(path, count):
    fields = path.read_bytes().split(b"\0")
    if len(fields) != count + 1 or fields[-1]:
        raise ValueError(f"Incomplete session record: {path.name}")
    return [os.fsdecode(field) for field in fields[:-1]]


def read_session(directory):
    info = directory.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError("Session directory is not private to the current user.")
    checkout, workspace, pid, tty, identity = read_fields(directory / "context", 5)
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
    return {
        "session_id": directory.name,
        "workspace": workspace,
        "pid": int(pid),
        "tty": tty,
        "process_live": process_live,
    }


def read_operation(directory):
    try:
        state, started, ended, exit_code, cwd = read_fields(directory / "operation", 5)
    except FileNotFoundError:
        return {"state": "unknown"}
    if not ended or not exit_code:
        return {"state": "unknown"}
    started_at, ended_at = float(started), float(ended)
    return {
        "state": state,
        "started_at": started_at,
        "ended_at": ended_at,
        "duration_seconds": max(0, ended_at - started_at),
        "exit_code": int(exit_code),
        "cwd": cwd,
    }


def main():
    mode = sys.argv[1]
    parser = argparse.ArgumentParser(prog=mode)
    parser.add_argument("session_id", nargs="?")
    args = parser.parse_args(sys.argv[2:])
    session_id = args.session_id or os.environ.get("OPS_SESSION_ID")
    state_home = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
    registry = state_home / "runbook-ops/sessions"
    if session_id is None and mode == "ops-context":
        sessions = []
        for directory in sorted(registry.glob("session.*")):
            if not SESSION_ID.fullmatch(directory.name):
                continue
            try:
                session = read_session(directory)
            except (OSError, ValueError, subprocess.SubprocessError):
                continue
            if session["process_live"] is not False:
                sessions.append(session)
        print(json.dumps(sessions, indent=2))
        return
    if session_id is None or not SESSION_ID.fullmatch(session_id):
        parser.error("supply a session ID from ops-context")
    directory = registry / session_id
    session = read_session(directory)
    if mode == "ops-last":
        session["operation"] = read_operation(directory)
    print(json.dumps(session, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
