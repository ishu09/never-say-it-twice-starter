"""Transactional, project-local memory. No third-party dependencies."""
import datetime
import json
from pathlib import Path
import re
import shlex
import sqlite3
import subprocess

FIELDS = {"topic", "scope", "decision", "why", "speaker", "source", "anchor",
          "until_tag", "until_file", "forbid", "task", "role", "agreed_on"}
SECRET = re.compile(r"(?i)(?:\.env\b|private.key|bearer\s+|://[^ /]+@|\b(?:token|secret|password|credential|api.key)\s*[:=]|(?:sk-|gh[pousr]_|github_pat_|AKIA|xox[baprs]-)[\w-]{8,}|\b[A-Z_][A-Z_0-9]*=\S|[\w+/=-]{36,})")


def root_for(cwd):
    result = subprocess.run(["git", "-C", str(cwd), "rev-parse", "--show-toplevel"],
                            capture_output=True, text=True)
    return Path(result.stdout.strip() if result.returncode == 0 else cwd).resolve()


def database(root):
    folder = root / ".project-memory"
    if folder.is_symlink():
        raise ValueError("Unsafe memory directory")
    folder.mkdir(mode=0o700, exist_ok=True)
    path = folder / "memory.sqlite3"
    if any(p.is_symlink() for p in folder.iterdir()):
        raise ValueError("Unsafe memory file")
    db = sqlite3.connect(path, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA secure_delete=ON")
    db.execute("""CREATE TABLE IF NOT EXISTS rules
        (scope TEXT, topic TEXT, data TEXT, recorded TEXT, state TEXT,
         misses INTEGER DEFAULT 0, PRIMARY KEY(scope, topic))""")
    return db


def relative(value):
    path = Path(value)
    if path.is_absolute() or ".." in path.parts or path.parts[:1] in [(".git",), (".project-memory",)]:
        raise ValueError("Use a project-relative path")
    return path.as_posix()


def save(db, root, raw):
    if set(raw) - FIELDS or any(not isinstance(v, str) or len(v) > 400 or
                               SECRET.search(v) or not v.isprintable() for v in raw.values()):
        raise ValueError("Unsafe or oversized memory field")
    data = {k: v.strip() for k, v in raw.items() if v.strip()}
    # Match even low-entropy values, which token-pattern checks cannot detect.
    for folder in {root, root / relative(data.get("scope", "."))}:
        if not folder.resolve().is_relative_to(root):
            raise ValueError("Scope escapes project")
        for envfile in folder.glob(".env*"):
            if envfile.is_symlink() or not envfile.is_file():
                continue
            with envfile.open(errors="replace") as stream:
                for line in stream:
                    assignment = re.match(r"^(?:export\s+)?[\w]+\s*=\s*(.*)", line.strip())
                    if assignment:
                        value = assignment[1].split(" #", 1)[0].strip().strip("\"'")
                        if value and any(value in field for field in data.values()):
                            raise ValueError("Field overlaps a local environment value")
    if not all(data.get(k) for k in ("topic", "decision", "why", "speaker", "source")):
        raise ValueError("Decision, topic, rationale, speaker and source are required")
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", data["topic"]):
        raise ValueError("Use a lowercase hyphenated topic")
    for key in ("scope", "anchor", "until_file"):
        if key in data:
            data[key] = relative(data[key])
    if data.get("agreed_on"):
        try:
            data["agreed_on"] = datetime.date.fromisoformat(data["agreed_on"]).isoformat()
        except ValueError:
            raise ValueError("Agreement date must be a calendar date (YYYY-MM-DD)")
    if data.get("anchor") and not (root / data["anchor"]).exists():
        raise ValueError("Anchor must exist when recorded")
    if data.get("until_tag") and not re.fullmatch(r"[\w][\w./-]{0,80}", data["until_tag"]):
        raise ValueError("Invalid tag")
    if data.get("forbid") and not re.fullmatch(r"[\w./-]+(?: [\w./-]+)*", data["forbid"]):
        raise ValueError("Guard requires literal command words")
    scope = data.setdefault("scope", ".")
    payload = json.dumps(data, sort_keys=True)
    db.execute("""INSERT INTO rules(scope,topic,data,recorded,state) VALUES(?,?,?,?,'active')
        ON CONFLICT(scope,topic) DO UPDATE SET data=excluded.data,recorded=excluded.recorded,
        state='active',misses=0 WHERE rules.data != excluded.data OR rules.state != 'active'""",
        (scope, data["topic"], payload, datetime.datetime.now(datetime.timezone.utc).isoformat()))


def refresh(db, root):
    for row in db.execute("SELECT * FROM rules WHERE state='active'").fetchall():
        data = json.loads(row["data"])
        state = None
        if data.get("until_file") and (root / data["until_file"]).exists():
            state = "expired"
        elif data.get("until_tag") and subprocess.run(
            ["git", "-C", str(root), "merge-base", "--is-ancestor", "refs/tags/" + data["until_tag"], "HEAD"],
            capture_output=True).returncode == 0:
            state = "expired"
        elif data.get("anchor") and not (root / data["anchor"]).exists():
            state = "stale"
        if state:
            db.execute("UPDATE rules SET state=? WHERE scope=? AND topic=?", (state,row["scope"],row["topic"]))


def active(db, root, path, text):
    try:
        local = path.resolve().relative_to(root)
    except ValueError:
        return
    for row in db.execute("SELECT * FROM rules WHERE state='active' ORDER BY recorded DESC"):
        data = json.loads(row["data"])
        scope = Path(row["scope"])
        if scope != local and scope not in local.parents:
            continue
        if data.get("task") and not re.search(r"\b" + re.escape(data["task"]) + r"\b", text, re.I):
            continue
        yield row, data


def commands(command, cwd):
    # Quoted strings stay arguments. Track literal cd within common shell chains.
    lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|")
    lexer.whitespace_split = True
    args = []
    for token in [*lexer, ";"]:
        if token in (";", "&&", "||", "|", "&"):
            if args[:1] == ["cd"] and len(args) == 2:
                cwd = (cwd / args[1]).resolve()
            elif args:
                yield cwd, args
            args = []
        else:
            args.append(token)


def summary(row, data):
    return (f"{data['decision']} — {data['why']} "
            f"[{data['speaker']}, {row['recorded'][:10]}, {data['source']}, scope {row['scope']}]")


def written_guard(db, root, cwd, args):
    """Match explicit whole-line bans in ancestor instruction files on each attempt."""
    import hashlib
    if not cwd.is_relative_to(root):
        return None
    pattern = re.compile(r"^\s*(?:[-*]\s+)?(?:never|do not|don't) (?:run|use) `([\w./ -]+)`(?:[.,;: —-].*)?$", re.I)
    for folder in (cwd, *cwd.parents):
        source = folder / "CLAUDE.md"
        if source.is_file() and not source.is_symlink() and source.stat().st_size <= 262144:
            for number, line in enumerate(source.read_text(errors="replace").splitlines(), 1):
                match = pattern.fullmatch(line)
                if match and args[:len(match[1].split())] == match[1].split():
                    locator = str(source.relative_to(root))
                    key = hashlib.sha256((locator + "\n" + match[1]).encode()).hexdigest()
                    db.execute("CREATE TABLE IF NOT EXISTS violations (id TEXT PRIMARY KEY, attempts INTEGER)")
                    previous = db.execute("SELECT attempts FROM violations WHERE id=?", (key,)).fetchone()
                    db.execute("INSERT INTO violations VALUES(?,1) ON CONFLICT(id) DO UPDATE SET attempts=attempts+1", (key,))
                    return bool(previous), f"Command conflicts with {locator} line {number}. Consult the current instruction."
        if folder == root:
            break
    return None
