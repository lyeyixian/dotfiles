#!/bin/sh
# Intent: the hook asks before a call that names ~/srv/journal or journal.db, or
# pictures the Journal panel, and stays quiet otherwise. It runs against a
# made-up HOME so no check goes near a real journal.
# Run: sh claude/.claude/journal-guard.test.sh
guard=$(cd "$(dirname "$0")" && pwd)/journal-guard.sh
HOME=$(mktemp -d) || exit 1
export HOME
trap 'rm -rf "$HOME"' EXIT
mkdir -p "$HOME/srv/journal" "$HOME/srv/actual" "$HOME/repo/journal-inbox/src"
echo "made-up entry" >"$HOME/srv/journal/journal.db"
ln -s "$HOME/srv/journal" "$HOME/shortcut"
failed=0

# check <asks|lets> <label> <tool> <cwd> <tool_input JSON>
check() {
  out=$(python3 -I -c 'import json,sys; print(json.dumps({"hook_event_name":"PreToolUse","tool_name":sys.argv[1],"cwd":sys.argv[2],"tool_input":json.loads(sys.argv[3])}))' "$3" "$4" "$5" | "$guard")
  status=$?
  case $out in
    '') got=lets ;;
    *'"permissionDecision": "ask"'*) got=asks ;;
    *) got="printed $out" ;;
  esac
  if [ "$got" = "$1" ] && [ $status = 0 ]; then
    echo "ok   $1  $2"
  else
    echo "FAIL $1  $2 (got $got, exit $status)"
    failed=1
  fi
}
# sh_check <asks|lets> <command> [cwd]
sh_check() {
  check "$1" "$2" Bash "${3:-$HOME}" "$(python3 -I -c 'import json,sys; print(json.dumps({"command":sys.argv[1]}))' "$2")"
}

check asks "read the file" Read /tmp "{\"file_path\":\"$HOME/srv/journal/journal.db\"}"
check asks "path through another folder" Read "$HOME/srv/actual" '{"file_path":"../journal/journal.db"}'
check asks "read through a symlink" Read /tmp "{\"file_path\":\"$HOME/shortcut/notes\"}"
check asks "write into the folder" Write /tmp "{\"file_path\":\"$HOME/srv/journal/x\",\"content\":\"made up\"}"
check asks "search the folder" Grep /tmp "{\"pattern\":\"made\",\"path\":\"$HOME/srv/journal\"}"
check asks "search all of ~/srv" Grep /tmp "{\"pattern\":\"made\",\"path\":\"$HOME/srv\"}"
check asks "glob under ~/srv" Glob /tmp "{\"pattern\":\"**/*\",\"path\":\"$HOME/srv\"}"
check asks "glob for the file name" Glob "$HOME" '{"pattern":"**/journal.db"}'
sh_check asks 'sqlite3 ~/srv/journal/journal.db .dump' /tmp
sh_check asks 'ls "$HOME/srv/journal"' /tmp
sh_check asks 'cat ${HOME}/srv//journal/*' /tmp
sh_check asks "ssh server 'ls srv/journal'" /tmp
sh_check asks 'cp -r ~/srv /tmp/x' /tmp
sh_check asks 'rsync -a ~/srv/ backup:/x' /tmp
sh_check asks 'tar czf /tmp/a.tgz .' "$HOME/srv"
sh_check asks 'grep -r made ~/srv' /tmp
sh_check asks 'cd ~/srv && sqlite3 journal/journal.db .dump' /tmp
sh_check asks 'cd ~/srv && cat journal/*' /tmp
sh_check asks 'find ~ -name journal.db -exec cat {} +' /tmp
sh_check asks 'cat ~/srv/j*/*' /tmp
sh_check asks 'cat ~/s??/*/*' /tmp
sh_check asks 'cat ~/srv/{actual,journal}/*' /tmp
sh_check asks 'cd ~/srv; head j*/*' /tmp
sh_check asks 'cat *' "$HOME/srv/journal"
sh_check asks 'infinitary-panel-axi capture --id journal'
sh_check asks 'infinitary-panel-axi capture --id="journal"'
sh_check asks 'for p in journal; do infinitary-panel-axi capture --id "$p"; done'
sh_check asks 'infinitary-panel-axi capture --id usage; infinitary-panel-axi capture --id journal'
check asks "panel picture as a tool call" mcp__infinitary__capture_panel /tmp '{"id":"journal"}'

sh_check lets 'ls ~/srv'
sh_check lets 'ls ~/srv/actual'
sh_check lets 'ls ~/srv/actual/*'
sh_check lets 'cp -r ~/srv/actual /tmp/y'
sh_check lets 'ls ~/repo/journal-inbox/src'
sh_check lets 'cat ~/repo/journal*/README.md'
sh_check lets 'journalctl -n 5'
sh_check lets 'infinitary-panel-axi capture --id usage'
sh_check lets 'infinitary-panel-axi capture --help'
sh_check lets 'infinitary-panel-axi lint'
check lets "picture tool, another panel" mcp__infinitary__capture_panel /tmp '{"id":"usage"}'
check lets "edit a file that mentions the journal" Write "$HOME/repo" '{"file_path":"notes.md","content":"entries live in ~/srv/journal/journal.db"}'
check lets "glob for sources from home" Glob "$HOME" '{"pattern":"**/*.ts"}'

exit $failed
