"""Exercise experiment orchestration with a deterministic CLI substitute."""
from pathlib import Path
from contextlib import redirect_stdout
from io import StringIO
import csv
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"benchmark"))
import compare


class Benchmark(unittest.TestCase):
    def test_pairing_edit_validation_scoring_and_token_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=root/"src"
            subprocess.run(["git","init","-q",src],check=True)
            (src/"docs").mkdir()
            (src/compare.FILE).write_text("Example\n")
            compare.run(["git","add","docs"],src)
            compare.run(["git","-c","user.name=Test","-c","user.email=a@example.invalid",
                         "commit","-qm","fixture"],src)
            sessions=[]
            def fake_turn(project,enabled,model,prompt):
                sessions.append((enabled,prompt))
                metrics=dict(input_tokens=10,cache_read_input_tokens=5,cache_creation_input_tokens=3,
                             output_tokens=2,wall_seconds=1)
                if prompt==compare.RECALL:
                    return ("willow abc12345" if enabled else "UNKNOWN"),metrics
                with (project/compare.FILE).open("a") as out:
                    out.write(compare.LINE+"\n")
                return "Edited",metrics
            args=SimpleNamespace(source=src,revision="HEAD",output=root/"out",pairs=2,model="test-model")
            real_run = compare.run

            def run_without_claude(command, *args, **kwargs):
                if command == ["claude", "--version"]:
                    return "test fixture"
                return real_run(command, *args, **kwargs)

            with patch.object(compare, "run", run_without_claude), patch.object(compare, "turn", fake_turn):
                with patch.object(compare.secrets, "token_hex", return_value="abc12345"), redirect_stdout(StringIO()):
                    compare.experiment(args)
            self.assertEqual([x[0] for x in sessions[::2]],[False,True,True,False])
            with (args.output/"turns.csv").open() as out:
                rows=list(csv.DictReader(out))
            self.assertEqual(len(rows),8)
            summary=(args.output/"summary.md").read_text()
            self.assertIn("| baseline | 0/2 | 1.0 | n/a | 20.0 | 40.0 |",summary)
            self.assertIn("| plugin | 2/2 |",summary)

    def test_cli_error_details(self):
        response = subprocess.CompletedProcess([],1,'{"api_error":"request_timeout","result":"Invalid model"}',"  diagnostic  ")
        with patch.object(subprocess,"run",return_value=response):
            with self.assertRaisesRegex(RuntimeError, r"exit 1.*request_timeout.*Invalid model.*stderr=diagnostic"):
                compare.turn(Path.cwd(),False,"invalid-model","hi")
