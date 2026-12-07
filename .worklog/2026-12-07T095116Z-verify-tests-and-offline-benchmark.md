# Verify tests and run the offline benchmark

**Their words:**

> this repo contains a hackathon project
> i want to test and benchmark it, can you check and confirm

(Answered my scope question with: "Clone + offline rehearsal (Recommended)".)

**What I did:**

I read the README, `check`, `try-plugin`, both test modules, both benchmark scripts and the
plugin/marketplace/hook/MCP config, then ran the parts that cost nothing. `python3 -B -m unittest
discover -s tests -v` passed 10/10 in 5.5s. `./check` reported no FAIL and one WARN, which was that
`.worklog/` had no entries yet. `claude plugin validate solution` passed inside `./check`. I checked
the installed Claude Code (2.1.337.1887) still offers every flag `benchmark/compare.py` passes to it
and that `dontAsk` is a valid `--permission-mode`; all of them are present.

Because the two benchmark paths both need a local Ollama clone that did not exist, and the live one
spends the person's Claude usage, I asked them how far to go instead of deciding myself. They chose
the clone plus the offline rehearsal. I cloned `github.com/ollama/ollama` into `.demo/ollama`
(169 MB), confirmed the pinned commit `5823000c` is present, and ran `python3 -B benchmark/demo.py`.
It exited 0, reported the identical documentation edit verified in both the baseline and enabled
arms, and wrote `.demo/ollama-graph.html`. I then checked that export really holds the three
synthetic decisions, both speakers, the role and the retired state, and confirmed `.demo/` is
gitignored so none of it would be pushed.

I did not run `benchmark/compare.py`, so the live model-backed recall, latency and token numbers in
the README remain unmeasured on this machine. No repo files were changed.

**Files changed:** none tracked. Untracked and gitignored: `.demo/ollama/`, `.demo/ollama-graph.html`.
This log entry is the only addition.

**Where it stands:** Done for the scope they picked. The offline suite, `./check` and the offline
rehearsal all pass. Waiting for them if they want the live paired benchmark run, which needs a model
ID and consumes ordinary Claude usage.
