#!/usr/bin/env bash
# Loads this repo as an opencode 2.x plugin in a scratch home and checks the skills, agents, commands, the plugins' bin/ on PATH
# and the handover nudge against a fake model server. Needs opencode 2.x and python3; never touches the real opencode config.
# Usage: opencode/test/load.sh
set -u

here="$(cd "$(dirname "$0")" && pwd -P)"
root="$(cd "$here/../.." && pwd -P)"
opencode="${OPENCODE:-$(command -v opencode || echo "$HOME/.opencode/bin/opencode")}"
fail=0
check() {
  if [ "$1" = ok ]; then echo "ok    $2"; else echo "FAIL  $2"; fail=1; fi
}

scratch="$(mktemp -d)"
pids=()
trap 'kill "${pids[@]}" 2>/dev/null; rm -rf "${scratch:?}"' EXIT

free_port() { python3 -I -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])'; }
fake_port="$(free_port)"
serve_port="$(free_port)"

export HOME="$scratch/home" XDG_CONFIG_HOME="$scratch/home/.config" XDG_DATA_HOME="$scratch/home/.local/share"
export XDG_STATE_HOME="$scratch/home/.local/state" XDG_CACHE_HOME="$scratch/home/.cache"
export OPENCODE_DISABLE_CLAUDE_CODE_SKILLS=1
unset HANDOVER_PERCENT
mkdir -p "$XDG_CONFIG_HOME/opencode/agents" "$XDG_DATA_HOME" "$XDG_STATE_HOME" "$XDG_CACHE_HOME" "$scratch/proj"
cat >"$XDG_CONFIG_HOME/opencode/opencode.jsonc" <<EOF
{
  "plugins": [{ "package": "$root", "options": { "omitInstructions": ["reader"] } }],
  "provider": {
    "fake": {
      "npm": "@ai-sdk/openai-compatible",
      "options": { "baseURL": "http://127.0.0.1:$fake_port/v1" },
      "models": { "m": { "limit": { "context": 100000, "output": 100 } } }
    }
  }
}
EOF
echo "GLOBAL-INSTRUCTIONS-MARKER" >"$XDG_CONFIG_HOME/opencode/AGENTS.md"
printf -- '---\ndescription: Test reader\nmode: subagent\n---\nREADER-PROMPT-MARKER\n' >"$XDG_CONFIG_HOME/opencode/agents/reader.md"

"$opencode" serve --port "$serve_port" >"$scratch/serve.log" 2>&1 </dev/null &
pids+=($!)
disown
password=""
for _ in $(seq 1 60); do
  password="$(sed -n 's/.*server password \([^ ]*\).*/\1/p' "$scratch/serve.log" | head -1)"
  [ -n "$password" ] && break
  sleep 0.5
done
api() { curl -s -u "opencode:$password" "http://127.0.0.1:$serve_port/api/$1?directory=$scratch/proj"; }
for _ in $(seq 1 30); do
  api skill >"$scratch/skill.json"
  python3 -I -c 'import json,sys; sys.exit(0 if json.load(open(sys.argv[1]))["data"] else 1)' "$scratch/skill.json" 2>/dev/null && break
  sleep 1
done
api agent >"$scratch/agent.json"
api command >"$scratch/command.json"

python3 -I - "$root" "$scratch" <<'EOF' || fail=1
import json, os, sys
root, scratch = sys.argv[1], sys.argv[2]
load = lambda name: json.load(open(os.path.join(scratch, name)))["data"]
skills = {s["id"]: s for s in load("skill.json")}
agents = {a["id"]: a for a in load("agent.json")}
commands = {c["name"] for c in load("command.json")}
fail = False
def check(ok, what):
    global fail
    print(("ok    " if ok else "FAIL  ") + what)
    fail |= not ok
