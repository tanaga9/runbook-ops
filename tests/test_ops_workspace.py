"""Exercise the macOS launcher with real terminals and a disposable checkout."""

import json
import os
from pathlib import Path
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

    def __init__(self, root, env, *args):
        self.buffer = b""
        self.master, slave = os.openpty()
        try:
            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 40, 140, 0, 0))
            self.process = subprocess.Popen(
                ["./ops.command", *args], cwd=root, env=env,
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

    def expect(self, text):
        deadline = time.monotonic() + 8
        while text.encode() not in self.buffer:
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
        self.buffer = self.buffer.partition(text.encode())[2]

    def select_session(self, session_id, key="\r"):
        self.expect(PICKER)
        self.send(session_id)
        self.expect(session_id)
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

    def terminal(self, *args):
        terminal = Terminal(self.root, self.env, *args)
        self.addCleanup(terminal.close)
        return terminal

    def start(self, title="Review"):
        session = json.loads(self.command("./ops.command", "--detach", "local", "--title", title))
        self.assertEqual(session["title"], title)
        self.assertTrue(session["tmux_backed"])
        return session["session_id"]

    def socket(self, sid):
        return Path(os.fsdecode((self.registry / sid / "pane").read_bytes().split(b"\0")[0]))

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

    def test_mismatched_pane_cannot_be_joined_observed_or_sent_input(self):
        sid = self.start()
        pane = self.registry / sid / "pane"
        address = self.socket(sid)
        pane.write_bytes(os.fsencode(address) + b"\0%9999\0")
        launcher = ("python3", "shell/ops_launcher.py")
        self.assertNotIn(sid, self.command(*launcher, "--list"))
        self.assertIn("pane", self.command(*launcher, "--join", sid, expect_error=True))
        self.command("bin/ops-observe", sid, expect_error=True)
        self.command("bin/ops-input", sid, "print wrong-pane", expect_error=True)
        self.assertNotIn("wrong-pane", self.command("tmux", "-S", address, "capture-pane", "-p"))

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

    def test_cleanup_waits_for_a_running_command_and_removes_idle_session(self):
        sid = self.start()
        address = self.socket(sid)
        prompt = address.with_name("prompt")
        picker = self.terminal()
        self.command("tmux", "-S", address, "send-keys", "cat", "Enter")
        self.wait_for(lambda: not prompt.exists(), "cat did not start")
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
