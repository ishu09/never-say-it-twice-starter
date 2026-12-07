# Start the live paired benchmark (1 pair)

**Their words:**

> run it

**What I did:**

They took up the smoke test I offered at the end of my last reply, so I launched
`python3 -B benchmark/compare.py --model claude-opus-5 --pairs 1 --output .demo/live-run-1` in the
background, with stdout and stderr going to `.demo/live-run-1.log`. That is four nested Claude Code
sessions: a teach-and-edit turn and a recall turn for each of the baseline and plugin arms, billed
to their ordinary Claude usage. The runner makes its own temporary Ollama clones from `.demo/ollama`
at the pinned commit, so nothing in this checkout is touched.

It was still running when I wrote this entry, so I have no results yet and have not seen whether the
plugin arm recovers the review label. I have not read or reported any numbers.

**Files changed:** none tracked. The run will write the gitignored `.demo/live-run-1/`
(`protocol.json`, `turns.csv`, `summary.md`) and `.demo/live-run-1.log`. This log entry is the only
addition.

**Where it stands:** Not finished. The live run is in flight in the background; I report its result
in my next reply.
