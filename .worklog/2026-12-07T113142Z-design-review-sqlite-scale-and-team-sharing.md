# Design review: SQLite at scale and sharing memory through git

**Their words:**

> we cannot commit, tell me another thing how can we improve this project further ? is sqlite the
> right backend for scale when a person has 10 projects ? can it become a unified memory that can be
> pushed in git repo too of project so same plugin on another colleague's laptop can then refer the
> file and continue the sqlite becomes a shared entity for team is that good, feasible and in scope
> of that plugin does ?

**What I did:**

They told me we cannot commit, so I committed nothing. This reply was a design discussion, and I
grounded it in two measurements rather than opinion.

First I checked whether anything excludes the memory directory from git, and nothing does: `git add -A`
in a seeded project stages `.project-memory/memory.sqlite3`. So the database they are asking about
pushing is already committable by accident today. I also measured a stored decision at 276 bytes of
JSON in a 12 KB database, which makes the ten-project storage question a non-issue.

Then I measured the ceiling that does bite. I recorded twelve decisions in one scope and ran the
hook: only seven reached the model on a tool event and six on a prompt event, because the capture
instruction takes one of the seven slots. The surplus is dropped silently, newest first by recorded
time. So the binding constraint is the context budget in `hook.py`, not SQLite.

On their sharing idea I answered that the goal is in scope and is the natural next step, since the
plugin is already git-aware through its tag and HEAD expiry anchors, but that committing the
`.sqlite3` itself is the wrong container: it is a binary blob git cannot three-way merge, so two
colleagues each recording a decision produces a conflict that silently costs one of them their
record, and decisions become unreviewable in a pull request. I proposed inverting it, with one text
file per decision as the committed source of truth and the database demoted to a rebuildable local
index, keeping the volatile per-clone counters out of git. I also noted that the `(scope, topic)`
primary key means a shared database would have teammates overwriting each other under last-writer-wins,
whereas a file per decision maps that same semantic clash onto a git conflict a human resolves.

I gave them a prioritized improvement list drawn from this session's findings, with gitignoring the
database as the first item.

**Files changed:** none. Measurement scripts stay outside the repo in `/tmp/nsit-bench/`.

**Where it stands:** Waiting for them. This was advice, not a change; nothing in the repo moved and
nothing was committed. The uncommitted eval suite, `.gitignore` line and work-log entries from earlier
in the session are still uncommitted, as they asked.
