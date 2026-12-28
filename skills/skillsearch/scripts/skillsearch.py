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
import author
import discovery
import memory
import planner
import review
from distribution import CORE, NAMES, VERSION
from history import recall
from intent import concepts
from lanes import DEFAULTS, categories
from library_next import Library, key
from materialize import HOSTS, clone, install, plugin, previous
from rank import group, search, signals


def parse():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--version", action="version", version="skillsearch " + VERSION)
    p.add_argument("--host", choices=HOSTS, required=True)
    p.add_argument("--project", type=Path, default=Path.cwd())
    src = p.add_mutually_exclusive_group()
    src.add_argument(
        "--library", type=str, help="Absolute path to a library JSON file or offline HTML export"
    )
    src.add_argument(
        "--live",
        metavar="HTTPS_URL",
        help="Compatible encrypted catalogue with hidden password prompt",
    )
    commands = p.add_subparsers(dest="action", required=True)
    q = commands.add_parser("search", help="Rank relevant entries using a task and project signals")
    q.add_argument("query", nargs="?", default="")
    q.add_argument("--category", choices=["all", *DEFAULTS], default="all")
    q.add_argument(
        "--type", choices=("all", "skill", "prompt", "plugin", "reference"), default="all"
    )
    q.add_argument("--limit", type=int, default=4, choices=range(1, 21), metavar="1-20")
    for name in ("stack", "audit", "visual"):
        a = commands.add_parser(name)
        a.add_argument("query", nargs="?", default="")
        a.add_argument("--category", choices=["all", *DEFAULTS], default="all")
        if name == "visual":
            a.add_argument("--media", type=Path)
            a.add_argument("--frames", type=Path)
    commands.add_parser("doctor")
    a = commands.add_parser("memory")
    a.add_argument(
        "operation",
        choices=[
            "list",
            "profile",
            "show",
            "prefer",
            "avoid",
            "reset",
            "forget",
            "exclude",
            "include",
            "source",
            "remove-source",
        ],
    )
    a.add_argument("values", nargs="*")
    a = commands.add_parser("save")
    a.add_argument("name")
    a.add_argument("keys", nargs="+")
    a.add_argument("--goal", required=True)
    for field in ("step", "setting", "lesson", "check", "file"):
        a.add_argument(
            "--" + field, action="append", default=[], required=field in ("step", "check")
        )
    a.add_argument(
        "--outcome", choices=["accepted", "rejected", "unverified"], default="unverified"
    )
    a.add_argument("--replace", action="store_true")
    a = commands.add_parser("import")
    a.add_argument("file", type=Path)
    a.add_argument("--replace", action="store_true")
    a = commands.add_parser("export")
    a.add_argument("name")
    a.add_argument("file", type=Path)
    a = commands.add_parser("run")
    a.add_argument("name")
    a = commands.add_parser("create")
    a.add_argument("name")
    a.add_argument("--recipe")
    a.add_argument("--spec", type=Path)
    a.add_argument("--install", action="store_true")
    h = commands.add_parser(
        "history",
        aliases=["recall"],
        help="Find prior skill use in local chats only when requested",
    )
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
            sub.add_argument(
                "--everywhere",
                action="store_true",
                help="Install in the personal folder for every project, or a plugin at user scope",
            )
    args = p.parse_args()
    if args.action in ("history", "recall") and (args.max_files < 0 or args.live):
        p.error("History requires a nonnegative file limit and a local library.")
    if getattr(args, "install_plugin", False) and args.host != "claude":
        p.error(
            "--install-plugin requires --host claude. Use Codex's native plugin tools for Codex."
        )
    if args.live and args.action not in ("show", "clone", "search", "apply"):
        p.error("This command requires a local library.")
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
            "source_label",
            "locations",
            "requires_plugin",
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
    state = memory.read()
    op = args.action
    if op == "memory":

        def manage(data):
            return memory.manage(data, project, args)

        report(
            manage(state)
            if args.operation in ("show", "list", "profile")
            else memory.update(manage)
        )
        return 0
    if op == "create":
        if project in (project.parent, Path.home().resolve()):
            raise ValueError("Choose a project folder.")
        report(author.create(args, state, project))
        return 0
    if op == "export":
        workflow = memory.visible(state, project).get(args.name)
        if not workflow:
            raise ValueError("Unknown or excluded workflow.")
        report(memory.export(workflow, args.file))
        return 0
    try:
        lib = Library(args)
    except (ValueError, OSError, KeyError, TypeError):
        if op == "doctor":
            report(
                {
                    "ready": False,
                    "issues": [
                        "Cannot load configured library. Check its path, format and permissions."
                    ],
                    "version": VERSION,
                }
            )
            return 0
        raise
    if op in ("history", "recall"):
        memory.require_allowed(state, project)
        if op == "recall":
            discovery.inspect(lib, project, args.host, state)
        data = recall(
            lib,
            project,
            args.query,
            args.scope,
            args.source,
            args.category,
            args.limit,
            args.max_files,
            args.host,
            state["excluded"],
        )
        if op == "recall":
            data["workflows"] = memory.related(state, project, args.query, args.scope == "project")
            keys = []
            for match in data["matches"]:
                if match.get("same_task") and match["evidence"] in ("invoked", "read instructions"):
                    known = match["keys"] or ["skill:" + match["skill"]]
                    current = [k for k in known if k in lib.by_key]
                    if len(current) == 1:
                        keys.append(current[0])
            if keys:
                data["candidate"] = planner.stack(
                    lib, project, args.host, args.query, args.category, keys[:5]
                )
            elif data["workflows"] and data["workflows"][0]["outcome"] == "accepted":
                data["candidate"] = planner.run_recipe(
                    lib, memory.visible(state, project)[data["workflows"][0]["name"]], args.host
                )
        report(data)
        return 0
    discovery.inspect(lib, project, args.host, state)
    if op in ("save", "import"):
        report(memory.update(lambda data: memory.save(data, project, args, lib)))
        return 0
    if op == "run":
        recipe = memory.visible(state, project).get(args.name)
        if not recipe:
            raise ValueError("Unknown or excluded workflow.")
        report(planner.run_recipe(lib, recipe, args.host))
        return 0
    if op == "doctor":
        report(dict(version=VERSION, **review.doctor(lib, project, args.host, state, NAMES, CORE)))
        return 0
    if op == "audit":
        report(review.audit(lib, project, args.host, args.category, args.query))
        return 0
    if op in ("search", "stack", "visual"):
        base["library"] = lib.source
        base["category"] = args.category
        base["concepts"] = [c.label for c in concepts(args.query)]
        workflows = memory.related(state, project, args.query)
        if workflows:
            base["workflows"] = workflows
            for r in reversed(workflows):
                for k in r["keys"]:
                    lib.feedback[k] = {
                        "accepted": 26 if r["specific"] else 3,
                        "rejected": -14,
                        "unverified": 0,
                    }[r["outcome"]]
        if op == "visual":
            if args.frames and not args.media:
                raise ValueError("Choose a local --media file before extracting frames.")
            if args.media:
                base["media"] = review.visual(args.media, args.frames)
            if not args.query:
                base["next"] = (
                    "Use vision to inspect the supplied reference and rerun visual with a description of the observed effect."
                )
                report(base)
                return 0
        if op == "search":
            base["matches"] = search(lib, args.query, project, args.type, args.limit, args.category)
            if not base["matches"]:
                base["gap"] = (
                    "No reliable local match. Describe the behavior another way or propose a new skill."
                )
        else:
            if not args.query:
                raise ValueError("Describe the desired outcome.")
            selected = [
                w
                for w in workflows
                if w["specific"]
                and w["outcome"] == "accepted"
                and (w["named"] or w["goal"].casefold() == args.query.strip().casefold())
            ]
            if op == "stack" and len(selected) == 1:
                recipe = memory.visible(state, project)[selected[0]["name"]]
                base.update(planner.run_recipe(lib, recipe, args.host, args.query))
            else:
                base.update(planner.stack(lib, project, args.host, args.query, args.category))
        if lib.warnings:
            base["inventory_warnings"] = len(lib.warnings)
        report(base)
        return 0
    rows = [lib.get(k) for k in dict.fromkeys(args.keys)]
    if args.action == "show":
        report({key(r): describe(lib, r) for r in rows})
        return 0
    everywhere = getattr(args, "everywhere", False)
    target = Path.home().resolve() if everywhere else project
    if not everywhere and (project == Path.home().resolve() or project == project.parent):
        raise ValueError("Choose a project folder, not the home or filesystem root.")
    if any(group(r) == "reference" for r in rows):
        raise ValueError(
            "Reference-only entries cannot be installed. Open their details with show."
        )
    targets = [r.get("originalName", r["slug"]) for r in rows if r.get("slug")]
    if len(set(targets)) != len(targets):
        raise ValueError("Two packages use the same folder. Select one version.")
    if everywhere:
        base["scope"] = "every project"
    results = base["results"] = {}
    ok = True
    for r in rows:
        try:
            owner = lib.owners.get(key(r), lib)
            if r.get("doc") and everywhere:
                raise ValueError("Already a local resource. Only library packages use --everywhere.")
            if r.get("doc"):
                result = discovery.use_local(r, args.host)
            elif args.action == "clone":
                result = clone(owner, r, project, args.host)
            elif r.get("slug"):
                result = install(owner, r, target, args.host)
            else:
                result = plugin(owner, r, project, args.host, args.install_plugin, everywhere)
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
    for stream in (sys.stdout, sys.stderr):
        # Windows pipes default to a legacy code page.
        stream.reconfigure(encoding="utf-8")
    try:
        sys.exit(main())
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        RuntimeError,
        zipfile.BadZipFile,
        subprocess.SubprocessError,
    ) as err:
        print("skillsearch: " + str(err), file=sys.stderr)
        sys.exit(1)
