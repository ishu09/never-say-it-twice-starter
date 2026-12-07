# Project Memory for Claude Code

Tell Claude that the web team uses pnpm because CI verifies its lockfile. On a later edit under `web/`, the plugin can bring back the decision, rationale, speaker, date and source. If the team changes tools, the new decision can replace the old one under the same topic.

## Demo on the Ollama contributor guide

[Watch the captioned demo (MP4)](docs/demo/ollama-demo.mp4)

In this manual Codex trial, Mira chose `hackathon challenge` as a PR label during a documentation edit. The label stayed out of the guide. In fresh chats, the baseline recovered zero of the three requested details. The plugin recovered the label, Mira’s name and the reason release reviewers use it. This was one paired trial.

![Fresh-chat answers from the baseline and plugin checkouts](docs/demo/recall.png)

The initial graph shows the decision’s scope, source, timestamp and rationale. Mira later changed the label to `release triage`. The plugin replaced the decision under the same topic, and a fresh chat returned the updated label and rationale. The revision retained Mira’s name and omitted her earlier role.

<details>
<summary>See the capture, graph, correction and final recall</summary>

**Capture during the edit**

![Codex records the label while editing the contributor guide](docs/demo/capture.png)

**Original decision graph**

![Graph connecting the initial label to its source, rationale, actor and docs scope](docs/demo/decision-graph.png)

**Correction during a PR-title request**

![Mira changes the label and explains the new release queue](docs/demo/correction.png)

**Recall in a later chat**

![Codex retrieves release triage, Mira and the new rationale](docs/demo/corrected-recall.png)

</details>

## Run from a checkout

Requires Git, Python 3.9+ and Claude Code on macOS or Linux. From the repository root, run the following against a separate project.

```sh
./try-plugin /absolute/path/to/your/project
```

In Claude Code, run `/plugin install never-say-it-twice --marketplace ishu09/never-say-it-twice-starter`. The plugin configuration lives in `solution/.claude-plugin/plugin.json`, `solution/hooks/hooks.json` and `solution/.mcp.json`.

## How a decision moves through the project

- **Capture.** The session and prompt hooks ask the running Claude session to recognize agreements and save concise facts with the local MCP tool `remember`. The user can speak naturally. The saved record carries a stable topic, scope, source, speaker, UTC timestamp and rationale. Capture depends on Claude invoking the tool.
- **Recall.** Before a file tool or Bash command, the hook retrieves records for the target directory and its ancestors. A task keyword can further restrict delivery. Explicit paths in a user prompt can also trigger recall.
- **Expiry.** A marker file or a Git tag reachable from HEAD ends a temporary rule. A missing anchor marks a decision stale. These transitions persist in this checkout. The inventory tool shows the status, and a confirmed decision can be recorded again with an updated anchor. Claude can explicitly retire a rule when the ending condition needs human interpretation.
- **Recovery.** After a Bash failure, the hook asks Claude to verify a successful alternative before storing the lesson. A one-day pending marker stores a session digest and timestamp. The next successful Bash call in that session prompts Claude to check that both commands attempted the same task. Raw stderr and command arguments are never copied into memory by the failure hook.
- **Maintenance.** A transaction replaces the entry with the same scope and topic. Replaying identical input preserves its original timestamp and violation count. Claude is prompted to update the original line when a user corrects a hand-written instruction.
- **Enforcement.** The Bash hook counts attempts against an explicit command prefix. The first attempt receives context and may execute. The second receives a Claude Code permission denial. A scoped `CLAUDE.md` line such as “Never run `npm install`.” also activates enforcement directly. The hook rereads the file on each attempt. Removing the prohibition lifts that guard.

## Storage, privacy and network

The plugin keeps records in `.project-memory/memory.sqlite3` in the target Git working tree (working directory outside Git). SQLite may briefly create a transaction journal there. Database access uses local Python and Git subprocesses. No pip install, API key, telemetry or additional model call is required. Claude Code uses its ordinary model connection and receives selected project context, tool inputs and tool results.

Every remembered text field passes a size and credential-pattern check. The writer also rejects substrings matching parsed values in regular `.env*` files in the root and specified scope. Those values are examined in process. Secret detection is heuristic. Indirect disclosures, arbitrary unmarked secrets and complex dotenv syntax can elude it. Keep credentials out of decisions and review records before sharing the database.

Inspect the durable records from the target project with `sqlite3 -header -column .project-memory/memory.sqlite3 'SELECT scope,topic,state,data,recorded,misses FROM rules'`. The MCP inventory returns compact metadata. Written-file guards retain only a digest and an attempt count. To reset memory, remove the memory directory while the project session is closed.

## Verification and short demo

Run `python3 -B -m unittest discover -s tests -v` and `./check` from this checkout. The tests drive MCP and hook subprocesses in disposable Git projects. They exercise persistence across processes independently of a Claude account.

For a live demo, use a small project of your own. In a first session explain a scoped convention, name the person and reason, and ask Claude what it recorded. Start a fresh session and compare editing a sibling folder with editing the governed file. Inspect the database. Demonstrate a repeat denial with a harmless command, then ship the marker or correct the source instruction and try again.

