# A/B results in; plugin eval blocked by this machine's AWS auth

**Their words:**

(No new message since the plugin-evals link. Everything since has been automated background-task
notifications, not their input.)

**What I did:**

The corrected A/B finished and the numbers are clean. Fresh-session recall was 5/5 with the plugin
and 0/5 without it. Capture reached SQLite in all five plugin trials and the random label never
leaked into the edited source file. The teaching session cost about 37.5% more tokens with the plugin,
the recall session cost about 74.5% fewer, and median recall latency was 5.5 seconds against 12.5.
Net per decision learned and then recalled, the plugin arm was about 26.6% cheaper overall, because
the baseline does not fail cheaply: it spends roughly 285,000 tokens searching the repository for a
label nobody wrote down and still answers UNKNOWN. On the degradation question, the no-decision
control cost 2.6% more tokens with the plugin and both arms answered correctly, which matches the
roughly 1,856 tokens of fixed per-session context I measured earlier. Worth noting for fairness: the
baseline never spontaneously wrote the label into a CLAUDE.md in any trial, so it did not lose to a
strawman, it simply had nowhere to put the fact.

Then I tried to run the eval suite I wrote, and it failed twice for environment reasons rather than
plugin reasons. The first attempt refused all four cases before starting: granting Bash forces the
OS sandbox, and this machine's AWS `credential_process` cannot be excluded from it, so Claude Code
declined to run Bash unconfined. I dropped the Bash grant and re-ran the three cases that do not need
it. That attempt did start and ran for 264 seconds, but every run died with an AWS authentication
failure. I checked the cause without printing any secret: authentication here goes through
`credential_process` in `~/.aws/config`, there are no static AWS credentials in the environment, and
eval runs are given a fresh HOME, so the child cannot read that config and Bedrock auth fails. I also
noticed my `--tag capture recall scoping` only selected one case, because the variadic flag swallowed
the extra tags; repeated `--tag` flags are needed.

So `claude plugin eval` cannot currently produce scores on this machine. Getting it to run would mean
exporting temporary AWS credentials into the environment for the run. That handles their credentials,
and there is already a working alternative in my own harness, so I stopped and asked them how to
proceed rather than deciding for them.

**Files changed:** none in their repo beyond the eval suite and `.gitignore` line from the previous
entry. The eval command wrote gitignored output under `solution/evals/results/`. My results are in
`/tmp/nsit-bench/results2/turns.csv`, with eval JSON in `/tmp/nsit-bench/eval.json` and `eval2.json`.
This log entry is the only addition.

**Where it stands:** Waiting for them. The A/B benchmark and the deterministic probe are done and
answer their original question. The first-party eval suite is written and its scaffolds verified, but
it is blocked on AWS credentials reaching the eval child processes, and I asked which way they want
to go.
