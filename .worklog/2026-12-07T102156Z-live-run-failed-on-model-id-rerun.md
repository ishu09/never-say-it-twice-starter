# First live run failed on my model ID; re-running on Bedrock

**Their words:**

(No new message from them since "run it". The two messages in between were automated background-task
notifications, not their input.)

**What I did:**

The live run I started exited 1 on its very first turn. The background task said "exit code 0", but
that was only my own `echo` wrapper; `.demo/live-run-1.log` held the runner's real failure and
`turns.csv` had nothing but its header, so no pair completed and no summary was written.

I reproduced one turn by hand to get the stderr `compare.py` swallows. The nested session came back
with `is_error: true`, `api_error: request_timeout`, zero tokens, after 203 seconds. Then I looked at
the environment and found the cause: this machine runs Claude Code through Bedrock
(`CLAUDE_CODE_USE_BEDROCK=1`, `AWS_REGION=us-west-2`), where the `claude-opus-5` I had picked is not
a valid model ID, so the request just hung until it timed out. That was my error in choosing the ID,
not a fault in `benchmark/compare.py` or the plugin. The valid IDs here come from the environment:
`claude-opus-5-5`, `claude-sonnet-5-5`, `claude-haiku-5-5`.

I confirmed the fix by running one nested turn with `--model claude-sonnet-5-5` and the same flags
the runner uses; it returned "OK" in 5.6 seconds with no error. I then relaunched the benchmark in
the background as `--model claude-sonnet-5-5 --pairs 1 --output .demo/live-run-2`. I switched to
Sonnet rather than Opus because it is valid here and cheaper, and the comparison stays fair since
both arms use the same model. That run was still in flight when I wrote this entry, so I have no
recall, latency or token numbers yet. I also deleted the scratch directory `/tmp/nsit-probe` I had
made for the probe.

**Files changed:** none tracked. Gitignored scratch only: `.demo/live-run-1/` and
`.demo/live-run-1.log` (the failed run, kept), and the in-progress `.demo/live-run-2/` and
`.demo/live-run-2.log`. This log entry is the only addition.

**Where it stands:** Not finished. The corrected live run is in flight in the background; I report
its result in my next reply. Nothing is wrong with the project itself so far.
