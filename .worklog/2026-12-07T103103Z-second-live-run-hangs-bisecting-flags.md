# Second live run also failed; bisecting the CLI flags

**Their words:**

(No new message from them since "run it". Everything since has been automated background-task
notifications, not their input.)

**What I did:**

The re-run with `claude-sonnet-5-5` failed the same way: `runner_exit=1`, the same generic "Claude
Code turn failed" line, a `turns.csv` holding only its header, and no `summary.md`. So the model ID
was a real problem but not the only one.

I replicated the runner's exact invocation by hand, from a script I kept in `/tmp/nsit-probe2`
rather than inside the clone, against a throwaway clone of the pinned Ollama commit. It hung past
240 seconds, while my earlier bare probe with the same model had answered in 5.6 seconds. The
difference is narrow: the runner also passes `--setting-sources project,local` and
`--allowedTools Read Edit Glob Grep`, and it runs inside the Ollama clone rather than an empty
directory.

I checked one cheap theory first and ruled it out: the pinned Ollama tree does carry `CLAUDE.md` and
`AGENTS.md`, but its `CLAUDE.md` is a harmless three-line pointer to `AGENTS.md`, so inherited
project instructions are not what wedges the session.

I then started a background bisect of five variants, each capped at 100 seconds: the bare flag set in
an empty directory and in an Ollama clone, and the bare set plus `--setting-sources`, plus
`--allowedTools`, and plus both. It was still running when I wrote this entry, so I do not yet know
which flag is responsible, and I have still measured no recall, latency or token numbers.

**Files changed:** none tracked. Gitignored scratch only: the failed `.demo/live-run-2/` and
`.demo/live-run-2.log`. Probe scripts live in `/tmp/nsit-probe2`, outside the repo. This log entry is
the only addition.

**Where it stands:** Not finished, and now looking like a real finding about `benchmark/compare.py`
rather than my own mistake. The bisect is in flight; I report which flag hangs the nested session in
my next reply.
