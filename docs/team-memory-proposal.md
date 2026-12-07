# Proposal for opt-in team memory

A team could share reviewed conventions through its existing Git repository. The local-only default would stay in place until the project owner enables sharing.

**File format.** Use one UTF-8 JSON file in `.project-memory/decisions/<scope-key>/<topic>.json` per decision. Encode normalized relative scope paths reversibly to avoid traversal and collisions. Store schema version, scope, stable topic, decision, rationale, speaker, source, agreement date when known, and any task, anchor or expiry condition. Keep explicit retirement as a reviewable state. Git history identifies who committed a change. The speaker and original source identify who agreed to it. Commit time and agreement time can differ.

**Rebuilds.** At session start and before recall or enforcement, compare the set of decision files and their content hashes with the indexed manifest. Parse and validate changed files and update rows and deletions in a single transaction. Branch switches, pulls and manual edits use the same path. Recompute tag and file predicates against the checkout. Keep pending failures, violation counters and local timestamps outside the shared files. Drop obsolete counters when a decision changes. Git handles unrelated files independently. Apply the conflict policy below when validation fails.

**Migration.** Provide an explicit dry-run export showing proposed paths and disclosing sensitive-field findings. Require human review before enabling tracking. Write only reviewed, valid records, never overwrite a conflicting file, verify a rebuild against the selected records, then switch to file-backed operation. Leave the old database available locally for rollback. Ignore the SQLite database, journals, WAL, local manifest and generated summary. Update the memory directory’s ignore rules to expose only approved decision files.

**Before anything enters history.** Validate an allowlisted schema and bounded fields, scan for known environment values and credential formats, and require review of the actual staged text. Offer a staged-file pre-commit scan and a required independent secret scan in CI or on the receiving server. Local hooks are bypassable and CI sees a commit after it exists, so neither substitutes for pre-publication review. Quarantine suspicious records locally. If a credential reaches history, rotate it and follow the repository’s incident procedure. This proposal adds no synchronization service.

## Decisions for implementation

1. **Conflict handling.** Retain the last validated prohibition for its exact scope and command while an updated file is conflicted, malformed or has a newer schema version. Deny a match immediately and name the file requiring repair. Suspend ordinary recall for the affected topic and surface a diagnostic. In a fresh clone, consult valid Git merge stages or the last valid committed record. If no trustworthy prior rule exists, report that enforcement for the topic cannot be established.
2. **Authority.** In shared mode the versioned JSON files are authoritative. Rebuild SQLite from them, then regenerate the local DECISIONS.md. Discard edits to this derived summary on rebuild. Never import it.
3. **Git rules.** For an opted-in project, use the following lines in the tracked memory-directory ignore file. Keep proposed exports awaiting approval outside the decisions tree. Only accepted JSON belongs in that tree.

   ```gitignore
   *
   !.gitignore
   !decisions/
   !decisions/**/
   !decisions/**/*.json
   ```

4. **Portable keys.** Encode the UTF-8 bytes of the validated relative scope in lowercase hex with a fixed `s-` prefix; encode the root scope `.` the same way. Prefix validated lowercase topic filenames with `t-` to avoid reserved device names. Reject noncanonical encodings, symlinks, traversal, backslashes, absolute paths and any mismatch between the decoded key and the JSON scope. Preserve case and Unicode bytes. Enforce explicit portable bounds (200 ASCII bytes per encoded component and 240 for the absolute checkout path including the filename). Report overlong paths before migration and leave those records local.
5. **Migration review.** Display every proposed record’s complete text and path locally. Exclude records whose scope directory contains a .env* file by default. Require explicit per-record approval after review and scanning, including a separate override to consider an excluded record. Never stage unapproved candidates or write rejected payloads into logs.
6. **Lifecycle.** A release tag, file marker or missing anchor can have different values on two branches. Derive expiry and staleness in each clone. Share only explicit team retirement through JSON. An unsupported schema follows the conflict policy above.
