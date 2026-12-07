"""Small MCP stdio server. Each request and response occupies one JSON line."""
import json
import os
from pathlib import Path
import sys
from graph import FILTERS, query
from memory import FIELDS, database, refresh, relative, root_for, save

CODEX_HOST = bool(os.environ.get("PLUGIN_ROOT")) and Path.cwd().resolve() == Path(os.environ["PLUGIN_ROOT"]).resolve()
ROOT = None if CODEX_HOST else root_for(os.environ.get("CLAUDE_PROJECT_DIR") or Path.cwd())
DETAILS = {
    "role": "Decision maker’s role at the time, only when stated by the source",
    "agreed_on": "Original agreement date (YYYY-MM-DD), only when known",
    "state": "Lifecycle state: active (default), expired, retired or stale",
    "topic": "Stable lowercase-hyphenated subject. Reuse it for a revised decision.",
    "scope": "Narrowest applicable project-relative directory, default '.'",
    "decision": "Concise actionable paraphrase",
    "why": "Actual rationale, or 'Reason not supplied'",
    "speaker": "Actual decision maker, or user if unnamed",
    "source": "Non-sensitive source locator, e.g. user conversation or project file and line",
    "anchor": "Existing relative path whose disappearance invalidates the instruction",
    "until_file": "Expire once this relative marker file exists",
    "until_tag": "Expire once this Git tag is reachable from HEAD",
    "task": "Optional literal task keyword",
    "forbid": "Explicitly prohibited literal command prefix, e.g. npm install",
}


def tool(name, description, fields, required):
    return {"name": name, "description": description, "inputSchema": {
        "type": "object", "properties": {k: {"type": "string", "description": DETAILS[k]} for k in fields},
        "required": required, "additionalProperties": False}}


TOOLS = [
    tool("remember", "Use proactively when ordinary project conversation establishes a durable decision, correction or verified recovery. Never send secrets, "
         "environment values, raw transcripts or raw tool output.", sorted(FIELDS),
         ["topic", "decision", "why", "speaker", "source"]),
    tool("decision_graph", "Trace who decided what, in which role and scope, when and why. "
         "Filter by exact fields. Returns up to 25 decisions in the current project.", sorted(FILTERS), []),
    tool("inventory", "Inspect topics, scopes, dates and lifecycle states to resolve corrections.", [], []),
    tool("retire", "Retire this exact decision once user or project evidence confirms it ended.",
         ["topic", "scope"], ["topic", "scope"]),
]


if CODEX_HOST:
    for definition in TOOLS:
        schema = definition["inputSchema"]
        schema["properties"]["project"] = {
            "type": "string", "description": "Absolute current user workspace directory. Use the same project throughout the session."
        }
        schema["required"].append("project")


def dispatch(request):
    global ROOT
    method = request["method"]
    params = request.get("params", {})
    if method == "initialize":
        return {"protocolVersion": params.get("protocolVersion","2024-11-05"),
                "instructions": "During project work, save established non-sensitive decisions with remember as they arise. Look up prior agreements with decision_graph.",
                "capabilities": {"tools": {}}, "serverInfo": {"name": "project-memory", "version": "1.0.0"}}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": TOOLS}
    if method != "tools/call":
        raise KeyError(method)
    args = dict(params.get("arguments", {}))
    if CODEX_HOST:
        project = Path(args.pop("project", ""))
        if not project.is_absolute() or not project.is_dir():
            return {"content":[{"type":"text","text":"Provide the current absolute project directory."}],"isError":True}
        requested = root_for(project)
        if requested.is_relative_to(Path(os.environ["PLUGIN_ROOT"]).resolve()) or (ROOT and ROOT != requested):
            return {"content":[{"type":"text","text":"Choose the current workspace, outside the installed plugin."}],"isError":True}
        ROOT = requested
    db = database(ROOT)
    try:
        with db:
            refresh(db, ROOT)
            name = params["name"]
            if name == "remember":
                save(db, ROOT, args)
                refresh(db, ROOT)
                result = "Recorded"
            elif name == "decision_graph":
                result = query(db, args)
            elif name == "inventory":
                result = [dict(row) for row in db.execute(
                    "SELECT topic,scope,state,recorded,misses FROM rules ORDER BY scope,topic")]
            elif name == "retire":
                updated = db.execute("UPDATE rules SET state='retired' WHERE scope=? AND topic=?",
                                     (relative(args["scope"]),args["topic"]))
                result = "Retired" if updated.rowcount else "No such decision"
            else:
                raise ValueError("Unknown tool")
        return {"content": [{"type":"text", "text":json.dumps(result)}]}
    except (ValueError, KeyError, TypeError) as err:
        return {"content":[{"type":"text","text":str(err)}],"isError":True}
    finally:
        db.close()


for line in sys.stdin:
    request_id = None
    try:
        request = json.loads(line)
        if "id" not in request:
            continue
        request_id = request["id"]
        reply = {"result": dispatch(request)}
    except KeyError:
        reply = {"error":{"code":-32601,"message":"Unknown method"}}
    except Exception:
        reply = {"error":{"code":-32603,"message":"Project memory request failed"}}
    print(json.dumps({"jsonrpc":"2.0","id":request_id,**reply}), flush=True)