The command matcher covers literal program and argument prefixes and common shell chains with literal cd. Wrappers, substitutions, shell scripts and complex control flow require separate rules or stronger sandboxing. The plugin is a workflow guard for ordinary tool calls. Each linked worktree has its own memory.

## Development record

Codex implemented this independent version from the public starter. The first verification exercised five storage and hook scenarios. Subsequent checks added direct enforcement from existing instructions, Git-tag expiry and session-specific recovery. The installed Claude Code CLI discovered the plugin and read its hooks through the starter launcher. Interactive model behavior still needs verification with an authenticated account.

## Decision graph

Ask “Which web decisions did Mira make as build lead, and why?” The local MCP tool `decision_graph` accepts exact filters such as `{"speaker":"Mira","role":"Build lead","scope":"web"}` and returns typed nodes and edges for the 25 most recently recorded matches. A truncation flag signals when to narrow the filters. An actor's role is attached to their contribution to a specific decision. The decision links to its project, scope, source, UTC recording time and any known agreement date, anchor, task or expiry marker. The rationale and lifecycle state are properties of the decision.

Each database has a generated project ID. The graph projects the current SQLite records, including previously saved decisions. A role or original agreement date is optional and must be supported by evidence. Revisions replace the current decision. Active decisions are the default, and expired, stale or retired records can be queried explicitly. The graph runs locally with SQLite JSON functions.

## Local graph for a demo recording

From this checkout, export a snapshot of a project that already has recorded decisions. Open the resulting HTML in any modern browser. Search for a person or role, filter by lifecycle, and select a decision to see its connected records, source and rationale. Export again after a session to capture changes. The single HTML file embeds the exported project memory, so review it before sharing.

```sh
python3 -B solution/scripts/view.py /path/to/project graph.html
```

For a reproducible Ollama demonstration, clone the source once and run the offline rehearsal. The pinned revision must exist in the source clone. The rehearsal edits disposable local clones and exports three clearly synthetic decisions. The default output is `.demo/ollama-graph.html`. Internet access is used by git to fetch the public repository.

```sh
mkdir -p .demo
git clone https://github.com/ollama/ollama.git .demo/ollama
python3 -B benchmark/demo.py
```

## Paired A/B benchmark on Ollama

```sh
python3 -B benchmark/compare.py --model YOUR_EXACT_CLAUDE_MODEL_ID --pairs 3 --output .demo/live-run-1
```

The live runner requires authenticated Claude Code and consumes ordinary Claude usage. It creates two fresh temporary clones per pair from pinned Ollama commit `5823000cfc7ce4f4d30b291503eeedd0441a9510`. Both arms receive the same decision, a random review label and an identical task in `docs/development.md`. The runner checks the actual edit, starts a new Claude process and asks for the label. Personal auto-memory and session persistence are disabled. The enabled arm loads the plugin. Order alternates by pair to reduce ordering effects.

Results include a Markdown comparison table, the commit/model/CLI protocol and per-turn CSV with uncached input, cache creation, cache reads, output tokens, exact recall correctness and end-to-end response latency. Timing starts at process launch and ends at the completed answer. Failed recalls count against accuracy. Their times appear in reply latency and are excluded from time to a correct reply. Capture and recall token counts are both reported so the cost of learning remains visible. An incomplete pair leaves partial CSV data and produces no summary. Run outside a parent project with inherited Claude customization for comparable conditions.

The offline rehearsal directly scripts the decision write and reads the hook output. It verifies isolation and the graph export. Only the authenticated live runner measures model recall, latency and token use.

## Use project memory in Codex

From this repository root, register the local marketplace and install the plugin:

```sh
codex plugin marketplace add .
codex plugin add never-say-it-twice@never-say-it-twice
```

Open a fresh local Codex chat in the target project. State a convention in ordinary conversation, such as “Mira chose copper fern for docs reviews because the release team filters on that label.” The bundled project-decisions skill guides Codex to save durable agreements as it works. In a second chat in the same project, ask “Which label did we settle on, and why?” Capture and retrieval depend on the model recognizing the decision and on the local tools being permitted. Approve the local tool when prompted. The server binds to the absolute workspace supplied on its first tool call. Use a fresh session to switch projects. To uninstall, run `codex plugin remove never-say-it-twice@never-say-it-twice`.

### Run the Ollama benchmark with Codex

Use the starter repository as the working directory. The source checkout in `.demo/ollama` is reused for every pair. The runner creates temporary clones and opens fresh Codex CLI sessions for you. Install the local Codex plugin first. With an authenticated Codex CLI, run:

```sh
python3 -B benchmark/compare.py --backend codex --model gpt-6.2-sol --pairs 3 --output .demo/codex-run-1
```

Choose a new output directory for each run. Three pairs use twelve model turns. Both arms ignore user config and disable Codex memories. The baseline disables plugins, and the treatment configures the local project-memory marketplace. In this experiment Codex receives the convention during a documentation edit. The recall question in the next process uses ordinary language. `summary.md` compares exact recall, response time, and tokens. `turns.csv` includes the cost of the teaching edit. Codex reports cached input within total input, so the runner subtracts cached reads to calculate uncached input. Report the model and number of pairs alongside results.
