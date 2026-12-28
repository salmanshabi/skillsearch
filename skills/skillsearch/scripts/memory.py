"""Owner-only, explicitly saved metadata. No transcripts, cached prompts or credentials."""

import json
import os
import re
import tempfile
import time
from datetime import date
from pathlib import Path

from materialize import directory, readable

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None
    import msvcrt

NAME = r"[a-z0-9]+(?:-[a-z0-9]+)*"
KEY = r"(?:skill|plugin|prompt|id|local):[a-zA-Z0-9][a-zA-Z0-9_.:@-]{0,149}"
PRIVATE = re.compile(
    r"(?i)(?:https?://|[/~]?(?:Users|home|private|tmp|var|root)/|[a-z]:\\|~[/\\]|(?:api[_ -]?key|passwd|password|secret|token|authorization|credential)\s*(?:[:=]|\bis\b)|bearer\s+|\b(?:sk-|ghp_|github_pat_|xox[baprs]-|AKIA)[\w-]{10,}|-----BEGIN|[\w.+-]+@[\w.-]+\.[A-Za-z]+|[a-zA-Z0-9_+/]{38,}=*)"
)


def plain(value, limit=320):
    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > limit
        or PRIVATE.search(value)
        or not value.isprintable()
    ):
        raise ValueError(
            "Use a short, sanitized description with no personal paths, credentials or contact details."
        )
    return value.strip()


def slug(name):
    if not re.fullmatch(NAME, plain(name, 64)) or name.split("-")[0] == "skillsearch":
        raise ValueError("Use a lowercase hyphenated name other than skillsearch.")
    return name


def shared(path):
    """Report POSIX access beyond the owner. Windows mode bits do not describe its ACLs."""
    return os.name != "nt" and bool(path.stat().st_mode & 0o077)


def acquire(lock):
    """Wait for an exclusive lock. Closing the file releases it."""
    if fcntl:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return
    deadline = time.monotonic() + 30
    while True:
        try:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            return
        except OSError:
            if time.monotonic() > deadline:
                raise
            time.sleep(0.1)


def config():
    return directory(Path.home().resolve(), ".config", "skillsearch")


def read():
    path = config() / "state.json"
    if not path.exists() and not path.is_symlink():
        return {"version": 1, "recipes": {}, "preferences": {}, "excluded": [], "sources": []}
    if not readable(path) or path.stat().st_size > 2_000_000 or shared(path):
        raise ValueError("Expected a private regular state.json under 2 MB (0600).")
    state = json.loads(path.read_text("utf-8"))
    if (
        not isinstance(state, dict)
        or state.get("version") != 1
        or any(
            not isinstance(state.get(k), t)
            for k, t in (
                ("recipes", dict),
                ("preferences", dict),
                ("excluded", list),
                ("sources", list),
            )
        )
    ):
        raise ValueError("Unexpected skillsearch memory format. Preserving the original.")
    return state


def update(fn):
    folder = directory(Path.home().resolve(), ".config", "skillsearch", create=True)
    with os.fdopen(
        os.open(
            folder / ".state.lock",
            os.O_CREAT | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0),
            0o600,
        ),
        "wb",
    ) as lock:
        acquire(lock)
        state = read()
        answer = fn(state)
        data = json.dumps(state, indent=2, ensure_ascii=False).encode()
        if len(data) > 2_000_000:
            raise ValueError("Memory is full. Remove unused entries first.")
        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(f.name, folder / "state.json")
        return answer


def excluded(state, project):
    return any(project.is_relative_to(Path(p)) for p in state["excluded"])


def require_allowed(state, project):
    if excluded(state, project):
        raise ValueError("This project is excluded from memory and history.")


def visible(state, project):
    if excluded(state, project):
        return {}
    return {
        n: r
        for n, r in state["recipes"].items()
        if not r.get("project") or not excluded(state, Path(r["project"]))
    }


def value_list(items, limit=24):
    if not isinstance(items, list) or len(items) > limit:
        raise ValueError("Expected a short list.")
    return list(dict.fromkeys(plain(item) for item in items))


def recipe(item):
    if not isinstance(item, dict) or set(item) - {
        "name",
        "goal",
        "keys",
        "steps",
        "checks",
        "settings",
    }:
        raise ValueError("Unexpected recipe fields.")
    out = {"name": slug(item.get("name")), "goal": plain(item.get("goal"))}
    for k in ("keys", "steps", "checks", "settings"):
        out[k] = value_list(item.get(k, []))
    if not out["keys"] or not all(
        re.fullmatch(KEY, k) and not k.split(":")[1].startswith("skillsearch") for k in out["keys"]
    ):
        raise ValueError("Include exact non-recursive resource keys.")
    if not out["steps"] or not out["checks"]:
        raise ValueError("Include at least one implementation step and one verification check.")
    return out


