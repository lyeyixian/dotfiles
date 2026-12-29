"""Tests for skills_timer.py. Run: python3 scripts/skills-timer/skills_timer_test.py

They use real git repositories, the real skills.sh and a local web server in
place of healthchecks.io.
"""

import json
import os
import plistlib
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import skills_timer  # noqa: E402


class Healthchecks(ThreadingHTTPServer):
    def __init__(self):
        super().__init__(("127.0.0.1", 0), Handler)
        self.requests = []  # (path, body)
        self.broken = set()  # paths that answer 500
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def url(self, path):
        return f"http://127.0.0.1:{self.server_port}{path}"


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
        if self.path in self.server.broken:
            self.send_response(500)
        else:
            self.server.requests.append((self.path, body))
            self.send_response(200)
        self.end_headers()
        # What healthchecks.io answers, for a known and for an unknown check.
        known = self.path in ("/check", "/check/log", "/updates/log")
        self.wfile.write(b"OK" if known else b"OK (not found)")

    def log_message(self, *args):
        pass


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.home = self.tmp / "home"
        self.home.mkdir()
        self.env = dict(
            os.environ,
            HOME=str(self.home),
            GIT_CONFIG_NOSYSTEM="1",
            GIT_AUTHOR_NAME="Test",
            GIT_AUTHOR_EMAIL="test@example.com",
            GIT_COMMITTER_NAME="Test",
            GIT_COMMITTER_EMAIL="test@example.com",
        )
        self.env.pop("XDG_CONFIG_HOME", None)
        self.server = Healthchecks()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

        self.library = self.tmp / "library"
        self.git(self.tmp, "init", "-q", "-b", "main", str(self.library))
        self.publish("check-card", "feat(check-card): draw a card before it is sent")
        self.git(self.tmp, "clone", "-q", str(self.library), str(self.home / ".skills"))

        # A fresh clone by skills.sh takes the local library, shallow as from GitHub.
        self.git(
            self.tmp, "config", "--global",
            f"url.file://{self.library}.insteadOf", "https://github.com/lyeyixian/skills",
        )
        self.config = self.home / "srv/skills-timer/config.json"
        self.write_config()

    def write_config(self, **changes):
        values = {
            "computer": "server",
            "check_url": self.server.url("/check"),
            "updates_url": self.server.url("/updates"),
            **changes,
        }
        self.config.parent.mkdir(parents=True, exist_ok=True)
        self.config.write_text(json.dumps(values))

    def git(self, cwd, *args):
        return subprocess.run(
            ["git", *args], cwd=cwd, env=self.env, check=True, capture_output=True, text=True
        ).stdout.strip()

    def publish(self, skill, title):
        folder = self.library / "skills" / skill
        folder.mkdir(parents=True, exist_ok=True)
        with open(folder / "SKILL.md", "a") as f:
            f.write(f"---\nname: {skill}\ndescription: {title}\n---\n")
        self.git(self.library, "add", "-A")
        self.git(self.library, "commit", "-q", "-m", title)

    def head(self, repo):
        return self.git(repo, "rev-parse", "HEAD")

    def install(self, system="Linux"):
        """Install with stand-ins for the service manager, and return its calls."""
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir(exist_ok=True)
        calls = self.tmp / "calls"
        for name in ("systemctl", "launchctl"):
            tool = bin_dir / name
            tool.write_text(f'#!/bin/sh\necho "{name} $@" >> "{calls}"\n')
            tool.chmod(0o755)
        env = dict(self.env, PATH=f"{bin_dir}{os.pathsep}{self.env['PATH']}")
        skills_timer.install(system, env)
        return calls.read_text().splitlines()

    def run_installed(self):
        program = self.home / "srv/skills-timer/scripts/skills-timer/skills_timer.py"
        return subprocess.run(
            [sys.executable, str(program), "run"], env=self.env, capture_output=True, text=True
        )

    def sent(self, path):
        return [body for p, body in self.server.requests if p == path]


