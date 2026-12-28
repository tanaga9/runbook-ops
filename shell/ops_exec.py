"""Submit one foreground line to an idle workspace, or read its result by ID."""

import argparse
import json
import math
import re
import secrets
import subprocess
import sys
import time

from ops_capture import OUTPUT_LIMIT
from ops_context import (
    SESSION_ID, prompt_access, prompt_request, read_session, session_registry, verified_pane,
)


COMMAND_ID = re.compile(r"[0-9a-f]{32}")


def submit(address, command):
    if not command.strip() or not command.isprintable() or len(command.encode()) > 4096:
        raise ValueError("Supply one printable command line of at most 4096 bytes.")
    command_id = secrets.token_hex(16)
    payload = f"exec {command_id}\n{command}".encode()
    try:
        response = prompt_request(address, payload)
    except OSError as error:
        raise ValueError(f"Unconfirmed command {command_id}. Check --status before retrying.") from error
    if response == b"busy":
        raise ValueError("Workspace busy. Leave copy mode and wait for an empty prompt with no jobs or pending input.")
    if response == b"invalid":
        raise ValueError("Execution rejected. Check workspace support and the editor's wake key binding.")
    if response != b"accepted":
        raise ValueError(f"Unconfirmed command {command_id}. Check --status before retrying.")
    return command_id


def wait_for_result(directory, command_id, timeout, *, acknowledged=False):
    if not COMMAND_ID.fullmatch(command_id):
        raise ValueError("Invalid command ID.")
    record = directory / f"exec.{command_id}"
    result = {"session_id": directory.name, "command_id": command_id}
    deadline = time.monotonic() + timeout
    while True:
        try:
            state = record.read_text()
        except FileNotFoundError as error:
            # The shell can exit after acknowledgement but before publishing
            # a result. Preserve the ID and never imply the line didn't run.
            if acknowledged:
                return dict(result, state="unknown", exit_code=None)
            raise ValueError("No such command in this workspace. Check the session and effects before retrying.") from error
        if state != "running":
            break
        acknowledged = True
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return dict(result, state="running", exit_code=None)
        time.sleep(min(remaining, 0.05))
    if state.endswith(" helper-reload-failed"):
        result["helper_reload_failed"] = True
        state = state.removesuffix(" helper-reload-failed")
    if state in ("cancelled", "unknown"):
        return dict(result, state=state, exit_code=None)
    code = int(state)
    try:
        output = (directory / f"exec.{command_id}.out").read_bytes()
    except FileNotFoundError:
        output = None
    return dict(result, state="interrupted" if code == 130 else "finished", exit_code=code,
                output=output[:OUTPUT_LIMIT].decode(errors="replace") if output is not None else None,
                truncated=output is None or len(output) > OUTPUT_LIMIT)


def main():
    parser = argparse.ArgumentParser(prog="ops-exec", description=__doc__)
    parser.add_argument("session_id")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("command", nargs="?")
    action.add_argument("--status", metavar="COMMAND_ID", help="Retrieve a result without submitting a command")
    parser.add_argument("--timeout", type=float, default=None, help="Seconds to wait (submit: 30, status: 0)")
    args = parser.parse_args()
    timeout = args.timeout if args.timeout is not None else (0 if args.status is not None else 30)
    if not math.isfinite(timeout) or timeout < 0:
        parser.error("timeout must be finite and nonnegative")
    if not SESSION_ID.fullmatch(args.session_id):
        parser.error("supply an explicit session ID from ops-context")
    directory = session_registry() / args.session_id
    session = read_session(directory)
    if session["process_live"] is not True:
        raise ValueError("Could not verify that the workspace process is live.")
    with prompt_access(directory):
        address, _ = verified_pane(directory, session)
        command_id = args.status
        if command_id is None:
            command_id = submit(address, args.command)
    # Never hold the picker/input lock while the command runs.
    result = wait_for_result(directory, command_id, timeout, acknowledged=args.status is None)
    print(json.dumps(result, ensure_ascii=False))
    if result["exit_code"] is None:
        return 124 if result["state"] == "running" else 1
    return result["exit_code"]


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
