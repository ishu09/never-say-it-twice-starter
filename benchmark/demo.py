"""Run an offline scripted rehearsal. No model or token measurements."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from compare import checkout, FILE, LINE, PIN, REPO, run
sys.path.insert(0,str(REPO/"solution/scripts"))
from view import export


def tool(project, name, args):
    request = dict(id=1,method="tools/call",params=dict(name=name,arguments=args))
    response = json.loads(run([sys.executable,"-B",str(REPO/"solution/scripts/server.py")],
                              project,input=json.dumps(request)))
    result = response["result"]
    if result.get("isError"):
        raise RuntimeError(result["content"][0]["text"])


def rehearsal(source, output):
    label="willow lantern"
    with tempfile.TemporaryDirectory() as tmp:
        for enabled in (False, True):
            project=Path(tmp)/("plugin" if enabled else "baseline")/"ollama"
            project.parent.mkdir()
            checkout(source.resolve(),PIN,project)
            with (project/FILE).open("a") as doc:
                doc.write("\n"+LINE+"\n")
            if enabled:
                tool(project,"remember",dict(topic="docs-review",scope="docs",decision="Use the willow lantern review label",
                     why="Release reviewers filter documentation changes by this label",speaker="Mira",
                     role="Docs lead",source="Synthetic demo conversation",anchor=FILE))
                tool(project,"remember",dict(topic="cli-review",scope="cmd",decision="Request CLI review for help text changes",
                     why="Command examples appear in generated help",speaker="Kai",role="CLI maintainer",
                     source="Synthetic demo conversation"))
                tool(project,"remember",dict(topic="docs-freeze",scope="docs",decision="Defer navigation changes",
                     why="The docs migration is complete",speaker="Mira",source="Synthetic demo conversation"))
                tool(project,"retire",dict(topic="docs-freeze",scope="docs"))
                hook=dict(hook_event_name="PreToolUse",cwd=str(project),tool_name="Read",tool_input={"file_path":FILE})
                context=run([sys.executable,"-B",str(REPO/"solution/scripts/hook.py")],project,input=json.dumps(hook))
                assert label in context and "Defer navigation" not in context
                export(project,output)
            else:
                assert subprocess.run(["git","grep","-q",label],cwd=project).returncode==1
            print(("Enabled" if enabled else "Baseline")+": identical documentation edit verified.")
            assert (project/FILE).read_text().endswith(LINE+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,default=REPO/".demo/ollama")
    parser.add_argument("--output",type=Path,default=REPO/".demo/ollama-graph.html")
    args=parser.parse_args()
    rehearsal(args.source,args.output)
