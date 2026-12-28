"""Exercise the macOS launcher with real terminals and a disposable checkout."""

import json
import os
from pathlib import Path
import re
import select
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import unittest
import venv

if sys.platform == "darwin":
    import fcntl
    import termios


ROOT = Path(__file__).resolve().parents[1]
PICKER = "Esc Exit"
PROMPT = "[ops:local]"
CTRL_D = "\x04"
CTRL_X = "\x18"


class Terminal:
    """Drive fzf and tmux through a controlling terminal, without a terminal emulator."""

    def __init__(self, root, env, *args, command="./ops.command"):
        self.buffer = b""
        self.master, slave = os.openpty()
        try:
            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 40, 140, 0, 0))
            self.process = subprocess.Popen(
                [command, *args], cwd=root, env=env,
                stdin=slave, stdout=slave, stderr=slave, start_new_session=True,
                preexec_fn=lambda: fcntl.ioctl(0, termios.TIOCSCTTY, 0),
            )
        except BaseException:
            os.close(self.master)
            raise
        finally:
            os.close(slave)

    def close(self):
        os.close(self.master)
        try:
            self.process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait(timeout=2)

    def send(self, keys):
        os.write(self.master, keys.encode())

    def expect(self, text, *, pattern=None):
        deadline = time.monotonic() + 8
        if pattern is None:
            pattern = re.compile(re.escape(text.encode()))
        while not (match := pattern.search(self.buffer)):
            remaining = deadline - time.monotonic()
            if remaining <= 0 or not select.select([self.master], [], [], remaining)[0]:
                raise AssertionError(f"Waiting for {text!r}, last output: {self.buffer[-400:]!r}")
            chunk = os.read(self.master, 16384)
            if not chunk:
                raise AssertionError(f"Terminal closed before {text!r}: {self.buffer[-400:]!r}")
            self.buffer += chunk
            if b"\x1b[6n" in self.buffer:  # fzf asks for the cursor position.
                self.send("\x1b[2;1R")
                self.buffer = self.buffer.replace(b"\x1b[6n", b"")
        self.buffer = self.buffer[match.end():]

    def select_session(self, session_id, key="\r"):
        self.expect(PICKER)
        self.send(f"\x1b[200~{session_id}\x1b[201~")
        self.expect(session_id)
        # fzf can echo the query while the previous rows are still selected.
        # Wait for the matching row, allowing color changes between letters.
        colored_id = rb"(?:\x1b\[[0-9;]*m)*".join(re.escape(c.encode()) for c in session_id)
        self.expect(f"Join row for {session_id}", pattern=re.compile(rb"Join[^\r\n]*?" + colored_id))
        self.send(key)


@unittest.skipUnless(sys.platform == "darwin" and shutil.which("tmux") and shutil.which("fzf"),
                     "interactive workspaces require macOS, tmux and fzf")
class WorkspaceTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        home = Path(temp.name).resolve()
        self.root = home / "test checkout"
        self.root.mkdir()
        shutil.copy2(ROOT / "ops.command", self.root)
        for part in ("shell", "bin"):
            shutil.copytree(ROOT / part, self.root / part, ignore=shutil.ignore_patterns("__pycache__"))
        self.helpers = self.root / "workspaces/local/functions"
        self.helpers.mkdir(parents=True)
        self.helper = self.helpers / "ops-local-example"
        self.helper.write_text("print version-one\n")
        venv.EnvBuilder(symlinks=True).create(self.root / ".venv")

        # No inherited tmux server, registry, user dotfiles, history or cloud profiles.
        tools = home / "tools"
        tools.mkdir()
        for tool in ("tmux", "fzf"):
            (tools / tool).symlink_to(shutil.which(tool))
        (tools / "python3").symlink_to(sys.executable)
        self.env = dict(HOME=str(home), ZDOTDIR=str(home), XDG_STATE_HOME=str(home),
                        PATH=f"{tools}:/usr/bin:/bin", SHELL="/bin/zsh", TERM="xterm-256color",
                        LC_ALL="en_US.UTF-8", SHELL_SESSIONS_DISABLE="1")
        self.registry = home / "runbook-ops/sessions"
        self.addCleanup(self.stop_workspaces)

    def command(self, *args, expect_error=False):
        result = subprocess.run(args, cwd=self.root, env=self.env, stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, timeout=20)
        if expect_error:
            self.assertNotEqual(result.returncode, 0, (args, result.stdout))
            return result.stderr
        self.assertEqual(result.returncode, 0, (args, result.stderr))
        return result.stdout

    def terminal(self, *args, command="./ops.command"):
        terminal = Terminal(self.root, self.env, *args, command=command)
        self.addCleanup(terminal.close)
        return terminal

    def start(self, title="Review"):
        session = json.loads(self.command("./ops.command", "--detach", "local", "--title", title))
        self.assertEqual(session["title"], title)
        self.assertTrue(session["tmux_backed"])
        return session["session_id"]

    def socket(self, sid):
        return Path(os.fsdecode((self.registry / sid / "pane").read_bytes().split(b"\0")[0]))

    def execute(self, sid, *args, expected=0):
        result = subprocess.run(["bin/ops-exec", sid, *args], cwd=self.root, env=self.env,
                                stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, expected, (result.stderr, result.stdout[:400]))
        data = json.loads(result.stdout)
        self.assertEqual(data["session_id"], sid)
        return data

    def state(self, sid):
        return json.loads(self.command("bin/ops-context", "--state", sid))

    def stop_workspaces(self):
        # Only target sockets registered in this test's private directory.
        for pane in self.registry.glob("session.*/pane"):
            address = self.socket(pane.parent.name)
            if address.is_socket():
                self.command("tmux", "-S", address, "kill-session", "-t", "=ops")
                self.wait_for(lambda: not address.parent.exists(), "test tmux socket left behind")

    def wait_for(self, condition, message):
        deadline = time.monotonic() + 6
        while not condition():
            if time.monotonic() >= deadline:
                self.fail(message)
            time.sleep(0.05)

    def test_new_join_and_detach_preserve_the_shared_shell(self):
        first = self.terminal()
        first.expect(PICKER)
        first.send("\r")  # New Local
        first.expect(PROMPT)
        (session,) = json.loads(self.command("bin/ops-context"))
        sid = session["session_id"]
        address = self.socket(sid)
        first.send("shared=preserved\r")
        first.expect(PROMPT)
        second = self.terminal()
        second.select_session(sid)
        second.expect(PROMPT)

        first.send(CTRL_D)
        first.expect(PICKER)
        second.send('print "other-$shared"\r')
        second.expect("other-preserved")
        second.expect(PROMPT)
        second.send(CTRL_D)
        second.expect(PICKER)
        self.assertEqual(self.command("tmux", "-S", address, "list-clients"), "")
        resumed = self.terminal()
        resumed.select_session(sid)
        resumed.expect(PROMPT)
        resumed.send('print "resumed-$shared"\r')
        resumed.expect("resumed-preserved")
        resumed.send("exit\r")
        resumed.expect(PICKER)
        self.wait_for(lambda: not address.parent.exists() and not (self.registry / sid).exists(),
                      "exit left session files behind")

    def test_ctrl_d_reaches_the_foreground_program_without_closing_the_shell(self):
        terminal = self.terminal("local")
        terminal.expect(PROMPT)
        (session,) = json.loads(self.command("bin/ops-context"))
        terminal.send("print start-$$; cat; print done-$$\r")
        terminal.expect(f"start-{session['pid']}")
        terminal.send(CTRL_D)
        terminal.expect(f"done-{session['pid']}")
        terminal.expect(PROMPT)
        terminal.send(CTRL_D)
        terminal.expect(PICKER)
        self.assertTrue(self.socket(session["session_id"]).is_socket())

    def test_detached_sessions_keep_input_separate_until_enter(self):
        sid = self.start("入力の確認")
        other = self.start()
        self.assertNotEqual(sid, other)
        listing = self.command("python3", "shell/ops_launcher.py", "--list")
        self.assertIn(f"入力の確認  {sid}", listing)
        line = "print approved > reviewed.txt"
        self.command("bin/ops-input", sid, line)
        self.assertIn("busy", self.command("bin/ops-input", sid, "print replaced", expect_error=True))
        self.assertIn(line, self.command("bin/ops-observe", sid))
        self.assertNotIn(line, self.command("bin/ops-observe", other))
        terminal = self.terminal()
        terminal.select_session(sid)
        terminal.expect(line)
        marker = self.root / "reviewed.txt"
        self.assertFalse(marker.exists())
        terminal.send("\r")
        self.wait_for(lambda: marker.exists() and marker.stat().st_size, "prepared command did not run")
        self.assertEqual(marker.read_text(), "approved\n")

    def test_context_state_checks_one_prompt_without_reading_or_changing_input(self):
        sid = self.start()
        self.assertIn("session ID", self.command("bin/ops-context", "--state", expect_error=True))
        original = json.loads(self.command("bin/ops-context", sid))
        self.assertNotIn("prompt_state", original)
        self.assertEqual(self.state(sid), dict(original, attached_clients=0, pane_in_mode=False,
                                               prompt_state="idle"))
        self.command("bin/ops-input", sid, "print private-input")
        terminal = self.terminal()
        terminal.select_session(sid)
        terminal.expect("print private-input")
        snapshot = self.state(sid)
        self.assertEqual(snapshot["prompt_state"], "editing")
        self.assertEqual(snapshot["attached_clients"], 1)
        self.assertNotIn("private-input", json.dumps(snapshot))
        self.assertEqual(json.loads(self.command("bin/ops-context", sid)), original)
        self.assertIn("print private-input", self.command("bin/ops-observe", sid))

    def test_state_reports_prompt_permission_denied(self):
        if os.geteuid() == 0:
            self.skipTest("root can bypass socket permissions")
        sid = self.start()
        prompt = self.socket(sid).with_name("prompt")
        mode = prompt.stat().st_mode & 0o777
        prompt.chmod(0)
        try:
            error = self.command("bin/ops-context", "--state", sid, expect_error=True)
            self.assertIn("Permission denied", error)
            self.assertIn("prompt", error)
        finally:
            prompt.chmod(mode)
        self.assertEqual(self.state(sid)["prompt_state"], "idle")

    def test_missing_context_record_reports_incomplete_session(self):
        sid = "session.partial00000"
        (self.registry / sid).mkdir(mode=0o700, parents=True)
        error = self.command("bin/ops-context", "--state", sid, expect_error=True)
        self.assertIn(sid, error)
        self.assertIn("context record", error)
        self.assertIn("ops-context", error)
        self.assertEqual(json.loads(self.command("bin/ops-context")), [])

    def test_workspace_errors_distinguish_missing_and_unverified_sessions(self):
        sid = self.start()
        context = self.registry / sid / "context"
        fields = context.read_bytes().split(b"\0")
        fields[4] = b""
        context.write_bytes(b"\0".join(fields))
        self.assertIsNone(json.loads(self.command("bin/ops-context", sid))["process_live"])
        self.assertIn("/bin/ps", self.command("bin/ops-context", "--state", sid, expect_error=True))
        for command in ("bin/ops-input", "bin/ops-exec"):
            self.assertIn("/bin/ps", self.command(command, sid, "print unexpected", expect_error=True))
        fields[4] = b"different process"
        context.write_bytes(b"\0".join(fields))
        self.assertIn("identity changed", self.command("bin/ops-exec", sid, "true", expect_error=True))
        self.assertIn("ops-context", self.command("bin/ops-context", "session.missing00000", expect_error=True))

    def test_mismatched_pane_cannot_be_joined_observed_or_sent_input(self):
        sid = self.start()
        pane = self.registry / sid / "pane"
        address = self.socket(sid)
        pane.write_bytes(os.fsencode(address) + b"\0%9999\0")
        launcher = ("python3", "shell/ops_launcher.py")
        self.assertNotIn(sid, self.command(*launcher, "--list"))
        self.assertIn("pane", self.command(*launcher, "--join", sid, expect_error=True))
        self.assertIn("pane", self.command("bin/ops-context", "--state", sid, expect_error=True))
        self.command("bin/ops-observe", sid, expect_error=True)
        self.command("bin/ops-history", sid, expect_error=True)
        self.command("bin/ops-input", sid, "print wrong-pane", expect_error=True)
        self.command("bin/ops-exec", sid, "print wrong-pane", expect_error=True)
        self.assertNotIn("wrong-pane", self.command("tmux", "-S", address, "capture-pane", "-p"))

    def test_observe_can_include_bounded_history_from_a_detached_workspace(self):
        sid = self.start()
        observe = ("bin/ops-observe", sid)
        self.assertEqual(self.command("tmux", "-S", self.socket(sid), "display-message", "-p",
                                      "#{history_limit}").strip(), "50000")
        self.command("tmux", "-S", self.socket(sid), "send-keys", "-l",
                     "printf '%0100d界\\n' {1..400}; print fixture-${:-ready}")
        self.command("tmux", "-S", self.socket(sid), "send-keys", "Enter")
        self.wait_for(lambda: PROMPT in self.command(*observe).partition("\nfixture-ready\n")[2],
                      "workspace prompt did not return after the history fixture")
        oldest = f"{1:0100d}界"
        recent = f"{350:0100d}界"
        newest = f"{400:0100d}界"
        visible = self.command(*observe)
        self.assertIn(newest, visible)
        self.assertNotIn(recent, visible)
        history = self.command(*observe, "--history-lines", "100")
        self.assertIn(recent, history)
        self.assertNotIn(oldest, history)
        self.assertTrue(history.endswith(visible))

        capped = subprocess.run([*observe, "--history-lines", "1000"], cwd=self.root,
                                env=self.env, capture_output=True, check=True, timeout=20)
        self.assertLessEqual(len(capped.stdout), 32 * 1024)
        self.assertIn(b"truncated", capped.stderr)
        self.assertIn(newest, capped.stdout.decode("utf-8"))
        self.assertNotIn(oldest, capped.stdout.decode("utf-8"))
        self.assertIn("between 1 and 1000",
                      self.command(*observe, "--history-lines", "1001", expect_error=True))

    def test_history_is_searchable_from_a_separate_terminal_without_joining(self):
        sid = self.start()
        self.execute(sid, "print earliest-line; print adjacent-line; print -l -- {1..1500}; print latest-line")
        self.assertNotIn("\nearliest-line\n", self.command("bin/ops-observe", sid, "--history-lines", "1000"))
        history = self.command("bin/ops-history", sid)
        self.assertIn("\nearliest-line\nadjacent-line\n", history)
        self.assertIn("\nlatest-line\n", history)

        viewer = self.terminal("-fc", 'bin/ops-history "$1"; print -r -- "viewer-exit-$?"',
                               "history-test", sid, command="/bin/zsh")
        viewer.expect("latest-line")
        viewer.expect("(END)")
        viewer.send("?earliest-line\r")
        viewer.expect("adjacent-line")
        self.assertEqual(self.command("tmux", "-S", self.socket(sid), "display-message", "-p",
                                      "#{session_attached}").strip(), "0")
        running_output = self.execute(sid, "print workspace-continued")["output"]
        self.assertEqual(running_output, "workspace-continued\n")

        viewer.send("q")
        viewer.expect("viewer-exit-0")
        self.assertIn("\nworkspace-continued\n", self.command("bin/ops-history", sid))

    def test_history_exits_quietly_when_the_output_pipe_closes(self):
        sid = self.start()
        read_fd, write_fd = os.pipe()
        os.close(read_fd)
        with os.fdopen(write_fd, "wb") as pipe:
            result = subprocess.run(["bin/ops-history", sid], cwd=self.root, env=self.env,
                                    stdin=subprocess.DEVNULL, stdout=pipe, stderr=subprocess.PIPE, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, b"")

    def test_exec_preserves_shell_state_and_isolates_results(self):
        sid = self.start()
        other = self.start()
        first = self.execute(sid, "typeset -a items=('a b' 確認); cd ..; pwd")
        self.assertEqual(first["state"], "finished")
        self.assertEqual(first["output"], f"{self.root.parent}\n")
        self.assertFalse(first["truncated"])
        failed = self.execute(sid, 'print -r -- "$items[1]"; print "$items[2]" >&2; false', expected=1)
        self.assertEqual(failed["output"], "a b\n確認\n")
        self.assertEqual(failed["exit_code"], 1)
        self.assertNotEqual(first["command_id"], failed["command_id"])
        self.assertEqual(json.loads(self.command("bin/ops-last", sid))["operation"]["exit_code"], 1)
        self.assertIn("a b\n確認", self.command("bin/ops-observe", sid))
        self.assertEqual(self.execute(sid, "--status", first["command_id"]), first)
        self.command("bin/ops-exec", other, "--status", first["command_id"], expect_error=True)
        self.assertEqual(self.execute(other, "pwd")["output"], f"{self.root}\n")

    def test_exec_preserves_finished_status_independently_of_output(self):
        sid = self.start()
        # The successful print masks the failed check. ops-exec reports the shell's status.
        masked = self.execute(sid, 'false || print -u2 STOP')
        self.assertEqual(masked["exit_code"], 0)
        self.assertEqual(masked["output"], "STOP\n")

        # The command itself can return the same code as a client wait timeout.
        line = (
            '() { local rc; (exit 124) || { rc=$?; print -u2 STOP; return "$rc"; }; '
            'print unexpected; }'
        )
        failed = self.execute(sid, line, expected=124)
        self.assertEqual(failed["state"], "finished")
        self.assertEqual(failed["exit_code"], 124)
        self.assertEqual(failed["output"], masked["output"])
        self.assertEqual(self.execute(sid, "--status", failed["command_id"], expected=124), failed)

    def test_exec_timeout_status_never_replays_or_queues(self):
        sid = self.start()
        line = "print once >> count; while [[ ! -f release ]]; do sleep 0.05; done; print done"
        submitted = self.execute(sid, line, "--timeout", "0", expected=124)
        self.assertEqual(submitted["state"], "running")
        self.assertIsNone(submitted["exit_code"])
        check = ("--status", submitted["command_id"])
        try:
            self.wait_for((self.root / "count").exists, "command did not start")
            self.assertEqual(self.execute(sid, *check, expected=124), submitted)
            self.command("bin/ops-exec", sid, "print extra >> count", expect_error=True)
            self.command("bin/ops-input", sid, "print extra >> count", expect_error=True)
        finally:
            (self.root / "release").touch()
        finished = self.execute(sid, *check, "--timeout", "5")
        self.assertEqual(finished["output"], "done\n")
        self.assertEqual(self.execute(sid, *check), finished)
        self.assertEqual((self.root / "count").read_text(), "once\n")

    def test_exec_shares_an_attached_shell_without_accepting_human_input(self):
        operator = self.terminal("local")
        operator.expect(PROMPT)
        (session,) = json.loads(self.command("bin/ops-context"))
        sid = session["session_id"]
        operator.send("shared=operator\r")
        operator.expect(PROMPT)
        data = self.execute(sid, 'print "from-$shared"; shared=agent')
        self.assertEqual(data["output"], "from-operator\n")
        operator.expect("from-operator")
        operator.expect(PROMPT)
        operator.send('print "back-$shared"')
        operator.expect("back-$shared")
        error = self.command("bin/ops-exec", sid, "shared=unexpected", expect_error=True)
        self.assertIn("busy", error)
        operator.send("\r")
        operator.expect("back-agent")
        operator.expect(PROMPT)
        self.assertEqual(self.execute(sid, "--status", data["command_id"]), data)

    def test_exec_validates_request_and_protects_editable_input(self):
        sid = self.start()
        for args in [("",), (" ",), ("print x\nprint y",), ("x" * 4097,), ("--status", "../context"),
                     ("print unsafe", "--timeout", "nan"), ("print unsafe", "--status", "0" * 32)]:
            self.command("bin/ops-exec", sid, *args, expect_error=True)
        self.assertFalse(list((self.registry / sid).glob("exec.*")))
        self.command("bin/ops-input", sid, "print pending > pending.txt")
        error = self.command("bin/ops-exec", sid, "print ran > ran.txt", expect_error=True)
        self.assertIn("busy", error)
        self.assertIn("print pending > pending.txt", self.command("bin/ops-observe", sid))
        self.assertFalse((self.root / "pending.txt").exists())
        self.assertFalse((self.root / "ran.txt").exists())

    def test_exec_bounds_capture_and_removes_records_on_exit(self):
        sid = self.start()
        data = self.execute(sid, "python3 -c 'print(\"x\" * 70000)'")
        self.assertTrue(data["truncated"])
        self.assertEqual(data["output"], "x" * 65536)
        self.command("tmux", "-S", self.socket(sid), "send-keys", "exit", "Enter")
        self.wait_for(lambda: not (self.registry / sid).exists(), "execution records not removed")

    def test_exec_does_not_consume_copy_mode_keys_or_discard_results(self):
        sid = self.start()
        address = self.socket(sid)
        self.command("tmux", "-S", address, "copy-mode")
        self.assertTrue(self.state(sid)["pane_in_mode"])
        error = self.command("bin/ops-exec", sid, "print unexpected > ran", expect_error=True)
        self.assertIn("busy", error)
        self.assertIn(f"ops-context --state {sid}", error)
        mode = self.command("tmux", "-S", address, "display-message", "-p", "#{pane_in_mode}")
        self.assertEqual(mode.strip(), "1")
        self.assertFalse(list((self.registry / sid).glob("exec.*")))
        self.command("tmux", "-S", address, "send-keys", "-X", "cancel")
        self.assertEqual(self.execute(sid, "print resumed")["output"], "resumed\n")
        self.assertFalse((self.root / "ran").exists())

    def race_operator_input(self, *, following_input=False):
        # Deliver Enter between the socket check and the editor wake-up.
        # Only the disposable workspace shell sees this tmux wrapper.
        wrapper = self.root / ".venv/bin/tmux"
        extra = " 'print unexpected > wrong' Enter" if following_input else ""
        wrapper.write_text(f"""#!/bin/sh
if [ "$3" = if-shell ] && [ ! -f "$HOME/operator" ]; then
    "$HOME/tools/tmux" "$1" "$2" send-keys 'cat > "$HOME/operator"' Enter{extra}
fi
exec "$HOME/tools/tmux" "$@"
""")
        wrapper.chmod(0o755)
        sid = self.start()
        result = self.execute(sid, "print unexpected > ran", expected=1)
        self.assertEqual(result["state"], "cancelled")
        self.assertFalse((self.root / "ran").exists())
        return sid

    def test_exec_operator_enter_wins_race_without_polluting_stdin_or_next_prompt(self):
        sid = self.race_operator_input()
        marker = self.root.parent / "operator"
        address = self.socket(sid)
        self.wait_for(marker.exists, "operator's command did not start")
        self.command("tmux", "-S", address, "send-keys", "human", "Enter", "C-d")
        self.wait_for(address.with_name("prompt").is_socket, "operator did not regain the prompt")
        self.assertEqual(marker.read_bytes(), b"human\n")
        self.assertEqual(self.execute(sid, "print clean")["output"], "clean\n")

    def test_exec_never_replays_competing_program_input_as_commands(self):
        sid = self.race_operator_input(following_input=True)
        screen = self.command("bin/ops-observe", sid)
        self.assertIn("Concurrent input stopped", screen)
        self.assertIn('cat > "$HOME/operator"', screen)
        self.assertNotIn("print unexpected", screen)
        self.assertFalse((self.root.parent / "operator").exists())
        self.assertFalse((self.root / "wrong").exists())

    def test_exec_respects_existing_custom_key_binding(self):
        (self.root.parent / ".zshrc").write_text("bindkey '^@' beginning-of-line\n")
        sid = self.start()
        error = self.command("bin/ops-exec", sid, "print unexpected > ran", expect_error=True)
        self.assertIn("binding", error)
        self.assertFalse((self.root / "ran").exists())
        self.command("bin/ops-input", sid, "print review")
        self.assertIn("print review", self.command("bin/ops-observe", sid))

    def test_exec_history_recall_cannot_replay_or_create_untracked_output(self):
        operator = self.terminal("local")
        operator.expect(PROMPT)
        (session,) = json.loads(self.command("bin/ops-context"))
        sid = session["session_id"]
        data = self.execute(sid, "print once >> count")
        operator.expect(data["command_id"])
        operator.expect(PROMPT)
        operator.send("\x1b[A\r")
        operator.expect(PROMPT)
        self.assertEqual((self.root / "count").read_text(), "once\n")
        self.assertFalse(list((self.registry / sid).glob("exec..*")))
        self.assertEqual(self.execute(sid, "--status", data["command_id"]), data)

    def test_exec_lost_session_preserves_command_id_and_uncertainty(self):
        sid = self.start()
        result = self.execute(sid, "print once > count; exit", expected=1)
        self.assertRegex(result["command_id"], r"^[0-9a-f]{32}$")
        self.assertEqual(result["state"], "unknown")
        self.assertIsNone(result["exit_code"])
        self.assertEqual((self.root / "count").read_text(), "once\n")

    def test_exec_interrupt_returns_the_shell_to_the_operator(self):
        sid = self.start()
        address = self.socket(sid)
        data = self.execute(sid, "print started; sleep 30", "--timeout", "0", expected=124)
        self.wait_for(lambda: "\nstarted\n" in self.command("bin/ops-observe", sid),
                      "foreground command did not start")
        self.command("tmux", "-S", address, "send-keys", "C-c")
        result = self.execute(sid, "--status", data["command_id"], "--timeout", "5", expected=130)
        self.assertEqual(result["state"], "interrupted")
        self.assertEqual(result["exit_code"], 130)
        self.command("bin/ops-input", sid, "print handoff")
        self.assertIn("print handoff", self.command("bin/ops-observe", sid))

    def test_suspended_exec_stays_unknown_even_after_manual_resume(self):
        sid = self.start()
        address = self.socket(sid)
        # Stop only the foreground child. It can still perform work after fg.
        result = self.execute(sid, "sh -c 'kill -STOP $$; echo done > resumed'", "--timeout", "3", expected=1)
        self.assertEqual(result["state"], "unknown")
        self.assertIsNone(result["exit_code"])
        operation = json.loads(self.command("bin/ops-last", sid))["operation"]
        self.assertEqual(operation["state"], "unknown")
        self.assertIsNone(operation["exit_code"])
        self.assertEqual(self.state(sid)["prompt_state"], "suspended")
        self.assertFalse((self.root / "resumed").exists())
        self.command("tmux", "-S", address, "send-keys", "fg", "Enter")
        self.wait_for(lambda: (self.root / "resumed").exists() and address.with_name("prompt").is_socket(),
                      "the stopped job did not finish after fg")
        self.assertEqual(self.execute(sid, "--status", result["command_id"], expected=1), result)
        self.assertEqual(self.execute(sid, "(exit 146)", expected=146)["state"], "finished")

    def test_last_skips_only_standalone_readers(self):
        terminal = self.terminal("local")
        terminal.expect(PROMPT)
        (session,) = json.loads(self.command("bin/ops-context"))
        sid = session["session_id"]

        def run_line(line):
            terminal.send(line + "\r")
            terminal.expect(PROMPT)
            return json.loads(self.command("bin/ops-last", sid))["operation"]

        previous = run_line("true")
        self.assertEqual(run_line("command -- ops-last"), previous)
        self.assertEqual(run_line('bin/ops-context "$OPS_SESSION_ID"'), previous)
        self.assertEqual(run_line("ops-local-example && false")["exit_code"], 1)
        self.assertEqual(run_line("ops-local-example")["exit_code"], 0)
        self.assertEqual(run_line("ops-last && false")["exit_code"], 1)
        self.assertEqual(run_line("ops-last > saved")["exit_code"], 0)

    def test_exec_warns_when_using_previous_helpers(self):
        sid = self.start()
        self.helper.write_text("print version-two\n")
        broken = self.helpers / "ops-local-broken"
        broken.write_text("if ;\n")
        old = self.execute(sid, "ops-local-example")
        self.assertEqual(old["output"], "version-one\n")
        self.assertTrue(old.get("helper_reload_failed"))
        broken.unlink()
        new = self.execute(sid, "ops-local-example")
        self.assertEqual(new["output"], "version-two\n")
        self.assertFalse(new.get("helper_reload_failed"))
        self.assertEqual(self.execute(sid, "--status", old["command_id"]), old)

    def test_helper_reload_publishes_only_a_complete_valid_set(self):
        terminal = self.terminal("local")
        terminal.expect(PROMPT)
        extra = self.helpers / "ops-local-extra"
        extra.write_text("print extra-one\n")
        self.helper.write_text("print version-two\n")
        terminal.send("ops-local-example; ops-local-extra\r")
        terminal.expect("version-two")
        terminal.expect("extra-one")
        terminal.expect(PROMPT)
        self.helper.write_text("print version-three\n")
        extra.write_text("if ;\n")
        terminal.send("ops-local-example; ops-local-extra\r")
        terminal.expect("Keeping previous functions")
        terminal.expect("version-two")
        terminal.expect("extra-one")
        terminal.expect(PROMPT)
        extra.unlink()
        terminal.send('ops-local-example; print "exists-${+functions[ops-local-extra]}"\r')
        terminal.expect("version-three")
        terminal.expect("exists-0")

    def test_project_helpers_are_explicit_and_independent_of_workspace_reload(self):
        project = self.root.parent / "project one"
        helpers = project / "ops/functions"
        helpers.mkdir(parents=True)
        helper = helpers / "ops-project-example"
        helper.write_text('print -r -- "$_ops_project_root/first"\n')
        sid = self.start()
        other = self.start()
        check = 'print ${+functions[ops-project-example]}'
        self.assertEqual(self.execute(sid, 'cd "../project one" && ' + check)["output"], "0\n")
        loaded = self.execute(sid, "ops-load .")["output"]
        self.assertIn(str(project), loaded)
        self.assertIn("ops-project-example", loaded)
        self.assertNotIn("/first", loaded)
        self.assertEqual(self.execute(other, check)["output"], "0\n")
        helper.write_text("print second\n")
        self.helper.write_text("print workspace-update\n")
        self.execute(sid, 'cd "$RUNBOOK_OPS_ROOT" && ops-reload')
        line = "ops-project-example; ops-local-example"
        self.assertEqual(self.execute(sid, line)["output"], f"{project}/first\nworkspace-update\n")
        self.execute(sid, 'ops-load "../project one"')
        self.assertEqual(self.execute(sid, line)["output"], "second\nworkspace-update\n")
        self.execute(sid, "ops-load --clear")
        self.assertEqual(self.execute(sid, check + "; ops-local-example")["output"], "0\nworkspace-update\n")

    def test_project_switch_rejects_invalid_sets_and_preserves_the_previous_project(self):
        first = self.root.parent / "first/ops/functions"
        second = self.root.parent / "second/ops/functions"
        for directory in (first, second):
            directory.mkdir(parents=True)
        (first / "ops-project-old").write_text('print -r -- "$_ops_project_root"\n')
        sid = self.start()
        self.execute(sid, "ops-load ../first")
        self.execute(sid, "function ops-project-existing() { print original; }")
        self.execute(sid, "alias ops-project-alias='print alias'")
        switch = "ops-load ../second"
        self.execute(sid, switch, expected=1)  # Empty directory
        (second / "ops-project-new").write_text("print new\n")
        for name, body in [("ops-project-broken", "if ;"), ("ops-local-example", "print shadow"),
                           ("ops-project-existing", "print shadow"), ("ops-project-alias", "print shadow")]:
            with self.subTest(name=name):
                invalid = second / name
                invalid.write_text(body + "\n")
                self.execute(sid, switch, expected=1)
                invalid.unlink()
        link = second / "ops-project-link"
        link.symlink_to(first / "ops-project-old")
        self.execute(sid, switch, expected=1)
        link.unlink()
        check = 'ops-project-old; ops-project-existing; print ${+functions[ops-project-new]}'
        self.assertEqual(self.execute(sid, check)["output"], f"{first.parent.parent}\noriginal\n0\n")
        self.execute(sid, switch)
        self.assertIn(str(second.parent.parent), self.execute(sid, "ops-load")["output"])
        check = 'ops-project-new; print ${+functions[ops-project-old]}'
        self.assertEqual(self.execute(sid, check)["output"], "new\n0\n")

    def test_project_load_detects_commands_added_to_path_after_startup(self):
        helpers = self.root.parent / "project/ops/functions"
        helpers.mkdir(parents=True)
        name = "ops-project-late"
        (helpers / name).write_text("print helper\n")
        sid = self.start()
        # Populate zsh's command hash before adding the executable.
        self.assertEqual(self.execute(sid, 'print ${+commands[ops-project-late]}')["output"], "0\n")
        tool = self.root.parent / "tools" / name
        tool.write_text("#!/bin/sh\necho external\n")
        tool.chmod(0o700)
        result = self.execute(sid, "ops-load ../project", expected=1)
        self.assertIn(name, result["output"])
        self.assertEqual(self.execute(sid, name)["output"], "external\n")

    def test_project_reload_switch_and_clear_preserve_manual_definitions(self):
        first = self.root.parent / "first/ops/functions"
        second = self.root.parent / "second/ops/functions"
        for directory in (first, second):
            directory.mkdir(parents=True)
            (directory / "ops-project-demo").write_text("print original\n")
        (first / "ops-project-old").write_text("print old\n")
        (second / "ops-project-new").write_text("print new\n")
        sid = self.start()
        self.execute(sid, "ops-load ../first")
        self.execute(sid, "function ops-project-demo() { print manual; }")
        for project in ("first", "second"):
            conflict = self.execute(sid, f"ops-load ../{project}", expected=1)
            self.assertIn("ops-project-demo", conflict["output"])
        status = self.execute(sid, "ops-load")["output"]
        self.assertIn(str(first.parent.parent), status)
        self.assertIn("ops-project-old", status)
        self.assertNotIn("ops-project-demo", status)
        (second / "ops-project-demo").unlink()
        self.execute(sid, "ops-load ../second")
        line = 'ops-project-demo; ops-project-new; print ${+functions[ops-project-old]}'
        self.assertEqual(self.execute(sid, line)["output"], "manual\nnew\n0\n")
        self.execute(sid, "function ops-project-new() { print changed; }")
        self.execute(sid, "ops-load --clear")
        self.assertEqual(self.execute(sid, "ops-project-new")["output"], "changed\n")

    def test_project_helper_prepares_an_editable_line_and_leaves_with_the_workspace(self):
        project = self.root.parent / "client files"
        helpers = project / "ops/functions"
        helpers.mkdir(parents=True)
        (helpers / "ops-project-show").write_text('emulate -L zsh\nops-prepare show "$_ops_project_root"\n')
        (helpers / "ops-project-z").write_text("print original\n")
        terminal = self.terminal("local")
        terminal.expect(PROMPT)
        terminal.send('function show() { print -r -- "$@" > reviewed; }\r')
        terminal.expect(PROMPT)
        terminal.send('ops-load "../client files"\r')
        terminal.expect("Available: ops-project-show, ops-project-z")
        terminal.expect(PROMPT)
        terminal.send("ops-project-show\r")
        terminal.expect("client files")
        marker = self.root / "reviewed"
        self.assertFalse(marker.exists())
        terminal.send(" edited\r")
        terminal.expect(PROMPT)
        self.assertEqual(marker.read_text(), f"{project} edited\n")
        terminal.send("function ops-project-z() { print manual; }\r")
        terminal.expect(PROMPT)
        terminal.send("ops-leave\r")
        terminal.expect("Runbook mode ended")
        terminal.send('print "remaining-${+functions[ops-project-show]}-'
                      '${+_ops_project_root}-${+functions[ops-project-z]}"\r')
        terminal.expect("remaining-0-0-1")
        terminal.send("exit\r")
        terminal.expect(PICKER)

    def test_full_id_cannot_select_a_different_session_by_its_title(self):
        query = "session.zzzzzzzzzzzz"
        sid = self.start(query)
        self.assertNotEqual(sid, query)
        picker = self.terminal()
        for key in ("\r", CTRL_X):
            with self.subTest(key=key):
                picker.select_session(query, key)
                picker.expect("The selected row does not match")
                self.assertEqual(self.command("tmux", "-S", self.socket(sid), "list-clients"), "")

    def test_cleanup_rechecks_clients_and_pending_input_after_confirmation(self):
        sid = self.start()
        picker = self.terminal()
        picker.select_session(sid, CTRL_X)
        picker.expect("End session?")
        picker.send("\r")  # Cancel is the default.
        picker.select_session(sid, CTRL_X)
        picker.expect("End session?")
        joined = self.terminal()
        joined.select_session(sid)
        joined.expect(PROMPT)
        picker.send("\x1b[B\r")  # End session
        picker.expect("A terminal joined")
        picker.select_session(sid, CTRL_X)
        picker.expect("attached terminals")
        joined.send(CTRL_D)
        joined.expect(PICKER)

        picker.select_session(sid, CTRL_X)
        picker.expect("End session?")
        self.command("bin/ops-input", sid, "print pending")
        picker.send("\x1b[B\r")
        picker.expect("pending input")
        picker.select_session(sid, CTRL_X)
        picker.expect("pending input")
        self.assertIn("print pending", self.command("bin/ops-observe", sid))

    def test_cleanup_rejects_work_completed_during_confirmation(self):
        sid = self.start()
        self.execute(sid, "review=original")
        picker = self.terminal()
        picker.select_session(sid, CTRL_X)
        picker.expect("End session?")
        self.execute(sid, "review=changed")
        picker.send("\x1b[B\r")
        picker.expect("A command completed during confirmation")
        self.assertEqual(self.execute(sid, "print $review")["output"], "changed\n")

    def test_cleanup_waits_for_a_running_command_and_removes_idle_session(self):
        sid = self.start()
        address = self.socket(sid)
        prompt = address.with_name("prompt")
        picker = self.terminal()
        self.command("tmux", "-S", address, "send-keys", "cat", "Enter")
        self.wait_for(lambda: not prompt.exists(), "cat did not start")
        self.assertEqual(self.state(sid)["prompt_state"], "unavailable")
        picker.select_session(sid, CTRL_X)
        picker.expect("running jobs")
        self.command("bin/ops-input", sid, "print unexpected", expect_error=True)
        self.command("tmux", "-S", address, "send-keys", "C-d")
        self.wait_for(prompt.is_socket, "cat did not finish")
        picker.select_session(sid, CTRL_X)
        picker.expect("End session?")
        picker.send("\x1b[B\r")
        picker.expect(PICKER)
        self.wait_for(lambda: not address.parent.exists() and not (self.registry / sid).exists(),
                      "cleanup left session files behind")

    def test_cleanup_protects_background_jobs_at_an_empty_prompt(self):
        sid = self.start()
        address = self.socket(sid)
        self.command("tmux", "-S", address, "send-keys", "sleep 30 & print $! > job.pid", "Enter")
        self.wait_for(lambda: (self.root / "job.pid").exists() and address.with_name("prompt").is_socket(),
                      "the prompt did not return after starting the background job")
        self.assertEqual(self.state(sid)["prompt_state"], "jobs")
        self.assertIn("busy", self.command("bin/ops-exec", sid, "print unexpected", expect_error=True))
        picker = self.terminal()
        picker.select_session(sid, CTRL_X)
        picker.expect("running jobs")
        self.assertTrue(address.is_socket())

    def test_nested_launch_keeps_its_own_history_and_registry(self):
        self.env.update(OPS_RUNBOOK_ACTIVE="1", OPS_SESSION_ID="session.parent000000")
        (self.root.parent / ".zshrc").write_text('export XDG_STATE_HOME="$HOME/other-state"\n')
        sid = self.start()
        self.assertNotEqual(sid, self.env["OPS_SESSION_ID"])
        self.assertTrue((self.registry / sid / "context").exists())
        terminal = self.terminal()
        terminal.select_session(sid)
        terminal.expect(PROMPT)
        terminal.send('print "history-$HISTFILE"; ops-context\r')
        terminal.expect(f"history-{self.root}/.state/runbook-history-local")
        terminal.expect(f'"session_id": "{sid}"')
