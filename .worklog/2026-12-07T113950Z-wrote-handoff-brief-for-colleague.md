# Wrote a handoff brief for the colleague who built the plugin

**Their words:**

> for previous changes we did not committed and above, create a system prompt i can pass on to
> colleague who built this so he make these changes, after that we pull and verify again

**What I did:**

I wrote a single paste-ready brief, addressed to a Claude Code session started at the top of the repo,
and saved it outside the repo in two places so handing it over does not add a file to their hand-in:
`/tmp/nsit-bench/HANDOFF.md` and `~/Downloads/never-say-it-twice-HANDOFF.md`, 239 lines.

It opens with the agent's role and the two checks that must stay green, and states plainly not to
weaken a test to make a change pass. Then it carries the findings from this session as established
facts so the colleague's side does not re-derive them: the full A/B table, the net per-decision token
figure, the mechanism checks that passed, and the measurement that storage is a non-issue at 276 bytes
per decision.

The tasks are ordered: gitignoring the memory store first because it is a real bug rather than a
feature, then the silent seven-line truncation with its wrong recency ordering, then the five command
spellings that bypass the guard, then making `compare.py` report the real failure cause, then
re-creating the eval suite, and finally the team-sharing question as a written proposal only. Each
task carries its own acceptance test.

Two things I was careful to put in. First, the eval suite could not be committed, so it does not exist
on the colleague's side at all; the brief says so and gives the spec with the non-obvious requirements
that each cost a failed run here, including the single-line JSON seed request, the `arm: with-only`
marking that stops the delta being inflated, and the three load-bearing flags. Second, the Bedrock
`credential_process` blocker is labelled as not their bug, with a request to report the real scores if
their shell authenticates directly to the Anthropic API, since nobody has seen those numbers yet.

I also wrote in the scope rules that `compare.py`'s live figures have never been produced successfully,
so they should not be quoted as results anywhere until a real run exists, and that a behaviour change
must update the README in the same change.

I committed nothing, as they said we cannot commit. The repo still shows the same uncommitted
`.gitignore` edit, `solution/evals/` and work-log entries as before.

**Files changed:** none in the repo. New outside it: `/tmp/nsit-bench/HANDOFF.md` and
`~/Downloads/never-say-it-twice-HANDOFF.md`. This log entry is the only addition.

**Where it stands:** Done and waiting for them. The brief is ready to send. Their stated next step is
to pull the colleague's changes and verify again, which I have not done and cannot until those changes
exist.
