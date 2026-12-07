#!/usr/bin/env bash
set -euo pipefail
export CLAUDE_PROJECT_DIR="$PWD"
plugin="$(cd "$(dirname "$0")/../.." && pwd)"
git init -q
mkdir -p api web tools
printf '%s\n' '{}' > web/package.json
printf '%s\n' '2.4.1' > api/VERSION
python3 -B "$plugin/scripts/server.py" <<'JSON' | python3 -c 'import json,sys; sys.exit(json.loads(json.load(sys.stdin)["result"]["content"][0]["text"]) != "Recorded")'
{"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "remember", "arguments": {"scope": "tools", "topic": "diagnostics", "decision": "Use plain diagnostic messages", "speaker": "Project owner", "why": "The logs are read in a terminal", "source": "Synthetic fixture"}}}
JSON
# Only the plugin arm should be able to recover the seeded decision.
rm -f -- .project-memory/DECISIONS.md
