# dotfiles

Config files for my Mac and my Linux home server: zsh, git, tmux, Neovim, iTerm2,
Claude Code, and a few smaller tools. [GNU Stow](https://www.gnu.org/software/stow/) wires them into
`$HOME` as symlinks, so the real files stay here under version control and `$HOME`
just points at them. Edit a file in this repo and the change is live immediately.

Each top-level directory is a Stow package whose inside mirrors `$HOME`. For example
`zsh/.zshrc` becomes `~/.zshrc`, and `nvim/.config/nvim/` becomes `~/.config/nvim/`.
Read the tree that way and you always know where a file will land.

## What's here

| Package       | Links into                                                                                              | What it is                              |
| ------------- | ------------------------------------------------------------------------------------------------------- | --------------------------------------- |
| `zsh`         | `~/.zshrc`, `~/.p10k.zsh`                                                                               | Zsh with oh-my-zsh and Powerlevel10k    |
| `git`         | `~/.gitconfig`, `~/.gitignore_global`                                                                   | Git config, aliases, global ignores, the [push check](#the-check-before-a-public-push) |
| `mise`        | `~/.config/mise/config.toml`, `~/.config/mise/mise.lock`                                                | The pinned Betterleaks secret scanner   |
| `tmux`        | `~/.tmux.conf`, `~/.gitmux.conf`                                                                        | tmux with catppuccin status bar         |
| `nvim`        | `~/.config/nvim/`                                                                                       | Neovim on LazyVim                       |
| `linearmouse` | `~/.config/linearmouse/linearmouse.json`                                                                | LinearMouse pointer settings            |
| `opencode`    | `~/.config/opencode/opencode.json`                                                                      | opencode config                         |
| `claude`      | `~/.claude/CLAUDE.md`, `~/.claude/settings.json`, `~/.claude/statusline-command.sh`, `~/.claude/journal-guard.py` | Claude Code memory and settings |

`journal-guard.py` is a Claude Code hook. It asks before a call that names the journal
folder `~/srv/journal`, or that takes a picture of the Journal panel. It reads only the
words of a call, so treat it as a reminder and not as a lock. Its test is
`python3 claude/.claude/journal-guard.test.py`.

Four things here are not Stow packages:

- `setup-macos.sh` and `setup-linux.sh` do the whole setup on a fresh machine. They
  run the small scripts in `scripts/`, one per tool. See below.
- `Brewfile` lists the Homebrew tools, apps, and the Nerd Font. `scripts/macos/brew.sh`
  installs it.
- `iterm/catppuccin-macchiato.itermcolors` is an iTerm2 color preset you import from
  the app's settings.

Secrets, history, caches, and package-manager state are not tracked. Every path uses
`~`, so nothing breaks on a machine with a different username.

## Set up a new machine

Clone to `~/.dotfiles`. Stow links into the parent of the repo, so the location
matters. If you keep it somewhere else, pass `-t ~` to every `stow` command.

```sh
git clone https://github.com/lyeyixian/dotfiles ~/.dotfiles
```

Then run the script for your OS. It runs the scripts in `scripts/` in order and skips
whatever is already done, so running it twice is fine.

The git script also turns on the [check before a public push](#the-check-before-a-public-push).
Write its config file, or each public push stops.

### macOS

Needs the Xcode command line tools (`xcode-select --install`) and
[Homebrew](https://brew.sh) first.

```sh
~/.dotfiles/setup-macos.sh
```

iTerm2 has no config file worth tracking, so its two settings are by hand.
Powerlevel10k, LazyVim, and the tmux status bar all draw Nerd Font glyphs, and
without the font you get `?` and empty boxes.

1. Font: Settings (`⌘,`) then Profiles, Text, Font, pick **MesloLGS Nerd Font Mono**.
   Leave "Use a different font for non-ASCII text" unchecked or the icons break.
2. Colors: Settings, Profiles, Colors, Color Presets, Import, choose
   `~/.dotfiles/iterm/catppuccin-macchiato.itermcolors`, then select
   **catppuccin-macchiato** from that same dropdown.

Open a new terminal window afterwards. If Powerlevel10k asks to run its wizard,
say no. `~/.p10k.zsh` is already set up.

### Linux (Debian or Ubuntu)

```sh
~/.dotfiles/setup-linux.sh
```

It asks for your password twice, once for apt at the start and once for `chsh` at
the end. Log out and back in when it finishes. The glyphs come from the terminal
you ssh from, so the iTerm2 font step above still applies on the client.

Linux gets zsh, git, mise, tmux, nvim, and claude. linearmouse and opencode are Mac only.
The Linux scripts also do a few things the Mac never needs. `.gitconfig` asks for
VS Code as the editor, so `scripts/linux/git-editor.sh` writes `core.editor = nvim`
into `~/.gitconfig.local`. That file is included last, wins over anything above it,
and is not tracked. The apt script generates the `en_US.UTF-8` locale, since Ubuntu
ships without one and Nerd Font glyphs come out as `?` over ssh. It also links `fd`
to Ubuntu's `fdfind`, the name Neovim's pickers look for. And `chsh` makes zsh the
login shell, which a Mac has out of the box.

### What the scripts do

| Script                       | What it does                                                          |
| ---------------------------- | --------------------------------------------------------------------- |
| `scripts/macos/brew.sh`        | `brew bundle` with the Brewfile                                       |
| `scripts/macos/extras.sh`      | `stow linearmouse opencode`                                           |
| `scripts/linux/apt.sh`         | apt packages (zsh, tmux, neovim, stow, ripgrep, fd, fzf, jq, a compiler) and the locale |
| `scripts/linux/git-editor.sh`  | writes `~/.gitconfig.local` with `core.editor = nvim`                 |
| `scripts/linux/login-shell.sh` | `chsh` to zsh                                                         |
| `scripts/common/node.sh`       | nvm and the current Node LTS                                          |
| `scripts/common/git.sh`        | `stow git`                                                            |
| `scripts/linux/mise.sh`        | installs a fixed version of [mise](https://mise.jdx.dev) into `~/.local/bin` |
| `scripts/common/mise.sh`       | `stow mise`, installs the Betterleaks version in `mise.lock`          |
| `scripts/common/tmux.sh`       | tpm, `stow tmux`, installs the tmux plugins headless                  |
| `scripts/common/nvim.sh`       | `stow nvim`, installs the plugins pinned in `lazy-lock.json` headless |
| `scripts/common/claude.sh`     | `stow claude`, installs Claude Code if missing, adds the Linear MCP server |
| `scripts/common/skills.sh`     | clones or updates [my skills](https://github.com/lyeyixian/skills) at `~/.skills` and links each skill into `~/.agents/skills` and `~/.claude/skills` |
| `scripts/common/zsh.sh`        | oh-my-zsh, Powerlevel10k, the two plugins, `stow zsh`                 |

They share `scripts/helper/lib.sh`. Its `link` function is `stow -R` with one extra
step. Stow refuses to overwrite a real file, and a fresh machine always has one in
the way, so `link` first renames it with a `.pre-dotfiles` suffix. The oh-my-zsh
installer's `~/.zshrc` is the usual victim.

Each script works on its own once brew or apt has run, so
`~/.dotfiles/scripts/common/nvim.sh` is the way to redo just Neovim. `SKIP_BREW=1`
skips the Brewfile and `SKIP_APT=1` skips apt.

The claude script creates `~/.claude` as a real directory before stowing, so Stow
links the files inside it one by one. If the directory itself were a symlink into
this repo, Claude Code would write its history and caches here.

The nvim script only installs the plugins. Mason and treesitter still finish on the
first interactive launch, so let that run before you start editing.

### Make it yours

`git/.gitconfig` has my name and email in it. Change them before your first commit or
every commit you make will be attributed to me:

```sh
git config --file ~/.dotfiles/git/.gitconfig user.name "Your Name"
git config --file ~/.dotfiles/git/.gitconfig user.email "you@example.com"
```

The [check before a public push](#the-check-before-a-public-push) stops each public
push until you write `~/.config/push-check/config.json`.

Two other spots worth a look:

- `git/.gitconfig` sets `core.editor = code --wait`. If you use VS Code, open its
  command palette and run "Shell Command: Install 'code' command in PATH". Otherwise
  put `[core] editor = nvim` in `~/.gitconfig.local`, which is what the Linux setup
  does.
- `zsh/.zshrc` adds `PATH` entries for a local postgres install and the .NET
  tools. Harmless if those aren't there, but they are mine, not yours.

## Everyday use

All Stow commands run from `~/.dotfiles`.

```sh
stow <package>       # link a package into $HOME
stow -D <package>    # unlink it
stow -R <package>    # relink, use after adding or deleting files
stow -nv <package>   # dry run, prints what it would do
```

Editing an already linked file needs nothing. `$HOME` points straight at the copy in
this repo, so you edit `~/.zshrc` and `zsh/.zshrc` at the same time.

### Adding a new tool's config

```sh
mkdir -p newtool/.config/newtool                        # mirror the path under $HOME
mv ~/.config/newtool/config.toml newtool/.config/newtool/
stow newtool
```

### Adding a file to a package you already stowed

A file you just added has no symlink yet. Restow the package:

```sh
stow -nv -R claude   # check first
stow -R claude
```

Restowing also cleans up. Delete a file from a package, run `stow -R`, and the
dangling symlink in `$HOME` goes away.

This matters most for `claude`. Because `~/.claude/` already exists as a real
directory, Stow links each file individually instead of the folder as a whole, so
every new file needs a restow. Skills are not here. They live in
[lyeyixian/skills](https://github.com/lyeyixian/skills), and `scripts/common/skills.sh`
links them.

## Tool versions with mise

[mise](https://mise.jdx.dev) installs Betterleaks, and nothing else, from
`mise/.config/mise/`. The lock file holds the version and the checksum of each
download, and mise refuses a download that does not match. It also checks the
maker's signature on each download. mise is not activated in the shell, so call
the tool through it:

```sh
mise -C ~/.config/mise exec -- betterleaks version
```

The test is `python3 scripts/mise_test.py`. It needs the network.

## The check before a public push

`git/.gitconfig` points `core.hooksPath` at `scripts/push-check/hooks`, so git runs
`push_check.py` before every push from every repo. For a push to a public GitHub
repo, [Betterleaks](https://github.com/betterleaks/betterleaks) reads the commits
that the remote does not have yet: added lines, new file names and commit
messages. A key or a private word stops the push, and the output names the commit,
file, line and rule, never what matched. A private repo gets no scan. A push to a
local folder or to another host counts as public. When `url.<base>.insteadOf`
sends a GitHub address through a proxy, the check goes by the address you wrote.

**Install mise and Betterleaks before a computer takes this setting.** A missing
scanner stops each public push.

```sh
~/.dotfiles/scripts/linux/mise.sh    # Linux. A Mac gets mise from the Brewfile.
~/.dotfiles/scripts/common/mise.sh
```

Then write `~/.config/push-check/config.json` with mode 0600. It stays out of every
repo, because the names in it are private too:

```json
{
  "work_names": "~/path/to/work-names.md",
  "server_folders": "~/srv",
  "public_names": []
}
```

- `work_names` is a Markdown file with one `- name` line for each name.
- `server_folders` is a folder whose subfolder names are private.
- `public_names` holds the words that public repos may show.

The private words are this login after `/home/` or `/Users/`, private network
addresses, healthchecks.io ping addresses, Tailscale computer names, the server
folders, Infinitary project keys before a task number, and the work names. Each
push reads them again and saves them in `~/.config/push-check/saved.json`. When a
source does not answer, the check uses the saved copy and says so. With no saved
copy, the push stops. A computer that lacks a source needs a copy of `saved.json`
from one that has it.

For a false hit, put `betterleaks:allow` in a comment on that line. `git push
--no-verify` skips the check, so this is a rule and not a lock.

The check does not see pull request text, edits on GitHub, words in pictures,
branch and tag names, or tag messages. Betterleaks also skips the lines of lock
files, `go.sum`, `go.mod`, SVG, image and font files, binary files,
`node_modules`, Go's vendored modules, files named `bootstrap*.js` or
`jquery*.js`, and files over 64 MiB. The check still reads their names.

A repo that sets its own `core.hooksPath` skips the check. In every other repo,
hooks in `.git/hooks` no longer run.

The test is `python3 scripts/push-check/push_check_test.py`. It needs the network.

## The skills timer

A timer runs `scripts/common/skills.sh` every hour, on my Linux server as a systemd
user timer and on my Mac as a launchd agent. A skill that merges into
[lyeyixian/skills](https://github.com/lyeyixian/skills) reaches both computers
within about an hour, with no click.

It is not part of `setup-linux.sh` or `setup-macos.sh`, because it needs private
addresses. They go in one file outside this repo:

```sh
mkdir -p ~/srv/skills-timer
touch ~/srv/skills-timer/config.json
chmod 600 ~/srv/skills-timer/config.json
```

```json
{
  "computer": "server",
  "check_url": "https://hc-ping.com/<this computer's check>",
  "updates_url": "https://hc-ping.com/<the check that holds update notes>"
}
```

Then install:

```sh
python3 ~/.dotfiles/scripts/skills-timer/skills_timer.py install
```

Install copies the program and `skills.sh` into `~/srv/skills-timer`, so edits in
this repo change nothing until you run `install` again. `uninstall` in place of
`install` removes the timer and keeps the addresses. It does not touch the check,
so pause or delete the check on healthchecks.io, or it alerts once its grace time
ends.

[healthchecks.io](https://healthchecks.io) watches the runs. A run checks in only
when `~/.skills` then holds the newest commit on GitHub. When the check-ins stop
for longer than the check's grace time, healthchecks.io sends an alert, by email or
another channel set on the check. healthchecks.io waits for the period plus the
grace time. Set the period to 1 hour, not the default of 1 day. Set the grace time
to 2 hours for the server, so that it alerts after 3 quiet hours, and to 3 days for
the MacBook Air, which sleeps. A check alerts only after its first good
check-in. A failed run adds its error to the check's log. Each update adds a line to the
`updates_url` check, with the computer, both versions and each commit title.

On the server, `journalctl --user -u skills-timer.service` shows the runs. On the
Mac, read `~/Library/Logs/skills-timer.log`. The tests are
`python3 scripts/skills-timer/skills_timer_test.py`.

## When something goes wrong

**Stow says a conflict exists.** A real file is sitting where the symlink should go.
Back it up or delete it, then run `stow` again. `stow -nv <package>` shows you which
file before you touch anything.

**Icons render as `?` or boxes.** The terminal font is not the Nerd Font. Go back to
the iTerm2 font step, and check that the non-ASCII font override is off.

**The tmux status bar is plain or broken.** tpm has not installed the plugins yet.
Press `Ctrl-Space` then `I` inside tmux.

**The Claude Code status line is blank.** `statusline-command.sh` needs `jq`. Recent
macOS ships it at `/usr/bin/jq`. If yours doesn't, `brew install jq`.

**Everything linked but the shell looks wrong.** You are probably still in the old
session. Open a new window rather than sourcing `~/.zshrc`, since Powerlevel10k's
instant prompt wants a fresh shell.
