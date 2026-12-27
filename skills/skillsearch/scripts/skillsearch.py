#!/usr/bin/env python3
"""Search and apply project resources. Requires Python 3.9+."""

import argparse
import json
import subprocess
import sys
import zipfile
from pathlib import Path

# Python -I omits the script folder. Load only these trusted sibling modules.
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from history import recall  # noqa: E402
from lanes import DEFAULTS, categories  # noqa: E402
from library_next import Library, key  # noqa: E402
from materialize import HOSTS, clone, install, plugin, previous  # noqa: E402
from rank import group, search, signals  # noqa: E402


def parse():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--host", choices=HOSTS, required=True)
    p.add_argument("--project", type=Path, default=Path.cwd())
    src = p.add_mutually_exclusive_group()
    src.add_argument(
        "--library", type=str, help="Absolute path to a library JSON file or offline HTML export"
    )
    src.add_argument(
        "--live", metavar="HTTPS_URL", help="Compatible encrypted catalogue with hidden password prompt"
    )
    commands = p.add_subparsers(dest="action", required=True)
    q = commands.add_parser("search", help="Rank relevant entries using a task and project signals")
    q.add_argument("query", nargs="?", default="")
    q.add_argument("--category", choices=["all", *DEFAULTS], default="all")
    q.add_argument("--type", choices=("all", "skill", "prompt", "plugin", "reference"), default="all")
    q.add_argument("--limit", type=int, default=4, choices=range(1, 21), metavar="1-20")
    h = commands.add_parser("history", help="Find prior skill use in local chats only when requested")
    h.add_argument("query")
    h.add_argument("--category", choices=["all", *DEFAULTS], default="all")
    h.add_argument("--scope", choices=["project", "all"], default="project")
    h.add_argument("--source", choices=["codex", "claude", "both"], default="both")
    h.add_argument(
        "--max-files", type=int, default=200, help="Recent file limit across hosts, or 0 for all"
    )
    h.add_argument("--limit", type=int, default=5, choices=range(1, 21), metavar="1-20")
    commands.add_parser(
        "status", help="Inspect stack and project-local resources without reading the catalogue"
    )
    for name, help_text in (
        ("show", "Read briefs, requirements and source links"),
        ("apply", "Install bundles or locate plugin capabilities"),
        ("clone", "Check out GitHub source or materialize a private package"),
    ):
        sub = commands.add_parser(name, help=help_text)
        sub.add_argument("keys", nargs="+")
        if name == "apply":
            sub.add_argument(
                "--install-plugin",
                action="store_true",
                help="Allow Claude Code to install a missing parent plugin at local scope",
            )
    args = p.parse_args()
    if args.action == "history" and (args.max_files < 0 or args.live):
        p.error("History requires a nonnegative file limit and a local library.")
    if getattr(args, "install_plugin", False) and args.host != "claude":
        p.error("--install-plugin requires --host claude. Use Codex's native plugin tools for Codex.")
    return args


def describe(lib, row):
    result = {
        k: row[k]
        for k in (
            "type",
            "title",
            "family",
            "topic",
            "method",
            "summary",
            "note",
            "parent",
            "repo",
            "site",
            "access",
            "cue",
            "prompt",
            "interaction",
            "artBrief",
            "market",
            "extra",
            "originalName",
            "body",
            "keywords",
        )
        if row.get(k)
    }
    result["categories"] = sorted(categories(row))
    if row.get("parent"):
        parent = lib.ids[row["parent"]]
        result["via"] = key(parent)
        result["requirements"] = parent.get("note", "")
    if row.get("count"):
        result["contents"] = {r["title"]: key(r) for r in lib.rows if r.get("parent") == row["id"]}
    if row.get("slug"):
        result["folder_name"] = row.get("originalName", row["slug"])
    return result


def report(data):
    print(json.dumps(data, ensure_ascii=False, indent=2))


def main():
    args = parse()
    project = args.project.expanduser().resolve(strict=True)
    if not project.is_dir():
        raise ValueError("Choose a project directory.")
    base = {"project": str(project), "host": args.host}
    if args.action in ("status", "search"):
        base.update(stack=signals(project), present=previous(project, args.host))
        if args.action == "status":
            report(base)
            return 0
    lib = Library(args)
    if args.action == "history":
        report(
            recall(
                lib,
                project,
                args.query,
                args.scope,
                args.source,
                args.category,
                args.limit,
                args.max_files,
                args.host,
            )
        )
        return 0
    base["library"] = lib.source
    if args.action == "search":
        base["category"] = args.category
        base["matches"] = search(lib, args.query, project, args.type, args.limit, args.category)
        report(base)
        return 0
    rows = [lib.get(k) for k in dict.fromkeys(args.keys)]
    if args.action == "show":
        report({key(r): describe(lib, r) for r in rows})
        return 0
    if project == Path.home().resolve() or project == project.parent:
        raise ValueError("Choose a project folder, not the home or filesystem root.")
    if any(group(r) == "reference" for r in rows):
        raise ValueError("Reference-only entries cannot be installed. Open their details with show.")
    targets = [r.get("originalName", r["slug"]) for r in rows if r.get("slug")]
    if len(set(targets)) != len(targets):
        raise ValueError("Two packages use the same folder. Select one version.")
    results = base["results"] = {}
    ok = True
    for r in rows:
        try:
            if args.action == "clone":
                result = clone(lib, r, project, args.host)
            elif r.get("slug"):
                result = install(lib, r, project, args.host)
            else:
                result = plugin(lib, r, project, args.host, args.install_plugin)
            if result["status"] == "unavailable":
                ok = False
        except (
            OSError,
            ValueError,
            TypeError,
            KeyError,
            zipfile.BadZipFile,
            subprocess.SubprocessError,
        ) as err:
            result = {"status": "failed", "reason": str(err)}
            ok = False
        results[key(r)] = result
    report(base)
    return 0 if ok else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        zipfile.BadZipFile,
        subprocess.SubprocessError,
    ) as err:
        print("skillsearch: " + str(err), file=sys.stderr)
        sys.exit(1)
