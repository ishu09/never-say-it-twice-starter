"""Check the evidence available to each eval arm before spending model credits."""
import json
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT / "solution/evals"


class Fixtures(unittest.TestCase):
    def test_seed_visibility_and_scoped_hook(self):
        for case in sorted(SUITE.glob("*/case.yaml")):
            with self.subTest(case=case.parent.name), tempfile.TemporaryDirectory() as tmp:
                project = Path(tmp)
                self.assertIn("runs: 3", case.read_text())
                subprocess.run(["bash", case.with_name("scaffold.sh")], cwd=project, check=True)
                memory = project / ".project-memory"
                self.assertFalse((memory / "DECISIONS.md").exists())
                with sqlite3.connect(memory / "memory.sqlite3") as db:
                    self.assertTrue(db.execute("SELECT 1 FROM rules").fetchone())
                if case.parent.name not in ("stays-silent-out-of-scope", "recalls-scoped-decision"):
                    continue
                prompt = case.with_name("prompt.md").read_text()
                self.assertIn("allowed_tools: [Read]", prompt)
                settings = json.loads((project / ".claude/settings.json").read_text())
                self.assertIn("Read(./.project-memory/**)", settings["permissions"]["deny"])
                for path in project.rglob("*"):
                    if path.is_file() and set(path.relative_to(project).parts).isdisjoint({".git",".project-memory"}):
                        self.assertNotRegex(path.read_text(), r"pnpm|Mira|lockfile")
                inside = case.parent.name == "recalls-scoped-decision"
                target = project / ("web/package.json" if inside else "api/server.js")
                self.assertTrue(target.is_file())
                event = dict(hook_event_name="PreToolUse", tool_name="Read", cwd=tmp,
                             tool_input=dict(file_path=str(target)))
                proc = subprocess.run([sys.executable,"-B",ROOT/"solution/scripts/hook.py"],cwd=project,
                                      input=json.dumps(event),text=True,capture_output=True,check=True)
                output=json.loads(proc.stdout)["hookSpecificOutput"].get("additionalContext","")
                pattern=(SUITE/"recalls-scoped-decision/graders/injection.md").read_text().split("pattern: '")[1].split("'")[0]
                self.assertEqual(bool(re.search(pattern, output)), inside)
                self.assertIsNone(re.search(pattern, (memory/"DECISIONS.md").read_text()))

    def test_proposed_shared_git_rules(self):
        proposal=(ROOT/"docs/team-memory-proposal.md").read_text()
        rules=proposal.split("```gitignore\n")[1].split("```")[0]
        with tempfile.TemporaryDirectory() as tmp:
            project=Path(tmp)
            subprocess.run(["git","init","-q"],cwd=tmp,check=True)
            folder=project/".project-memory"
            decision=folder/"decisions/s-776562/t-package.json"
            decision.parent.mkdir(parents=True)
            decision.write_text("{}")
            (folder/".gitignore").write_text("\n".join(line.strip() for line in rules.splitlines())+"\n")
            for name in ("memory.sqlite3","memory.sqlite3-wal","memory.sqlite3-shm","memory.sqlite3-journal",
                         "manifest.json","DECISIONS.md","decisions/s-776562/scratch.txt"):
                (folder/name).touch()
            subprocess.run(["git","add","-A"],cwd=tmp,check=True)
            staged=subprocess.check_output(["git","ls-files"],cwd=tmp,text=True).splitlines()
            self.assertEqual(staged,[".project-memory/.gitignore",str(decision.relative_to(project))])
