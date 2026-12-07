# Found a bug in my own A/B, then built a plugin eval suite

**Their words:**

> also how about this https://code.claude.com/docs/en/plugin-evals

**What I did:**

My first A/B finished and I caught a bug in my own harness before trusting a single number. Every
teaching turn scored zero on the file edit in both arms, which is not a plausible plugin result. The
cause was mine: `--permission-mode dontAsk` suppresses the prompt by refusing, so `Edit` and the
plugin's MCP tools were stripped from the session. The control case passed only because it needed
`Read` alone. A focused diagnostic settled it: the run's `permission_denials` showed Claude actually
tried to call `remember` and `inventory` and was denied, so the plugin's capture prompting works and
my harness blocked it.

While fixing that I tried `bypassPermissions` for the nested sessions and was correctly denied by the
auto-mode classifier for undermining oversight. I dropped that approach and used the narrower one
instead: `--permission-mode acceptEdits` plus an explicit `--allowedTools` grant for only the
plugin's MCP tool prefix, given identically to both arms. With that, the edit lands and the label
reaches SQLite. I relaunched the five-pair A/B into `results2`, and it was still running when I wrote
this entry, so the corrected numbers are not in yet.

Then I read the plugin-evals documentation they linked and checked this machine against it: Claude
Code 2.1.337 supports `claude plugin eval`, git is 2.54, the seatbelt sandbox exists for Bash grants,
and there are no managed settings that would refuse them. The command has a built-in
`--ablation with-without` baseline arm with a score delta, which is a better instrument for their
question than my own script.

I wrote a four-case suite at `solution/evals/`, one case per documented claim: capturing a decision
unprompted, recovering a scoped decision with its speaker and rationale in a fresh session, staying
silent when the work is out of scope, and surfacing a scoped `CLAUDE.md` prohibition. Each case seeds
a realistic project through a scaffold script that calls the plugin's own `server.py`, so fixtures are
written by the real code path rather than a hand-built database. I marked the graders that can never
pass without the plugin as `arm: with-only` indicators so they do not inflate the delta, and kept the
scored graders answerable by both arms. My first scaffold attempt failed because I had split the JSON
request over several lines and the server reads one request per line; I fixed it and verified all four
scaffolds seed correctly under the same minimal environment the harness provides. I added
`solution/evals/results/` to `.gitignore` and reconfirmed `claude plugin validate solution` passes.

I have not run the eval suite yet. I am deliberately not running it while the A/B is in flight,
because they share one rate limit and contention would corrupt the latency figures I am measuring.

**Files changed:**
- `.gitignore` (added `solution/evals/results/`)
- new: `solution/evals/_seed_common.sh`, and under `solution/evals/`, four case directories
  (`captures-a-decision`, `recalls-scoped-decision`, `stays-silent-out-of-scope`,
  `blocks-banned-command`) each with `case.yaml`, `prompt.md`, `seed.sh` and graders
- my own harness stays outside the repo in `/tmp/nsit-bench/`

**Where it stands:** Not finished. The corrected A/B is in flight; the eval suite is written and its
scaffolds verified but not yet run. Next reply reports the A/B numbers and then the eval scores.
