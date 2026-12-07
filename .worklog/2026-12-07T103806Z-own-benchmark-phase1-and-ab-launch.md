# Built our own benchmark; found why compare.py hangs

**Their words:**

> forget compare.py can we do a benchmark ourself of plugin independent to what it says verify if it
> does what it's supposed to do and if it improves or degrades the quality, token consumption etc
> when used vs when it's not used

**What I did:**

First I finished the diagnosis that was already in flight, because I needed a working nested
invocation for our own harness. The bisect named the culprit: `--setting-sources project,local`
hangs the nested CLI on this machine, while every other variant returned in 13 to 21 seconds. That,
on top of my wrong model ID, is why both `benchmark/compare.py` runs failed. I am leaving
`compare.py` alone as they asked.

Dropping that flag would have let their global rules and roughly twenty MCP servers leak into the
measurement, so instead I isolated each nested session with a throwaway `CLAUDE_CONFIG_DIR`, a
stripped environment, and stdin closed. A trivial prompt then cost 70,116 cache-creation tokens
without the plugin and 71,972 with it, so the plugin's fixed per-session overhead is about 1,856
tokens.

Then I wrote my own probes, in `/tmp/nsit-bench` outside their repo so nothing lands in the hand-in.
Phase 1 is deterministic and drives the hook and MCP scripts directly. It confirmed the four MCP
tools, correct scoping (recall fires under `web/`, stays silent in `api/` and the root, for both Bash
and file tools), and a compact one-line injection of about 20 tokens. I also pushed the enforcement
matcher harder than their own tests do: of eleven spellings of a banned command, six were denied and
five got through (`NODE_ENV=x npm install`, `(npm install)`, `bash -c 'npm install'`,
`/usr/bin/env npm install`, and `npx npm install`, the last arguably correct). The README does admit
wrappers and substitutions are out of scope, so these are disclosed limits, not surprises.

I read `hook.py` and the skill to see how capture is prompted, so my teaching prompt could stay
natural instead of naming the `remember` tool, which would have rigged the result. Then I launched
the model-backed A/B in the background: five pairs of baseline against plugin, each pair a teaching
session with a random two-word label and a small file edit, followed by a genuinely fresh session
asking for the label, plus three no-decision control pairs to separate pure overhead from benefit.
It records exact recall, whether the edit landed, whether the label leaked into the file, whether
capture reached SQLite, whether the baseline wrote its own CLAUDE.md, latency, and all four token
categories. It was still running when I wrote this entry, so I have no A/B numbers yet.

**Files changed:** none in their repo. My harness is `/tmp/nsit-bench/{phase1.py,probe3.py,bench.py}`
with results under `/tmp/nsit-bench/results/`. This log entry is the only addition.

**Where it stands:** Not finished. Phase 1 is done and passed; the model-backed A/B is in flight and
I report its numbers in my next reply.
