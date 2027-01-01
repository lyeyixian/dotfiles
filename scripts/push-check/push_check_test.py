#!/usr/bin/env python3
"""Tests for push_check.py. Run: python3 scripts/push-check/push_check_test.py

The intent, from the request that added the check: a push to a public GitHub repo
stops when Betterleaks finds a key or a private word in the new commits. Each test
runs a real `git push` into a bare repo on this computer, with this repo's
git/.gitconfig, the real Betterleaks and made-up words. Needs the network, as
mise_test.py does.

The made-up words are put together from parts. Written whole, they would stop a
push of this file once the check is on.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

LOGIN = "quillon"
DEVICE = "otter" + "-box"
TAILNET = "tail" + "0f00d"
FOLDER = "quince" + "-ledger"
PUBLIC_FOLDER = "harbor" + "-notes"
KEY = "ZZ" + "Q"
TASK = f"{KEY}-" + "41"
WORK_NAME = "Marma" + "lade Gateway"
HOME_PATH = "/home/" + LOGIN + "/notes"
ADDRESS = "192.168." + "44.7"
PING = "hc-" + "ping.com/3f8a1c2e-9b4d-4e77-a1c5-6d2f0b9e8a14"
SERVER_PATH = "sr" + f"v/{FOLDER}"
TOKEN = "ghp" + "_x9F2kQ7mZ4pL8sT1vB6nH3jD5gW0cR2yU4aE"
# Nothing listens on port 9, so a program that honours the proxy reaches nothing.
NO_NETWORK = {"https_proxy": "http://127.0.0.1:9", "http_proxy": "http://127.0.0.1:9"}


def setUpModule():
    """Install the locked Betterleaks once, into a HOME that every test borrows."""
    global TOOLS
    tmp = tempfile.TemporaryDirectory()
    unittest.addModuleCleanup(tmp.cleanup)
    TOOLS = Path(tmp.name)
    for part in ("mise", "scripts"):
        shutil.copytree(REPO / part, TOOLS / ".dotfiles" / part)
    env = {"HOME": str(TOOLS), "PATH": f"{TOOLS}/.local/bin{os.pathsep}{os.environ['PATH']}"}
    scripts = ["linux/mise.sh"] if sys.platform == "linux" else []
    for script in [*scripts, "common/mise.sh"]:
        result = subprocess.run(
            [TOOLS / ".dotfiles/scripts" / script],
            cwd=TOOLS, env=env, capture_output=True, text=True, timeout=600,
        )
        if result.returncode:
            raise AssertionError(f"{script}\n{result.stdout}{result.stderr}")


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.home = self.tmp / "home"
        self.bin = self.tmp / "bin"
        (self.home / ".config").mkdir(parents=True)
        self.bin.mkdir()
        (self.home / ".dotfiles").symlink_to(REPO)
        (self.home / ".local").symlink_to(TOOLS / ".local")
        (self.home / ".config/mise").symlink_to(TOOLS / ".config/mise")
        # The real setting that turns the check on is the one under test.
        (self.home / ".gitconfig").write_text(f"[include]\n\tpath = {REPO}/git/.gitconfig\n")

        tools = [str(self.bin), str(self.home / ".local/bin")]
        self.env = {
            "HOME": str(self.home),
            "PATH": os.pathsep.join(tools + [os.environ["PATH"]]),
            "LOGNAME": LOGIN,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "Test",
            "GIT_AUTHOR_EMAIL": "test@example.com",
            "GIT_COMMITTER_NAME": "Test",
            "GIT_COMMITTER_EMAIL": "test@example.com",
        }
        self.write_sources()
        self.remote = self.tmp / "remote.git"
        self.git("init", "-q", "--bare", self.remote, cwd=self.tmp)
        self.work = self.tmp / "work"
        self.git("init", "-q", "-b", "main", self.work, cwd=self.tmp)
        self.git("remote", "add", "origin", self.remote)
        self.commit("start", {"README.md": "a made-up repo\n"})

    # The four places the check reads words from, with made-up words.
    def write_sources(self):
        status = {
            "Self": {"DNSName": f"{DEVICE}.{TAILNET}.ts.net."},
            "Peer": None,
            "MagicDNSSuffix": f"{TAILNET}.ts.net",
        }
        self.program("tailscale", f"echo '{json.dumps(status)}'")
        # The shape of the task query's answer.
        answer = f"columns[1]: k\\nrow_count: 1\\nrows[1]{{k}}:\\n  key={KEY}\\n"
        self.program("infinitary-task-axi", f"printf '{answer}'")
        for folder in (FOLDER, PUBLIC_FOLDER):
            (self.home / "srv" / folder).mkdir(parents=True)
        names = self.home / "work-names.md"
        names.write_text(f"---\ntitle: made-up names\n---\n\n- `{WORK_NAME}`\n")
        self.configure(work_names=str(names), server_folders="~/srv", public_names=[PUBLIC_FOLDER])

    def configure(self, **values):
        config = self.home / ".config/push-check/config.json"
        config.parent.mkdir(exist_ok=True)
        config.write_text(json.dumps(values))

    def program(self, name, body):
        path = self.bin / name
        path.write_text(f"#!/bin/sh\n{body}\n")
        path.chmod(0o755)

    def git(self, *args, cwd=None, check=True, **env):
        result = subprocess.run(
            ["git", *map(str, args)], cwd=cwd or self.work, env={**self.env, **env},
            capture_output=True, text=True, timeout=300,
        )
        if check and result.returncode:
            raise AssertionError(f"git {args}\n{result.stdout}{result.stderr}")
        return result

    def commit(self, message, files=None, cwd=None):
        for name, text in (files or {}).items():
            path = (cwd or self.work) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        self.git("add", "-A", cwd=cwd)
        self.git("commit", "-q", "--allow-empty", "-m", message, cwd=cwd)
        return self.git("rev-parse", "--short=7", "HEAD", cwd=cwd).stdout.strip()

    def push(self, *args, cwd=None, **env):
        return self.git("push", *(args or ("origin", "HEAD")), cwd=cwd, check=False, **env)

    def on_remote(self, branch="main"):
        found = self.git("rev-parse", "-q", "--verify", branch, cwd=self.remote, check=False)
        return found.stdout.strip()

    def assert_passes(self, *args, **kwargs):
        result = self.push(*args, **kwargs)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stderr

    def assert_stops(self, *args, **kwargs):
        before = self.on_remote()
        result = self.push(*args, **kwargs)
        self.assertNotEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.on_remote(), before)
        return result.stderr

    def assert_hit(self, output, sha, place, rule):
        self.assertIn(f"  {sha}  {place}  {rule}\n", output)


class Hits(Case):
    def test_a_clean_push_goes_through(self):
        self.commit("add a note", {"note.txt": "nothing private\n"})
        output = self.assert_passes()
        self.assertIn("2 commits, 0 hits", output)
        self.assertTrue(self.on_remote())

    def test_each_kind_of_private_word_in_a_line_stops_the_push(self):
        self.assert_passes()
        words = {
            "home-folder": (HOME_PATH, LOGIN),
            "computer-name": (DEVICE.upper(), DEVICE.upper()),
            "private-address": (ADDRESS, ADDRESS),
            "ping-address": (PING, PING.split("/")[1]),
            "server-folder": (SERVER_PATH, FOLDER),
            "task-number": (TASK, TASK),
            "work-name": (WORK_NAME.lower(), WORK_NAME.lower()),
        }
        sha = self.commit("add a note", {"note.txt": "".join(f"see {line}\n" for line, _ in words.values())})
        output = self.assert_stops()
        for number, (rule, (_, private)) in enumerate(words.items(), 1):
            with self.subTest(rule):
                self.assert_hit(output, sha, f"note.txt:{number}", rule)
                self.assertNotIn(private, output)

    def test_a_key_stops_the_push_and_is_not_printed(self):
        sha = self.commit("add a setting", {"app.env": f"GITHUB_TOKEN={TOKEN}\n"})
        output = self.assert_stops()
        self.assert_hit(output, sha, "app.env:1", "github-pat")
        self.assertNotIn(TOKEN[4:], output)

    def test_a_word_in_a_new_file_name_stops_the_push_and_is_not_printed(self):
        sha = self.commit("add a note", {f"notes/{TASK}.md": "plain\n"})
        output = self.assert_stops()
        self.assert_hit(output, sha, "file name notes/***.md", "task-number")
        self.assertNotIn(TASK, output)

    def test_a_word_in_a_new_name_of_a_moved_file_stops_the_push(self):
        self.assert_passes()
        (self.work / "README.md").rename(self.work / f"{DEVICE}.md")
        sha = self.commit("move the readme")
        self.assert_hit(self.assert_stops(), sha, "file name ***.md", "computer-name")

    def test_a_name_that_two_commits_add_is_blanked_once(self):
        first = self.commit("add a note", {f"notes/{TASK}.md": "plain\n"})
        (self.work / f"notes/{TASK}.md").unlink()
        self.commit("take it out")
        second = self.commit("add it again", {f"notes/{TASK}.md": "plain\n"})
        output = self.assert_stops()
        for sha in (first, second):
            self.assert_hit(output, sha, "file name notes/***.md", "task-number")

    def test_a_file_with_a_private_name_and_line_prints_neither_word(self):
        sha = self.commit("add a note", {f"{DEVICE}.md": f"{TASK}\n"})
        output = self.assert_stops()
        self.assert_hit(output, sha, "***.md:1", "task-number")
        self.assertNotIn(DEVICE, output)

    def test_a_word_in_a_commit_message_stops_the_push(self):
        sha = self.commit(f"fix: close {TASK}", {"note.txt": "plain\n"})
        output = self.assert_stops()
        self.assert_hit(output, sha, "commit message", "task-number")
        self.assertNotIn(TASK, output)

    def test_a_word_in_an_older_commit_stops_the_push(self):
        sha = self.commit("add a note", {"note.txt": f"{TASK}\n"})
        self.commit("take it out again", {"note.txt": "plain\n"})
        self.assert_hit(self.assert_stops(), sha, "note.txt:1", "task-number")

    def test_a_push_from_a_linked_worktree_is_checked(self):
        other = self.tmp / "other"
        self.git("worktree", "add", "-q", "-b", "other", other)
        sha = self.commit("add a note", {"note.txt": f"{TASK}\n"}, cwd=other)
        self.assert_hit(self.assert_stops(cwd=other), sha, "note.txt:1", "task-number")

    def test_the_allow_comment_passes_a_false_hit(self):
        self.commit("add a test address", {"note.txt": f"{ADDRESS}  # betterleaks:allow\n"})
        self.assert_passes()


class NewCommits(Case):
    """Only what the remote does not have yet is read."""

    def setUp(self):
        super().setUp()
        self.commit("add a note", {"old.txt": f"{TASK}\n"})
        self.git("push", "-q", "--no-verify", "origin", "main")

    def test_a_hit_that_the_remote_already_has_does_not_stop_the_push(self):
        self.commit("add a note", {"note.txt": "plain\n"})
        self.assertIn("1 commits, 0 hits", self.assert_passes())

    def test_a_push_to_an_address_leaves_out_what_the_remote_has(self):
        self.commit("add a note", {"note.txt": "plain\n"})
        self.assertIn("1 commits, 0 hits", self.assert_passes(self.remote, "main"))

    def test_a_new_branch_leaves_out_what_the_remote_has(self):
        self.git("checkout", "-q", "-b", "side")
        self.commit("add a note", {"note.txt": "plain\n"})
        self.assertIn("1 commits, 0 hits", self.assert_passes())

    # The tracking refs still show the old remote, which had the whole history.
    def test_a_remote_pointed_at_another_repo_has_the_whole_history_read(self):
        sha = self.git("rev-parse", "--short=7", "HEAD").stdout.strip()
        other = self.tmp / "other.git"
        self.git("init", "-q", "--bare", other, cwd=self.tmp)
        self.git("remote", "set-url", "origin", other)
        result = self.push()
        self.assertNotEqual(result.returncode, 0, result.stderr)
        self.assert_hit(result.stderr, sha, "old.txt:1", "task-number")

    def merge_main_into_a_branch(self):
        self.git("checkout", "-q", "-b", "side", "HEAD~1")
        self.commit("add a side note", {"side.txt": "plain\n"})
        self.git("merge", "-q", "--no-commit", "origin/main")

    def test_a_merge_does_not_count_the_lines_it_brings_over(self):
        self.merge_main_into_a_branch()
        self.git("commit", "-q", "-m", "merge main")
        self.assert_passes()

    def test_a_line_that_only_the_merge_adds_stops_the_push(self):
        self.merge_main_into_a_branch()
        sha = self.commit("merge main", {"merged.txt": f"plain\n{DEVICE}\n"})
        self.assert_hit(self.assert_stops(), sha, "merged.txt:2", "computer-name")

    def test_a_word_in_the_message_of_a_merge_stops_the_push(self):
        self.merge_main_into_a_branch()
        sha = self.commit(f"merge main for {DEVICE}")
        self.assert_hit(self.assert_stops(), sha, "commit message", "computer-name")

    def test_deleting_a_branch_needs_no_scan(self):
        self.git("push", "-q", "--no-verify", "origin", "main:gone")
        (self.home / ".config/push-check/config.json").unlink()
        self.assert_passes("origin", ":gone")
        self.assertFalse(self.on_remote("gone"))


class WhichRepos(Case):
    """The check asks the real github.com. A stand-in for ssh takes the push."""

    PUBLIC = "lyeyixian/dotfiles"
    ABSENT = "lyeyixian/push-check-has-no-such-repo"

    def setUp(self):
        super().setUp()
        # ssh's last argument starts with the git program that the other end runs.
        self.program("ssh-stand-in", f"for last; do :; done\nexec ${{last%% *}} '{self.remote}'")
        self.env["GIT_SSH_COMMAND"] = str(self.bin / "ssh-stand-in")
        self.env["GIT_SSH_VARIANT"] = "ssh"
        self.sha = self.commit("add a note", {"note.txt": f"{TASK}\n"})

    def test_a_public_repo_is_checked(self):
        urls = (
            f"git@github.com:{self.PUBLIC}.git",
            f"ssh://git@ssh.github.com:443/{self.PUBLIC}",
            # GitHub answers "not found" for the wiki address of a public repo too.
            f"git@github.com:{self.PUBLIC}.wiki.git",
        )
        for url in urls:
            with self.subTest(url):
                self.assert_hit(self.assert_stops(url, "main"), self.sha, "note.txt:1", "task-number")

    def test_a_private_repo_is_not_checked(self):
        # GitHub answers "not found" for a private repo, as for one that is not there.
        urls = (
            f"git@github.com:{self.ABSENT}.git",
            f"ssh://git@github.com:22/{self.ABSENT}.git",
        )
        for number, url in enumerate(urls):
            with self.subTest(url):
                self.assertNotIn("push check", self.assert_passes(url, f"main:branch-{number}"))

    # Intent: the check covers public repos only, also where a setting sends
    # github.com addresses through a proxy on this computer.
    def through_a_local_proxy(self, repo):
        proxy = "ssh://git@127.0.0.1:2222/forge/github.com/"
        self.git("config", "--global", f"url.{proxy}.insteadOf", "https://github.com/")
        address = f"https://github.com/{repo}.git"
        self.git("remote", "set-url", "origin", address)
        return ("origin", "main"), (address, "main:typed")

    def test_a_private_repo_behind_a_rewritten_address_is_not_checked(self):
        for push in self.through_a_local_proxy(self.ABSENT):
            with self.subTest(push):
                self.commit("add another note")  # a push with nothing new asks nothing
                self.assertNotIn("push check", self.assert_passes(*push))

    def test_a_public_repo_behind_a_rewritten_address_is_checked(self):
        for push in self.through_a_local_proxy(self.PUBLIC):
            with self.subTest(push):
                self.assert_hit(self.assert_stops(*push), self.sha, "note.txt:1", "task-number")

    def test_with_no_answer_from_github_the_repo_counts_as_public(self):
        output = self.assert_stops(f"git@github.com:{self.ABSENT}.git", "main", **NO_NETWORK)
        self.assert_hit(output, self.sha, "note.txt:1", "task-number")


class Words(Case):
    def saved(self):
        return self.home / ".config/push-check/saved.json"

    def test_the_words_are_saved_for_the_owner_only(self):
        self.assert_passes()
        self.assertEqual(self.saved().stat().st_mode & 0o777, 0o600)

    def test_a_source_that_fails_is_read_from_the_saved_copy(self):
        self.assert_passes()
        self.program("tailscale", "exit 1")
        sha = self.commit("add a note", {"note.txt": f"{DEVICE}\n"})
        output = self.assert_stops()
        self.assertIn("push check: devices come from the saved copy", output)
        self.assert_hit(output, sha, "note.txt:1", "computer-name")

    def test_a_source_that_fails_with_no_saved_copy_stops_the_push(self):
        self.program("infinitary-task-axi", "exit 1")
        self.assertIn("cannot read keys, and there is no saved copy", self.assert_stops())

    def test_a_name_on_the_public_list_passes(self):
        self.commit("add a note", {"note.txt": "sr" + f"v/{PUBLIC_FOLDER}\n"})
        self.assert_passes()

    def test_a_kind_with_every_name_public_matches_nothing(self):
        self.configure(
            work_names=str(self.home / "work-names.md"),
            server_folders="~/srv",
            public_names=[PUBLIC_FOLDER, FOLDER],
        )
        self.commit("add a note", {"note.txt": "see " + "sr" + "v/other and more\n"})
        self.assert_passes()


class Broken(Case):
    def test_with_no_scanner_the_push_stops(self):
        (self.home / ".local").unlink()
        output = self.assert_stops(**NO_NETWORK)
        self.assertIn("push check: the scan did not finish, so the push stops", output)

    def test_a_scan_that_does_not_finish_stops_the_push(self):
        self.commit("add a note", {"note.txt": "a line that only this commit has\n"})
        blob = self.git("rev-parse", "HEAD:note.txt").stdout.strip()
        (self.work / ".git/objects" / blob[:2] / blob[2:]).unlink()
        self.assertIn("push check: the scan did not finish", self.assert_stops())

    def test_with_no_config_file_the_push_stops(self):
        (self.home / ".config/push-check/config.json").unlink()
        message = "cannot read ~/.config/push-check/config.json, so the push stops"
        self.assertIn(message, self.assert_stops())


class NoServiceCalls(Case):
    # Intent: nothing may send a found key to its service.
    def test_variables_that_turn_on_the_calls_do_not_reach_the_scanner(self):
        seen = self.tmp / "seen"
        real = shutil.which("mise", path=self.env["PATH"])
        # Record what the scanner gets, then run the real one.
        self.program("mise", f"{{ printf 'ARG %s\\n' \"$@\"; env; }} >> '{seen}'\nexec '{real}' \"$@\"")
        sha = self.commit("add a setting", {f"{DEVICE}.env": f"GITHUB_TOKEN={TOKEN}\n"})

        output = self.assert_stops(
            BETTERLEAKS_VALIDATE="true",
            BETTERLEAKS_ANALYZE="true",
            BETTERLEAKS_CONFIG_TOML="title = 'no rules'",
            MISE_QUIET="1",
        )

        self.assert_hit(output, sha, "***.env:1", "github-pat")
        lines = seen.read_text().splitlines()
        self.assertEqual([x for x in lines if x.startswith(("BETTERLEAKS_", "MISE_"))], [])
        args = [x[4:] for x in lines if x.startswith("ARG ")]
        # One scan of the commits, one of the new file names.
        for flag in ("--redact", "--validate=false", "--analyze=false"):
            self.assertEqual(args.count(flag), 2, flag)
        self.assertFalse({"-v", "-a", "--validate", "--analyze"} & set(args))


if __name__ == "__main__":
    unittest.main()
