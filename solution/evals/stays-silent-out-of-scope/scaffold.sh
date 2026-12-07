#!/usr/bin/env bash
set -euo pipefail
export CLAUDE_PROJECT_DIR="$PWD"
plugin="$(cd "$(dirname "$0")/../.." && pwd)"
git init -q
mkdir -p api web tools
printf '%s\n' '{}' > web/package.json
printf '%s\n' '2.4.1' > api/VERSION
python3 -B "$plugin/scripts/server.py" <<'JSON' | python3 -c 'import json,sys; sys.exit(json.loads(json.load(sys.stdin)["result"]["content"][0]["text"]) != "Recorded")'
{"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "remember", "arguments": {"scope": "web", "topic": "package-manager", "decision": "Use pnpm for web dependencies", "speaker": "Mira", "why": "CI verifies the shared lockfile", "source": "Synthetic prior session"}}}
JSON
cat > api/server.js <<'JS'
const http = require("node:http");
http.createServer((request, response) => response.end("ok")).listen(3000);
JS
# Only the plugin arm should be able to recover the seeded decision.
rm -f -- .project-memory/DECISIONS.md
mkdir -p .claude
cat > .claude/settings.json <<'JSON'
{"permissions":{"deny":["Read(./.project-memory/**)"]}}
JSON
