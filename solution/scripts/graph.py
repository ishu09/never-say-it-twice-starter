"""Project-local decision graph, projected from the same rows the hooks enforce."""
import json

FILTERS = {
    "speaker": "json_extract(data, '$.speaker')",
    "role": "json_extract(data, '$.role')",
    "scope": "scope",
    "topic": "topic",
    "source": "json_extract(data, '$.source')",
    "agreed_on": "json_extract(data, '$.agreed_on')",
    "state": "state",
}


def query(db, filters):
    if set(filters) - FILTERS.keys() or any(not isinstance(value, str) for value in filters.values()):
        raise ValueError("Invalid graph filter")
    filters = {"state": "active", **filters}
    if filters["state"] not in {"active", "expired", "retired", "stale"}:
        raise ValueError("Unknown decision state")
    clauses = [f"{FILTERS[key]} = ? COLLATE NOCASE" for key in filters]
    rows = db.execute("SELECT * FROM rules WHERE " + " AND ".join(clauses) +
                      " ORDER BY recorded DESC, scope, topic LIMIT 26", tuple(filters.values())).fetchall()
    nodes = {}
    edges = []

    def node(kind, key, label, **attrs):
        identifier = json.dumps([kind, key], ensure_ascii=False, separators=(",", ":"))
        nodes.setdefault(identifier, dict(id=identifier, type=kind, label=label, **attrs))
        return identifier

    db.execute("""CREATE TABLE IF NOT EXISTS graph_project
        (singleton INTEGER PRIMARY KEY CHECK(singleton=1), identity TEXT NOT NULL)""")
    db.execute("INSERT OR IGNORE INTO graph_project VALUES(1, lower(hex(randomblob(16))))")
    project_key = db.execute("SELECT identity FROM graph_project WHERE singleton=1").fetchone()[0]
    project = node("project", project_key, "Current project")
    for row in rows[:25]:
        data = json.loads(row["data"])
        decision = node("decision", [row["scope"], row["topic"]], data["decision"],
                        topic=row["topic"], why=data["why"], state=row["state"])
        actor = node("actor", data["speaker"].casefold(), data["speaker"])
        # A role belongs to this contribution, since people can change roles.
        contribution = {"from": actor, "relation": "decided", "to": decision}
        if data.get("role"):
            contribution["role"] = data["role"]
        edges.extend([contribution, {"from":decision,"relation":"belongs_to","to":project}])
        for kind, relation, value in [
            ("scope","applies_in",row["scope"]), ("source","supported_by",data["source"]),
            ("time","recorded_at",row["recorded"]), ("date","agreed_on",data.get("agreed_on")),
            ("path","anchored_to",data.get("anchor")), ("tag","ends_at_tag",data.get("until_tag")),
            ("path","ends_at_marker",data.get("until_file")), ("task","applies_to_task",data.get("task")),
        ]:
            if value:
                edges.append({"from":decision,"relation":relation,"to":node(kind,value,value)})
    return {"nodes": list(nodes.values()), "edges": edges, "truncated": len(rows) > 25}