def save(state, project, args, lib):
    require_allowed(state, project)
    if args.action == "import":
        file = args.file
        if not readable(file) or file.stat().st_size > 50000:
            raise ValueError("Choose a small regular recipe JSON file.")
        data = recipe(json.loads(file.read_text("utf-8")))
    else:
        data = recipe(
            dict(
                name=args.name,
                goal=args.goal,
                keys=args.keys,
                steps=args.step,
                checks=args.check,
                settings=args.setting,
            )
        )
        files = []
        for path in args.file:
            f = (project / path).resolve(strict=True)
            if (
                f.is_file()
                and f.is_relative_to(project)
                and not any(part.startswith(".") for part in f.relative_to(project).parts)
            ):
                files.append(plain(f.relative_to(project).as_posix()))
            else:
                raise ValueError("Use project-relative, non-hidden source files.")
        data.update(
            project=str(project), files=files, lessons=value_list(args.lesson), outcome=args.outcome
        )
    name = data["name"]
    if name in state["recipes"] and not args.replace:
        raise ValueError("Workflow exists. Use --replace to revise a known workflow.")
    missing = [k for k in data["keys"] if k not in lib.by_key]
    if args.action == "save" and missing:
        raise ValueError("Unknown resource keys. Check search results before saving.")
    data["date"] = date.today().isoformat()
    if args.action == "import":
        data["outcome"] = "unverified"
    state["recipes"][name] = data
    return {"saved": name, "outcome": data["outcome"], "unavailable": missing}


def export(data, path):
    # Never include private project paths, files, notes, performance history or payloads.
    public = recipe({k: data[k] for k in ("name", "goal", "keys", "steps", "checks", "settings")})
    if any(k.startswith(("local:", "id:")) for k in public["keys"]):
        raise ValueError(
            "Replace machine-specific keys with portable catalogue keys before sharing."
        )
    with os.fdopen(
        os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w", encoding="utf-8"
    ) as f:
        json.dump(public, f, ensure_ascii=False, indent=2)
    return {
        "exported": str(path),
        "review": "Check all names, steps and settings before sharing. No bundles included.",
    }


def manage(state, project, args):
    op = args.operation
    values = args.values
    if op == "list":
        return {
            "workflows": [
                {"name": n, "goal": r["goal"], "outcome": r["outcome"], "date": r["date"]}
                for n, r in visible(state, project).items()
            ],
            "excluded_here": excluded(state, project),
        }
    if op == "profile":
        return {
            "preferences": state["preferences"],
            "sources": state["sources"],
            "excluded": state["excluded"],
        }
    if op in ("exclude", "include"):
        path = str(project)
        if op == "exclude" and path not in state["excluded"]:
            state["excluded"].append(path)
        elif op == "include" and path in state["excluded"]:
            state["excluded"].remove(path)
        return {"excluded_here": excluded(state, project)}
    if op in ("source", "remove-source"):
        if len(values) != 1:
            raise ValueError("Specify one local prompt folder or JSON catalogue.")
        path = Path(values[0]).expanduser().absolute()
        if op == "source":
            if (
                path.resolve() != path
                or path in (Path.home(), Path("/"))
                or not (path.is_dir() or (readable(path) and path.suffix in (".json", ".html")))
            ):
                raise ValueError(
                    "Choose an existing, dedicated folder or library without symbolic links."
                )
            if str(path) not in state["sources"]:
                state["sources"].append(str(path))
        else:
            state["sources"].remove(str(path))
        return {"sources": state["sources"]}
    if op in ("prefer", "avoid", "reset"):
        if not values:
            raise ValueError("Specify a preference such as 'cinematic motion' or a resource key.")
        for term in value_list(values):
            if op == "reset":
                state["preferences"].pop(term, None)
            else:
                state["preferences"][term] = op
        return {"preferences": state["preferences"]}
    if len(values) != 1 or values[0] not in state["recipes"]:
        raise ValueError("Specify one existing workflow name.")
    name = values[0]
    if op == "forget":
        del state["recipes"][name]
        return {"forgotten": name}
    require_allowed(state, project)
    if name not in visible(state, project):
        raise ValueError("Workflow excluded.")
    return state["recipes"][name]


def related(state, project, query, here=False):
    from intent import enrich
    from rank import words

    plain_terms = set(words(query))
    tokens = plain_terms | enrich(query)
    hits = []
    for n, r in visible(state, project).items():
        same = r.get("project") == str(project)
        if here and not same:
            continue
        text = " ".join([n, r["goal"], *r["steps"], *r["keys"], *r["settings"]])
        common = tokens & (set(words(text)) | enrich(text))
        named = bool(
            re.search(
                r"(?<![\w-])" + re.escape(n).replace(r"\-", r"[-\s]+") + r"(?![\w-])",
                query.casefold(),
            )
        )
        if (
            not named
            and not (
                common
                - {
                    "animation",
                    "test",
                    "design",
                    "motion",
                    "video",
                    "skill",
                    "3d",
                    "form",
                    "plugin",
                    "prompt",
                    "make",
                    "check",
                    "text",
                    "more",
                    "like",
                    "page",
                    "task",
                    "project",
                    "same",
                    "need",
                    "thing",
                    "used",
                    "before",
                    "time",
                    "still",
                    "went",
                    "move",
                    "moves",
                    "moved",
                }
            )
            and query.strip() != n
        ):
            continue
        shared = plain_terms & set(words(" ".join([n, r["goal"]])))
        specific = named or len(shared) >= 2 or (len(plain_terms) == 1 and bool(shared))
        weight = (
            (100 if named else 0)
            + len(common) * 3
            + int(same)
            + int(r["outcome"] == "accepted") * 2
        )
        hits.append(
            (
                weight,
                {
                    "name": n,
                    "goal": r["goal"],
                    "outcome": r["outcome"],
                    "keys": r["keys"],
                    "same_project": same,
                    "specific": specific,
                    "named": named,
                },
            )
        )
    return [r for _, r in sorted(hits, key=lambda x: -x[0])[:4]]