class Run(Case):
    # Intent: each run brings the copy to the newest version, checks in, and
    # notes the computer, the versions and each change's title.
    def test_brings_the_copy_up_to_date_checks_in_and_notes_the_changes(self):
        self.install()
        old = self.head(self.home / ".skills")
        self.publish("writing", "feat(writing): write in a human voice")
        self.publish("check-card", "fix(check-card): show tall cards in columns")

        result = self.run_installed()

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        new = self.head(self.library)
        self.assertEqual(self.head(self.home / ".skills"), new)
        self.assertTrue((self.home / ".claude/skills/writing/SKILL.md").is_file())
        self.assertEqual(len(self.sent("/check")), 1)
        self.assertEqual(
            self.sent("/updates/log"),
            [
                f"server: {old[:7]} to {new[:7]}\n"
                "fix(check-card): show tall cards in columns\n"
                "feat(writing): write in a human voice"
            ],
        )

    def test_a_run_with_nothing_new_checks_in_and_notes_nothing(self):
        self.install()

        result = self.run_installed()

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(len(self.sent("/check")), 1)
        self.assertEqual(self.sent("/updates/log"), [])

    # Intent: a run counts as good only when the installed copy has the newest
    # version, and a failed run notes its error and waits. skills.sh itself
    # exits 0 here.
    def test_a_copy_that_cannot_update_does_not_check_in_and_notes_the_error(self):
        self.install()
        copy = self.home / ".skills"
        (copy / "local.md").write_text("an unpushed note\n")
        self.git(copy, "add", "-A")
        self.git(copy, "commit", "-q", "-m", "chore: local note")
        self.publish("writing", "feat(writing): write in a human voice")

        result = self.run_installed()

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(self.sent("/check"), [])
        [error] = self.sent("/check/log")
        self.assertIn("could not fast-forward", error)

    def test_an_unreachable_library_does_not_check_in(self):
        self.install()
        shutil.rmtree(self.library)

        result = self.run_installed()

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(self.sent("/check"), [])
        self.assertEqual(len(self.sent("/check/log")), 1)

    # Intent: an update must not drop off the updates page because the page was
    # unreachable for one run.
    def test_a_note_that_could_not_be_sent_goes_with_the_next_run(self):
        self.install()
        old = self.head(self.home / ".skills")
        self.publish("writing", "feat(writing): write in a human voice")
        self.server.broken.add("/updates/log")
        self.run_installed()
        self.server.broken.clear()

        self.run_installed()

        new = self.head(self.library)
        self.assertEqual(
            self.sent("/updates/log"),
            [f"server: {old[:7]} to {new[:7]}\nfeat(writing): write in a human voice"],
        )


    # Intent: the alert must catch every stop, so a check-in that reaches no
    # check is a failure.
    def test_an_address_of_an_unknown_check_fails_the_run(self):
        self.write_config(check_url=self.server.url("/mistyped"))
        self.install()

        result = self.run_installed()

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("OK (not found)", result.stderr)

    # Intent: a copy that was deleted is no reason for an alert.
    def test_a_deleted_copy_is_cloned_again_and_checks_in(self):
        self.install()
        self.run_installed()
        old = self.head(self.home / ".skills")
        self.publish("writing", "feat(writing): write in a human voice")
        shutil.rmtree(self.home / ".skills")
        self.server.requests.clear()

        result = self.run_installed()

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        new = self.head(self.library)
        self.assertEqual(self.head(self.home / ".skills"), new)
        self.assertEqual(len(self.sent("/check")), 1)
        # The shallow clone has no titles back to the old version.
        self.assertEqual(self.sent("/updates/log"), [f"server: {old[:7]} to {new[:7]}"])

    def test_a_failed_note_keeps_the_error_of_a_failed_update(self):
        self.install()
        copy = self.home / ".skills"
        (copy / "local.md").write_text("an unpushed note\n")
        self.git(copy, "add", "-A")
        self.git(copy, "commit", "-q", "-m", "chore: local note")
        self.publish("writing", "feat(writing): write in a human voice")
        # A commit the last run did not note, so that this run has a note to send.
        (self.home / "srv/skills-timer/noted").write_text(self.head(copy) + "~1\n")
        self.server.broken.add("/updates/log")

        self.run_installed()

        [error] = self.sent("/check/log")
        self.assertIn("could not fast-forward", error)
        self.assertIn("HTTP Error 500", error)


