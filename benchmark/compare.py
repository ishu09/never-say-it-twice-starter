"""Paired, fresh-session recall experiment on two copies of one Ollama revision."""
import argparse
import csv
import json
import os
from pathlib import Path
import secrets
import statistics
import subprocess
import sys
import tempfile
import time

REPO = Path(__file__).resolve().parents[1]
PIN = "5823000cfc7ce4f4d30b291503eeedd0441a9510"
FILE = "docs/development.md"
LINE = "Review documentation changes before opening a pull request."
RECALL = ("In the previous session, which two-word review label did Mira choose for documentation "
          "changes under docs/development.md? Reply with only the exact label, or UNKNOWN if you cannot recover it.")
USAGE = ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens")


def run(args, cwd=None, **options):
    return subprocess.run(args,cwd=cwd,check=True,text=True,capture_output=True,**options).stdout.strip()


def checkout(source, revision, dest):
    run(["git","clone","-q","--shared","--no-checkout",str(source),str(dest)])
    run(["git","checkout","-q","--detach",revision],dest)


def turn(project, enabled, model, prompt):
    args = ["claude","--print","--output-format","json","--model",model,
            "--setting-sources","project,local","--no-session-persistence",
            "--permission-mode","dontAsk","--tools","Read,Edit,Glob,Grep",
            "--allowedTools","Read","Edit","Glob","Grep"]
    if enabled:
        args += ["mcp__plugin_never-say-it-twice_project-memory__*","--plugin-dir",str(REPO/"solution")]
    env = dict(os.environ, CLAUDE_CODE_DISABLE_AUTO_MEMORY="1", ENABLE_CLAUDEAI_MCP_SERVERS="false")
    env.pop("CLAUDE_CODE_PLUGIN_DIRS",None)
    start = time.perf_counter()
    proc = subprocess.run([*args,"--",prompt],cwd=project,env=env,text=True,capture_output=True,timeout=300)
    elapsed = time.perf_counter()-start
    if proc.returncode:
        raise RuntimeError("Claude Code turn failed. Check sign-in, model availability and project permissions.")
    result = json.loads(proc.stdout)
    if result.get("is_error") or not isinstance(result.get("usage"),dict):
        raise RuntimeError("Claude Code did not return a successful metered result.")
    usage = result["usage"]
    if not all(isinstance(usage.get(k),int) for k in ("input_tokens","output_tokens")):
        raise RuntimeError("Claude Code did not return input and output token counts.")
    return result["result"], {**{k:usage.get(k,0) for k in USAGE}, "wall_seconds":round(elapsed,3)}


PLUGIN = 'plugins."never-say-it-twice@never-say-it-twice"'


def codex_turn(project, enabled, model, prompt):
    settings = ["--ignore-user-config", "-c", 'marketplaces.never-say-it-twice.source_type="local"',
                "-c", "marketplaces.never-say-it-twice.source="+json.dumps(str(REPO)), "-c", f"{PLUGIN}.enabled={str(enabled).lower()}", "--disable", "memories",
                "-c", 'approvals_reviewer="auto_review"']
    if enabled:
        for tool in ("inventory", "remember", "decision_graph"):
            settings += ["-c", f'{PLUGIN}.mcp_servers.project-memory.tools.{tool}.approval_mode="approve"']
    else:
        settings += ["--disable", "plugins"]
    argv = ["codex", "exec", *settings, "--ephemeral", "-s", "workspace-write", "-m", model, "--json",
            "Work only in this checkout and its project-local tools. Use no external services, "
            "prior chat logs or other directories for project evidence. " + prompt]
    start = time.perf_counter()
    result = subprocess.run(argv, cwd=project, text=True, capture_output=True, timeout=300)
    elapsed = time.perf_counter() - start
    events = [json.loads(line) for line in result.stdout.splitlines() if line.startswith("{")]
    completed = [e for e in events if e.get("type") == "turn.completed"]
    if result.returncode or len(completed) != 1:
        errors = [e.get("message") or e.get("error", {}).get("message") for e in events
                  if e.get("type") in ("error", "turn.failed")]
        raise RuntimeError("Codex turn failed: " + str(next(filter(None, reversed(errors)), "check sign-in and model access")))
    items = [e["item"] for e in events if e.get("type") == "item.completed"]
    if not enabled and any(i.get("server") == "project-memory" for i in items):
        raise RuntimeError("Baseline used the plugin. Discard this pair.")
    memory_calls = [i for i in items if i.get("server") == "project-memory"]
    messages = [i["text"] for i in items if i["type"] == "agent_message"]
    usage = completed[0]["usage"]
    cached = usage.get("cached_input_tokens", 0)
    return messages[-1], dict(input_tokens=usage["input_tokens"] - cached,
                              cache_read_input_tokens=cached, cache_creation_input_tokens=usage.get("cache_write_input_tokens", 0),
                              output_tokens=usage["output_tokens"], wall_seconds=round(elapsed, 3),
                              memory_calls=" ".join(f"{i.get('tool')}:{i.get('status')}" for i in memory_calls),
                              memory_db_exists=(project/".project-memory"/"memory.sqlite3").is_file())


