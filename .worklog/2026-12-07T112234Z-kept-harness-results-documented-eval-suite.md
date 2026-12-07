# Kept the harness results and documented the eval suite

**Their words:**

(Answered my question about how to handle the blocked eval auth with: "Keep my harness results
(Recommended)".)

**What I did:**

They chose to keep my harness results and leave the eval suite in the repo as a CI-ready asset with a
note that it needs non-Bedrock authentication, so that is what I did. I wrote
`solution/evals/README.md` giving the exact command, explaining why `--scaffold`, `--mocks off` and
the `--allow-tools` MCP grant are each load-bearing, warning that a single `--tag a b` only selects
the first tag, listing the four cases and what each is scored on, and recording why graders that
cannot pass without the plugin are marked `arm: with-only`. I also noted that
`stays-silent-out-of-scope` is a regression guard where a delta near zero is the correct result, not
a weak one. The known-limits section states plainly that the suite has not been scored end to end,
and gives both Bedrock blockers: a Bash grant is refused because a `credential_process` cannot be
excluded from the sandbox, and every run fails AWS authentication because eval runs get a fresh HOME.

I then re-ran the repository's own checks. `./check` passes with no FAIL and one WARN, which is only
that the seven work-log entries are not committed yet. The ten unit tests still pass in 3.9 seconds,
and `claude plugin validate solution` still passes with the suite added. The repo's only changes are
the new `solution/evals/` directory, the `.gitignore` line for its results, and the work-log entries.
My own benchmark harness stays outside the repo in `/tmp/nsit-bench/`.

I did not commit anything, since they have not asked me to.

**Files changed:**
- new: `solution/evals/README.md`
- from earlier in this session and still uncommitted: `solution/evals/` (four cases, graders,
  scaffolds, `_seed_common.sh`), the `.gitignore` line `solution/evals/results/`, and seven
  `.worklog/` entries

**Where it stands:** Done. Their original question is answered with measured numbers, the eval suite
is written and documented for a host that can authenticate it, and the repo passes its own checks.
Nothing is committed, and `./check` will keep warning about the uncommitted work log until they
commit.