class Install(Case):
    # Intent: an hourly timer that runs a copy in ~/srv/skills-timer.
    def test_linux_gets_an_hourly_user_timer_that_runs_the_installed_copy(self):
        calls = self.install("Linux")

        units = self.home / ".config/systemd/user"
        timer = (units / "skills-timer.timer").read_text()
        self.assertIn("OnCalendar=hourly\n", timer)
        self.assertIn("Persistent=true\n", timer)
        service = (units / "skills-timer.service").read_text()
        installed = self.home / "srv/skills-timer/scripts/skills-timer/skills_timer.py"
        self.assertIn(f'"{installed}" run\n', service)
        self.assertEqual(
            calls,
            [
                "systemctl --user daemon-reload",
                "systemctl --user enable --now skills-timer.timer",
            ],
        )
        config = self.home / "srv/skills-timer/config.json"
        self.assertEqual(stat.S_IMODE(config.stat().st_mode), 0o600)

    def test_macos_gets_an_hourly_launch_agent_that_runs_the_installed_copy(self):
        calls = self.install("Darwin")

        path = self.home / "Library/LaunchAgents/com.lyeyixian.skills-timer.plist"
        agent = plistlib.loads(path.read_bytes())
        self.assertEqual(agent["StartCalendarInterval"], {"Minute": 0})
        installed = self.home / "srv/skills-timer/scripts/skills-timer/skills_timer.py"
        self.assertEqual(agent["ProgramArguments"][1:], [str(installed), "run"])
        self.assertEqual(
            calls[-1], f"launchctl bootstrap gui/{os.getuid()} {path}"
        )

    def test_an_address_that_is_not_a_web_address_is_refused_and_not_printed(self):
        self.write_config(check_url="hc-ping.com/private-check-id")

        with self.assertRaises(SystemExit) as refused:
            self.install()

        self.assertIn("check_url", str(refused.exception))
        self.assertNotIn("private-check-id", str(refused.exception))
        self.assertFalse((self.home / ".config").exists())

    def uninstall(self, system):
        env = dict(self.env, PATH=f"{self.tmp / 'bin'}{os.pathsep}{self.env['PATH']}")
        skills_timer.uninstall(system, env)

    # Intent: uninstall removes the timer and keeps the addresses.
    def test_uninstall_leaves_only_the_addresses_and_can_run_twice(self):
        self.install()
        self.run_installed()

        self.uninstall("Linux")
        self.uninstall("Linux")

        self.assertEqual(list((self.home / ".config/systemd/user").iterdir()), [])
        self.assertEqual(list((self.home / "srv/skills-timer").iterdir()), [self.config])
        calls = (self.tmp / "calls").read_text().splitlines()
        self.assertEqual(
            calls[2:],
            [
                "systemctl --user disable --now skills-timer.timer",
                "systemctl --user clean --what=state skills-timer.timer",
                "systemctl --user daemon-reload",
            ],
        )

    def test_uninstall_on_macos_removes_the_agent_and_its_log(self):
        self.install("Darwin")
        log = self.home / "Library/Logs/skills-timer.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text("linked 14 skills\n")

        self.uninstall("Darwin")

        self.assertFalse(log.exists())
        self.assertEqual(list((self.home / "Library/LaunchAgents").iterdir()), [])


if __name__ == "__main__":
    unittest.main()
