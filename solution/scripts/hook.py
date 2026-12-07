import hashlib
import json
import sys
from pathlib import Path
from memory import active, commands, database, sync_markdown, refresh, root_for, summary, written_guard

CAPTURE = ("Use the project-memory remember tool in this turn for durable agreements, corrections and "
           "verified recoveries. Paraphrase only non-sensitive facts. Use decision_graph for questions about provenance. Capture a role and original agreement date only when evidenced. Preserve the actual speaker, why and "
           "source. Inspect existing topics before writing. Reuse the same topic and scope for corrections. "
           "If correcting an existing project instruction, edit that exact line in its original file. "
           "Use a task keyword or narrow folder for contextual decisions. For explicit written command bans "
           "record the literal forbidden prefix. For temporary rules encode a real end condition. "
           "A completed condition outside supported predicates can be recorded with retire.")


def handle(event):
    name = event["hook_event_name"]
    cwd = Path(event["cwd"]).resolve()
    root = root_for(cwd)
    info = event.get("tool_input", {})
    msg = []
    response = {"hookEventName": name}
    if name in ("PostToolUseFailure", "PostToolUse"):
        session = event.get("session_id")
        if session:
            key = hashlib.sha256(session.encode()).hexdigest()
            db = database(root)
            with db:
                db.execute("CREATE TABLE IF NOT EXISTS pending (session TEXT PRIMARY KEY, seen INTEGER)")
                db.execute("DELETE FROM pending WHERE seen < strftime('%s','now','-1 day')")
                if name == "PostToolUseFailure":
                    db.execute("INSERT OR REPLACE INTO pending VALUES(?,strftime('%s','now'))", (key,))
                elif db.execute("DELETE FROM pending WHERE session=?", (key,)).rowcount:
                    msg.append("A Bash command succeeded after a failure in this session. If they attempted "
                               "the same task, verify the cause and remember the scoped recovery with tool "
                               "evidence. Ignore unrelated successes and transient failures.")
            db.close()
        if name == "PostToolUseFailure":
            msg.append("After verifying a successful fix, remember the project-specific lesson and rationale. "
                       "Omit raw commands with parameters, error output, secrets and environment values.")
    elif name == "SessionStart":
        msg.append(CAPTURE)
    else:
        db = database(root)
        with db:
            db.execute("BEGIN IMMEDIATE")
            changed = refresh(db, root)
            command = info.get("command", "")
            text = event.get("prompt", "") or command or info.get("file_path", "")
            path = cwd / info.get("file_path", ".")
            if name == "UserPromptSubmit":
                msg.append("Save new project decisions, corrections, or verified fixes with remember before replying.")
                # Use explicit existing paths from the request as additional scope evidence.
                paths = [cwd / token.strip("`'\",:()") for token in text.split() if "/" in token]
            else:
                paths = []
            segments = list(commands(command,cwd)) if command else []
            for folder, args in segments:
                guard = written_guard(db, root, folder, args)
                if guard:
                    repeat, reason = guard
                    msg.append(reason)
                    if repeat:
                        response.update(permissionDecision="deny", permissionDecisionReason=reason)
                    break
            paths += [p for p, _ in segments]
            applicable = {}
            attempted = set()
            for target in dict.fromkeys([path, *paths]):
                for row, data in active(db, root, target, text):
                    line = summary(row, data)
                    key = (row["scope"], row["topic"])
                    applicable[key] = (len(Path(row["scope"]).parts), row["recorded"], line)
                    prefix = data.get("forbid", "").split()
                    if key not in attempted and prefix and any(p == target and args[:len(prefix)] == prefix for p,args in segments):
                        attempted.add(key)
                        db.execute("UPDATE rules SET misses=misses+1 WHERE topic=? AND scope=?",
                                   (row["topic"], row["scope"]))
                        if row["misses"] >= 1:
                            response.update(permissionDecision="deny", permissionDecisionReason=line)
                        else:
                            msg.append("First observed violation. Repeated attempts will be blocked.")
            ordered = sorted(applicable.values(), reverse=True)
            msg.extend(line for _, _, line in ordered[:7])
            if len(ordered) > 7:
                msg.append(f"{len(ordered) - 7} more decisions apply. Use inventory to list topics or decision_graph for details.")
            sync_markdown(db, root, changed)
        db.close()
    if msg:
        response["additionalContext"] = "\n".join(msg)
    return {"hookSpecificOutput": response}


if __name__ == "__main__":
    try:
        print(json.dumps(handle(json.load(sys.stdin))))
    except Exception as err:
        print(f"Memory hook skipped ({type(err).__name__}).", file=sys.stderr)
