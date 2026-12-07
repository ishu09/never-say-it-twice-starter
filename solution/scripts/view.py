"""Export an interactive snapshot of a project's decision graph."""
import argparse
import json
from pathlib import Path
import sqlite3

from graph import query
from memory import refresh, root_for


def export(project, output):
    root = root_for(project)
    path = root / ".project-memory" / "memory.sqlite3"
    if not path.is_file():
        raise SystemExit("No memory database in this project. Record a decision first.")
    # Refresh the snapshot in memory, leaving the source database untouched.
    with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True) as source:
        db = sqlite3.connect(":memory:")
        source.backup(db)
    db.row_factory = sqlite3.Row
    refresh(db, root)
    graph = {"nodes": {}, "edges": []}
    for row in db.execute("SELECT scope,topic,state FROM rules ORDER BY recorded DESC").fetchall():
        part = query(db, dict(row))
        for node in part["nodes"]:
            graph["nodes"][node["id"]] = node
        graph["edges"].extend(part["edges"])
    db.close()
    graph.update(nodes=list(graph["nodes"].values()), project=root.name)
    template = (Path(__file__).resolve().parents[1] / "viewer" / "graph.html").read_text()
    output.write_text(template.replace("/*GRAPH_DATA*/", json.dumps(graph).replace("<", "\\u003c")))
    print(output.resolve())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    export(args.project, args.output)
