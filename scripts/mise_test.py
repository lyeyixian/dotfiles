#!/usr/bin/env python3
"""Install Betterleaks from the mise package into a scratch HOME.

The intent, from the request that added mise: both computers install one tested
version of Betterleaks, the lock file holds the published checksums, and a
changed checksum is refused. The approved design adds that mise checks the
maker's signature on each download. Needs the network. Linux runs the installer too;
a Mac needs mise from Homebrew first.
"""

import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PACKAGE = REPO / "mise" / ".config" / "mise"
RELEASES = "https://github.com/betterleaks/betterleaks/releases/download"


class MiseTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.home = Path(tmp.name)
        # Stow links into the repo's parent, so the copy must sit in the scratch HOME.
        for part in ("mise", "scripts"):
            shutil.copytree(REPO / part, cls.home / ".dotfiles" / part)
        cls.version = tomllib.loads((PACKAGE / "config.toml").read_text())["tools"]["betterleaks"]
        if sys.platform == "linux":
            cls.run_in_home(cls.home / ".dotfiles/scripts/linux/mise.sh", check=True)
        cls.run_in_home(cls.home / ".dotfiles/scripts/common/mise.sh", check=True)

    @classmethod
    def run_in_home(cls, *command, check=False, **env):
        # A clean environment: no MISE_ setting of this computer reaches the run.
        path = f"{cls.home}/.local/bin:{os.environ['PATH']}"
        result = subprocess.run(
            command,
            cwd=cls.home,
            env={"HOME": str(cls.home), "PATH": path, **env},
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=600,
        )
        if check and result.returncode:
            raise AssertionError(f"{command}\n{result.stdout}{result.stderr}")
        return result

    def test_setup_installs_the_configured_version(self):
        config = self.home / ".config" / "mise"
        # A linked folder would put whatever mise writes there into this repo.
        self.assertFalse(config.is_symlink())
        self.assertTrue((config / "mise.lock").is_symlink())
        result = self.run_in_home("mise", "-C", config, "exec", "--", "betterleaks", "version", check=True)
        self.assertIn(self.version, result.stdout + result.stderr)

    def test_lock_holds_the_published_checksums(self):
        url = f"{RELEASES}/v{self.version}/checksums.txt"
        with urllib.request.urlopen(url, timeout=60) as response:
            published = dict(line.split()[::-1] for line in response.read().decode().splitlines())
        (tool,) = tomllib.loads((PACKAGE / "mise.lock").read_text())["tools"]["betterleaks"]
        for platform, asset in (("linux-x64", "linux_x64"), ("macos-arm64", "darwin_arm64")):
            with self.subTest(platform):
                self.assertEqual(
                    tool[f"platforms.{platform}"]["checksum"],
                    "sha256:" + published[f"betterleaks_{self.version}_{asset}.tar.gz"],
                )

    def install_again(self, name, **env):
        # Empty data and cache folders, so the download happens again.
        return self.run_in_home(
            "mise", "-C", self.home / ".config" / "mise", "install", "betterleaks",
            MISE_DATA_DIR=str(self.home / name / "data"),
            MISE_CACHE_DIR=str(self.home / name / "cache"),
            **env,
        )

    def test_each_download_has_its_signature_checked(self):
        result = self.install_again("signed", MISE_VERBOSE="1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("cosign verified", result.stderr.lower())

    def test_a_changed_checksum_is_refused(self):
        lock = self.home / ".dotfiles" / "mise" / ".config" / "mise" / "mise.lock"
        original = lock.read_text()
        self.addCleanup(lock.write_text, original)
        changed = original.replace("sha256:", "sha256:" + "0" * 64 + '" # ')
        lock.write_text(changed)
        result = self.install_again("changed")
        self.assertNotEqual(result.returncode, 0, result.stderr)
        self.assertIn("does not match existing checksum", result.stderr)


if __name__ == "__main__":
    unittest.main()