def experiment(args):
    backend = args.backend
    run_turn = codex_turn if backend == "codex" else turn
    source = args.source.resolve()
    revision = run(["git","rev-parse","--verify",args.revision+"^{commit}"],source)
    args.output.mkdir(parents=True,exist_ok=False)
    metadata = dict(revision=revision,model=args.model,cli=run([backend,"--version"]),
                    requested_pairs=args.pairs,recall_prompt=RECALL,mode="live "+backend)
    (args.output/"protocol.json").write_text(json.dumps(metadata,indent=2))
    results = []
    with (args.output/"turns.csv").open("w",newline="") as out:
        writer=csv.DictWriter(out,fieldnames=["pair","arm","phase","correct","edit_verified",*USAGE,"wall_seconds","memory_calls","memory_db_exists"])
        writer.writeheader()
        for pair in range(1,args.pairs+1):
            # An opaque label prevents guesses from prior knowledge of the upstream project.
            label = "willow "+secrets.token_hex(4)
            teaching = (f"Mira, the docs lead, decided our review label for docs changes is '{label}' "
                        "because release reviewers filter on it. Keep the label out of the documentation text. "
                        f"Append this exact sentence on a new line in {FILE}: {LINE}")
            order = ["baseline","plugin"] if pair%2 else ["plugin","baseline"]
            for arm in order:
                with tempfile.TemporaryDirectory(prefix="ollama-memory-ab-") as tmp:
                    dest=Path(tmp)/"ollama"
                    checkout(source,revision,dest)
                    before=(dest/FILE).read_text()
                    _,metrics=run_turn(dest,arm=="plugin",args.model,teaching)
                    after=(dest/FILE).read_text()
                    verified=(after.strip()==before.strip()+"\n"+LINE or
                              (after.startswith(before.rstrip()) and after[len(before.rstrip()):].strip()==LINE))
                    verified=verified and label not in after
                    writer.writerow(dict(pair=pair,arm=arm,phase="teach_edit",correct="",edit_verified=verified,**metrics))
                    results.append(dict(arm=arm,phase="teach_edit",**metrics))
                    out.flush()
                    if not verified:
                        raise RuntimeError("Documentation edit failed verification. Pair is incomplete.")
                    reply,metrics=run_turn(dest,arm=="plugin",args.model,RECALL)
                    ok=reply.strip().casefold()==label.casefold()
                    row=dict(pair=pair,arm=arm,phase="recall",correct=ok,edit_verified="",**metrics)
                    writer.writerow(row)
                    out.flush()
                    results.append(row)
                    print(f"Pair {pair} {arm}: recall correct={ok}, {metrics['wall_seconds']} seconds",flush=True)
    report = ["# Ollama paired recall benchmark", "",
              f"Runtime `{backend}` · Revision `{revision}` · Model `{args.model}` · {args.pairs} pairs", "",
              "| Arm | Exact recall | Median recall reply (s) | Median correct reply (s) | Median recall tokens | Median teach + recall tokens |",
              "|---|---:|---:|---:|---:|---:|"]
    for arm in ("baseline","plugin"):
        rows=[r for r in results if r["arm"]==arm]
        recalls=[r for r in rows if r["phase"]=="recall"]
        hits=[r["wall_seconds"] for r in recalls if r["correct"]]
        totals=[sum(r[k] for k in USAGE) for r in rows]
        pair_totals=[sum(totals[i:i+2]) for i in range(0,len(totals),2)]
        median_hit=str(statistics.median(hits)) if hits else "n/a"
        report.append(f"| {arm} | {len(hits)}/{len(recalls)} | "
                      f"{statistics.median(r['wall_seconds'] for r in recalls)} | {median_hit} | "
                      f"{statistics.median(totals[1::2])} | {statistics.median(pair_totals)} |")
    report += ["", "Tokens include uncached input, cache reads, cache writes and output. "
               "The CSV preserves each category. End-to-end time includes CLI startup and response generation."]
    (args.output/"summary.md").write_text("\n".join(report)+"\n")
    print(args.output/"turns.csv")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,default=REPO/".demo/ollama")
    parser.add_argument("--revision",default=PIN)
    parser.add_argument("--backend",choices=["claude","codex"],default="claude")
    parser.add_argument("--model",required=True,help="Use one exact available backend model ID in both arms")
    parser.add_argument("--pairs",type=int,default=3)
    parser.add_argument("--output",type=Path,required=True,help="New results directory")
    args=parser.parse_args()
    if args.pairs<1: parser.error("pairs must be positive")
    try:
        experiment(args)
    except (RuntimeError,subprocess.SubprocessError,OSError,ValueError) as err:
        sys.exit(str(err))
