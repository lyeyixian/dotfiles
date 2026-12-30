#!/usr/bin/env python3
"""Start zsh on zsh/.zshrc and check what differs in a shell that Claude Code starts.

The intent: in such a shell, zsh acts like bash about an unmatched pattern, and
`g` is not a short name for git. Other shells stay as they are.
"""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ZSHRC = Path(__file__).resolve().parent.parent / "zsh" / ".zshrc"
OH_MY_ZSH = Path.home() / ".oh-my-zsh"
SEARCH = "grep -rn const src --include=*.ts"


@unittest.skipUnless(OH_MY_ZSH.is_dir(), "oh-my-zsh, which defines g, is not installed")
class ZshrcTest(unittest.TestCase):
    def shell(self, command, **env):
        with tempfile.TemporaryDirectory() as home:
            home = Path(home)
            (home / ".zshrc").symlink_to(ZSHRC)
            (home / ".oh-my-zsh").symlink_to(OH_MY_ZSH)
            (home / "src").mkdir()
            (home / "src" / "a.ts").write_text("const a = 1\n")
            # A clean environment: a test run from Claude Code must not pass on its mark.
            return subprocess.run(
                ["zsh", "-i", "-c", command],
                cwd=home,
                env={
                    "HOME": str(home),
                    "PATH": os.environ["PATH"],
                    "DISABLE_AUTO_UPDATE": "true",
                    "ZSH_CACHE_DIR": str(home / "cache"),
                    **env,
                },
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=60,
            )

    def test_claude_shell_runs_an_unquoted_search(self):
        run = self.shell(SEARCH, CLAUDE_CODE_ENTRYPOINT="cli")
        self.assertEqual(run.stdout, "src/a.ts:1:const a = 1\n", run.stderr)

    def test_claude_shell_has_no_g_alias(self):
        run = self.shell("print -r -- ${aliases[g]-none}", CLAUDE_CODE_ENTRYPOINT="cli")
        self.assertEqual(run.stdout, "none\n", run.stderr)

    def test_other_shell_still_refuses_an_unmatched_pattern(self):
        run = self.shell(SEARCH)
        self.assertEqual(run.stdout, "")
        self.assertIn("no matches found: --include=*.ts", run.stderr)

    def test_other_shell_keeps_the_g_alias(self):
        run = self.shell("print -r -- ${aliases[g]-none}")
        self.assertEqual(run.stdout, "git\n", run.stderr)


if __name__ == "__main__":
    unittest.main()
