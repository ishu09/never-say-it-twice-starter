"""Black-box scenarios using the same subprocess entry points as Claude Code."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "solution" / "scripts"


class Sessions(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.rule = dict(topic="deps", scope="web", decision="Use pnpm",
                         why="CI verifies the shared lockfile", speaker="Mira",
                         source="user decision", forbid="npm install")
        (self.root / "web").mkdir()
        subprocess.run(["git","init","-q",self.root], check=True)

    def invoke(self, script, event):
        proc = subprocess.run([sys.executable, "-B", SCRIPTS / script],
            input=json.dumps(event), cwd=self.root, text=True, capture_output=True,
            env={**os.environ,"CLAUDE_PROJECT_DIR":str(self.root)}, check=True)
        return json.loads(proc.stdout)

    def call(self, name, args):
        return self.invoke("server.py", dict(id=1,method="tools/call",
                           params=dict(name=name,arguments=args)))["result"]

    def pre(self, command):
        event = dict(hook_event_name="PreToolUse",cwd=str(self.root),tool_name="Bash",
                     tool_input=dict(command=command))
        return self.invoke("hook.py",event)["hookSpecificOutput"]

    def test_scoped_recall_and_repeat_guard(self):
        self.call("remember",self.rule)
        self.assertNotIn("additionalContext",self.pre("npm install"))
        self.assertIn("Mira", self.pre("cd web && npm install")["additionalContext"])
        self.assertNotIn("permissionDecision",self.pre('cd web && echo "npm install"'))
        self.assertEqual(self.pre("cd web && npm install lodash")["permissionDecision"],"deny")

    def test_revision_and_expiry(self):
        self.call("remember",self.rule)
        revised = dict(self.rule, decision="Use bun", until_file="released")
        for _ in range(2):
            self.call("remember",revised)
        self.assertEqual(len(json.loads(self.call("inventory",{})["content"][0]["text"])),1)
        recall = self.pre("cd web && ls")["additionalContext"]
        self.assertIn("Use bun", recall)
        self.assertNotIn("pnpm",recall)
        (self.root / "released").touch()
        self.assertNotIn("additionalContext",self.pre("cd web && ls"))

    def test_stale_anchor(self):
        anchor = self.root / "build.sh"
        anchor.touch()
        self.call("remember",dict(self.rule,anchor="build.sh"))
        anchor.rename(self.root / "ci.sh")
        self.assertNotIn("additionalContext", self.pre("cd web && ls"))
        self.assertIn("stale",self.call("inventory",{})["content"][0]["text"])

    def test_secret_does_not_reach_store(self):
        sentinel = "canary" + "-plum"
        (self.root / ".env.local").write_text("COLOR="+sentinel)
        self.assertTrue(self.call("remember",dict(self.rule,why=sentinel))["isError"])
        for path in (self.root / ".project-memory").iterdir():
            self.assertNotIn(sentinel.encode(),path.read_bytes())

    def test_failure_coaching(self):
        reply = self.invoke("hook.py",dict(hook_event_name="PostToolUseFailure",cwd=str(self.root)))
        self.assertIn("verifying",reply["hookSpecificOutput"]["additionalContext"])
        self.assertFalse((self.root / ".project-memory").exists())

    def test_existing_instruction_and_manual_removal(self):
        source = self.root / "web" / "CLAUDE.md"
        source.write_text("- Never run `npm install`. CI uses pnpm.\n")
        self.assertNotIn("permissionDecision",self.pre("npm install"))
        self.assertIn("CLAUDE.md line 1",self.pre("cd web && npm install")["additionalContext"])
        self.assertEqual(self.pre("cd web && npm install")["permissionDecision"], "deny")
        source.write_text("Use npm install.\n")
        self.assertNotIn("permissionDecision",self.pre("cd web && npm install"))

    def test_release_tag_applies_to_current_history(self):
        subprocess.run(["git","-c","user.name=Demo","-c","user.email=demo@example.invalid",
                        "commit","--allow-empty","-qm","fixture"],cwd=self.root,check=True)
        self.call("remember",dict(self.rule,until_tag="v2"))
        self.assertIn("pnpm",self.pre("cd web && ls")["additionalContext"])
        subprocess.run(["git","tag","v2"],cwd=self.root,check=True)
        self.assertNotIn("additionalContext",self.pre("cd web && ls"))

    def test_recovery_hint_is_session_specific_and_consumed(self):
        def event(name, session):
            reply = self.invoke("hook.py",dict(hook_event_name=name,cwd=str(self.root),session_id=session))
            return reply["hookSpecificOutput"].get("additionalContext","")
        event("PostToolUseFailure","first")
        self.assertEqual(event("PostToolUse","other"),"")
        self.assertIn("verify the cause",event("PostToolUse","first"))
        self.assertEqual(event("PostToolUse","first"),"")

    def test_graph_provenance_revision_and_retirement(self):
        def graph(**filters):
            return json.loads(self.call("decision_graph",filters)["content"][0]["text"])
        self.call("remember",self.rule)
        old = graph(speaker="MIRA")
        self.assertIn("recorded_at", {edge["relation"] for edge in old["edges"]})
        self.assertNotIn("agreed_on", {edge["relation"] for edge in old["edges"]})
        self.call("remember",dict(self.rule,role="Build lead",agreed_on="2026-10-12"))
        current = graph(role="build lead",scope="web",agreed_on="2026-10-12")
        links = {e["relation"]:e for e in current["edges"]}
        self.assertEqual(links["decided"]["role"], "Build lead")
        self.assertEqual(links["decided"]["to"], links["supported_by"]["from"])
        self.assertEqual(current["nodes"][0]["id"],old["nodes"][0]["id"])
        self.assertFalse(graph(scope="api")["edges"])
        self.call("retire",dict(topic="deps",scope="web"))
        self.assertFalse(graph()["edges"])
        self.assertTrue(graph(state="retired")["edges"])

    def test_readable_index_and_git_policy(self):
        index = self.root / ".project-memory" / "DECISIONS.md"
        self.call("remember", dict(self.rule, role="Build lead", until_file="released"))
        snapshot = index.read_text()
        for value in ("## Active", "Use pnpm", "Mira (Build lead)", "CI verifies", "user decision", "`web`", "released"):
            self.assertIn(value, snapshot)
        status = subprocess.check_output(["git","status","--porcelain"],cwd=self.root,text=True)
        self.assertNotIn(".project-memory",status)
        for suffix in ("-journal", "-wal", "-shm"):
            (index.parent / ("memory.sqlite3" + suffix)).touch()
        staged = subprocess.check_output(["git", "add", "-An"], cwd=self.root, text=True)
        self.assertNotIn(".project-memory", staged)

        self.call("remember",dict(self.rule,decision="Use bun", until_file="released"))
        index.unlink()
        self.call("inventory",{})
        self.assertIn("Use bun",index.read_text())
        self.assertNotIn("Use pnpm",index.read_text())
        (self.root/"released").touch()
        self.call("inventory",{})
        self.assertIn("## Expired",index.read_text())
        self.call("retire",dict(topic="deps",scope="web"))
        self.assertIn("## Retired",index.read_text())

    def test_malformed_hook_fails_quietly(self):
        result = subprocess.run([sys.executable,"-B",SCRIPTS/"hook.py"],input="{}",
                                text=True,capture_output=True,check=True)
        self.assertEqual(result.stdout,"")
        self.assertNotIn("Traceback",result.stderr)

    def test_locked_hook_skips_without_traceback(self):
        import sqlite3
        self.call("remember", self.rule)
        db = sqlite3.connect(self.root / ".project-memory" / "memory.sqlite3")
        self.addCleanup(db.close)
        db.execute("BEGIN EXCLUSIVE")
        event = dict(hook_event_name="UserPromptSubmit", cwd=str(self.root), prompt="hello")
        result = subprocess.run([sys.executable, "-B", SCRIPTS / "hook.py"],
                                input=json.dumps(event), text=True, capture_output=True,
                                timeout=15, check=True)
        self.assertEqual(result.stdout, "")
        self.assertIn("OperationalError", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_scoped_recall_budget(self):
        for i in range(12):
            self.call("remember",dict(self.rule,topic=f"topic-{i}",decision=f"Convention {i}"))
        for response in [self.pre("cd web && ls"), self.invoke("hook.py", dict(
                hook_event_name="UserPromptSubmit", cwd=str(self.root/"web"), prompt="hello"))["hookSpecificOutput"]]:
            context=response["additionalContext"]
            self.assertEqual(context.count("Convention "),7)
            self.assertIn("5 more decisions apply",context)
            self.assertIn("inventory",context)

    def test_old_specific_decision_wins_slot(self):
        self.call("remember",dict(self.rule,scope="web/ui",decision="UI convention"))
        for i in range(8):
            self.call("remember",dict(self.rule,scope=".",topic=f"root-{i}",decision=f"Root {i}"))
        self.assertTrue(self.pre("cd web/ui && ls")["additionalContext"].startswith("UI convention"))

    def test_repeated_wrapped_commands(self):
        for spelling in ["NODE_ENV=x npm install", "/usr/bin/env npm install",
                         "env NODE_ENV=x npm install", "(npm install)", "bash -c 'npm install'"]:
            with self.subTest(spelling=spelling):
                # Distinct scopes give each spelling a fresh violation counter.
                scope="case"+str(len(list(self.root.glob("case*"))))
                (self.root/scope).mkdir()
                self.call("remember",dict(self.rule,scope=scope))
                command=f"cd {scope} && {spelling}"
                self.assertNotIn("permissionDecision",self.pre(command))
                self.assertEqual(self.pre(command)["permissionDecision"],"deny")
                for harmless in ("npx npm install", "echo '(npm install)'", "echo done # ; npm install"):
                    self.assertNotIn("permissionDecision",self.pre(f"cd {scope} && {harmless}"))