excluded = {"orchestrate"}
for plugin in ("work", "writing", "diagram"):
    for name in sorted(os.listdir(os.path.join(root, "plugins", plugin, "skills"))):
        if name in excluded:
            check(name not in skills, f"skill {name} is left out")
            continue
        skill = skills.get(name)
        check(skill is not None and skill["path"].startswith(root), f"skill {name} registered from this repo")
        check(skill is not None and "${CLAUDE_SKILL_DIR}" not in skill["content"], f"skill {name} has its folder expanded")
for name in ("slop-grader", "diagram-grader"):
    agent = agents.get(name, {})
    rules = agent.get("permissions", [])
    check(agent.get("mode") == "subagent", f"agent {name} is a subagent")
    check({"action": "*", "resource": "*", "effect": "deny"} in rules and not any(r["action"] == "edit" and r["effect"] == "allow" for r in rules), f"agent {name} cannot edit")
for name in ("grill", "handover", "pr", "spawn", "diagram", "motion"):
    check(name in commands, f"command /{name}")
sys.exit(1 if fail else 0)
EOF
kill "${pids[0]}" 2>/dev/null

printf '[{"name": "shell", "arguments": {"command": "command -v work-msg slop-lint diagram-lint"}}, {"name": "subagent", "arguments": {"agent": "reader", "description": "read", "prompt": "read"}}]\n' >"$scratch/calls.json"
FAKE_PROMPT_TOKENS=50000 python3 -I "$here/fake-openai.py" "$fake_port" "$scratch/requests.jsonl" "$scratch/calls.json" >/dev/null 2>&1 &
pids+=($!)
disown
sleep 1
if (cd "$scratch/proj" && timeout 120 "$opencode" run --standalone --auto -m fake/m "hi" >"$scratch/run.out" 2>&1 </dev/null); then
  check ok "opencode run with the fake model"
else
  check no "opencode run with the fake model"
fi
sleep 2

python3 -I - "$root" "$scratch/requests.jsonl" <<'EOF' || fail=1
import json, sys
root, path = sys.argv[1], sys.argv[2]
requests = [json.loads(line)["body"] for line in open(path)]
def system_of(r):
    return " ".join(m["content"] for m in r["messages"] if m["role"] == "system" and isinstance(m["content"], str))
reader = [r for r in requests if "READER-PROMPT-MARKER" in system_of(r)]
main = [r for r in requests if r not in reader and any(m["role"] == "user" and "hi" == m["content"] for m in r.get("messages", []) if isinstance(m.get("content"), str))]
fail = False
def check(ok, what):
    global fail
    print(("ok    " if ok else "FAIL  ") + what)
    fail |= not ok
system = " ".join(m["content"] for r in main[:1] for m in r["messages"] if m["role"] == "system" and isinstance(m["content"], str))
for name in ("slop-check", "handover", "prose-rules"):
    check(name in system, f"skill catalog lists {name}")
tool_out = " ".join(m["content"] if isinstance(m["content"], str) else json.dumps(m["content"]) for r in requests for m in r.get("messages", []) if m["role"] == "tool")
for tool, plugin in (("work-msg", "work"), ("slop-lint", "writing"), ("diagram-lint", "diagram")):
    check(f"{root}/plugins/{plugin}/bin/{tool}" in tool_out, f"{tool} is on PATH from the plugin")
check(bool(main) and all("GLOBAL-INSTRUCTIONS-MARKER" in system_of(r) for r in main), "the main session gets AGENTS.md")
check(bool(reader) and not any("GLOBAL-INSTRUCTIONS-MARKER" in system_of(r) for r in reader), "an agent named in omitInstructions does not")
nudges = [r for r in main if "handover skill" in json.dumps(r.get("messages", [])[-1:])]
check(len(nudges) == 1, f"one handover nudge at 50% context (saw {len(nudges)})")
sys.exit(1 if fail else 0)
EOF

[ "$fail" -eq 0 ] && echo "all opencode load checks passed"
exit "$fail"
