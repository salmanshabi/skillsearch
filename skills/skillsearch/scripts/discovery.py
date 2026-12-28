"""Bounded inventory of local metadata. Do not load plugin code or prompt bodies."""

import hashlib
import json
import os
import re
from pathlib import Path
from types import SimpleNamespace

from library_next import STARTER, Library, key
from materialize import readable
from memory import PRIVATE

SAFE = r"[A-Za-z0-9][A-Za-z0-9_.-]{0,84}"


def ordinary(p):
    return not p.is_symlink() and p.resolve() == p


def children(path):
    if path.is_dir() and ordinary(path):
        for p in sorted(path.iterdir())[:1024]:
            if re.fullmatch(SAFE, p.name) and not p.is_symlink():
                yield p


def header(path):
    if not readable(path) or not ordinary(path):
        return {}
    with path.open("rb") as f:
        text = f.read(8192).decode("utf-8", "replace").replace("\r", "")
    if not text.startswith("---\n") or "\n---" not in text[4:]:
        return {}
    fields = {}
    for name, value in re.findall(
        r"(?m)^(name|description|title):[ \t]*(.*(?:\n[ \t]+.*)*)", text[4:].split("\n---", 1)[0]
    ):
        cleaned = " ".join(value.strip(" |>-\n'\"").split())[:600]
        if not PRIVATE.search(cleaned):
            fields[name] = cleaned
    return fields


def file_row(path, kind, source, host):
    meta = header(path)
    name = meta.get("name") or (path.parent.name if kind == "Skill" else path.stem)
    if not re.fullmatch(SAFE, name) or name.casefold().startswith("skillsearch"):
        return None
    return {
        "type": kind,
        "slug": name,
        "title": meta.get("title", name)[:100],
        "summary": meta.get("description", name.replace("-", " ")),
        "source_label": source,
        "doc": str(path),
        "host": host,
    }


def paths(project):
    return [
        ("project", project / ".agents", "codex"),
        ("project", project / ".codex", "codex"),
        ("project", project / ".claude", "claude"),
        ("personal", Path.home() / ".agents", "codex"),
        ("personal", Path(os.getenv("CODEX_HOME") or Path.home() / ".codex"), "codex"),
        ("personal", Path(os.getenv("CLAUDE_CONFIG_DIR") or Path.home() / ".claude"), "claude"),
    ]


def plugin_manifests(root, host):
    for market in children(root / "plugins/cache"):
        for plugin in children(market):
            versions = sorted(children(plugin), key=lambda v: v.stat().st_mtime, reverse=True)
            for v in versions:
                files = [v / ("." + host + "-plugin") / "plugin.json", v / "plugin.json"]
                manifest = next(
                    (
                        p
                        for p in files
                        if readable(p) and ordinary(p) and p.stat().st_size <= 131072
                    ),
                    None,
                )
                if not manifest:
                    continue
                try:
                    meta = json.loads(manifest.read_text("utf-8"))
                except ValueError:
                    continue
                if not isinstance(meta, dict):
                    continue
                name = meta.get("name") or plugin.name
                if (
                    not isinstance(name, str)
                    or not re.fullmatch(SAFE, name)
                    or name.startswith("skillsearch")
                ):
                    continue
                desc = str(meta.get("description") or name)[:360]
                yield {
                    "type": "Plugin",
                    "title": name,
                    "market": market.name,
                    "summary": name if PRIVATE.search(desc) else desc,
                    "source_label": "plugin cache",
                    "doc": str(manifest),
                    "host": host,
                }
                for child in children(v / "skills"):
                    doc = child / "SKILL.md"
                    if readable(doc):
                        item = file_row(doc, "Skill", "plugin guidance", host)
                        if item:
                            item["requires_plugin"] = name
                            yield item
                break


def inspect(lib, project, host, state):
    lib.catalogue_count = len(lib.by_key)
    lib.target_host = host
    lib.warnings = []
    lib.owners = {}
    lib.locations = {}
    lib.preferences = state["preferences"]
    lib.feedback = {}

    def add(row, owner=None):
        if not row:
            return
        k = key(row)
        if row.get("doc"):
            lib.locations.setdefault(k, []).append(
                {
                    field: row[field]
                    for field in ("source_label", "host", "doc", "requires_plugin")
                    if field in row
                }
            )
        if k in lib.by_key:
            if owner or (
                row.get("doc")
                and lib.by_key[k].get("doc")
                and lib.by_key[k]["doc"] != row["doc"]
                and row["host"] == lib.by_key[k]["host"]
            ):
                lib.warnings.append("Duplicate key. Review local versions of " + k)
            return
        if owner:
            row = dict(row, source_label="additional catalogue")
            lib.owners[k] = owner
        row["id"] = "extra-" + hashlib.sha256(k.encode()).hexdigest()[:20]
        lib.rows.append(row)
        lib.by_key[k] = row
        lib.ids[row["id"]] = row

    folders = [project / ".skillsearch/prompts", Path.home() / ".config/skillsearch/prompts"]
    for value in state["sources"]:
        path = Path(value)
        if path.is_dir():
            folders.append(path)
        elif path.is_absolute() and readable(path) and ordinary(path):
            try:
                other = Library(SimpleNamespace(live=None, library=str(path)))
                # Use the parent rather than rebinding member IDs across catalogues.
                for row in other.rows:
                    if row["type"] in ("Skill", "Prompt", "Plugin") and not row.get("parent"):
                        add(row, other)
            except (OSError, ValueError, KeyError, TypeError):
                lib.warnings.append("Could not read an additional catalogue. Check memory profile.")
        else:
            lib.warnings.append("Additional library path missing or linked. Check memory profile.")
    for source, root, platform in sorted(paths(project), key=lambda item: item[2] != host):
        if not root.is_absolute() or not ordinary(root):
            continue
        try:
            for p in children(root / "skills"):
                if not p.is_dir() or p.name.startswith("skillsearch"):
                    continue
                doc = p / "SKILL.md"
                if not readable(doc):
                    if p.name == "synced":
                        continue
                    lib.warnings.append("Missing SKILL.md in " + platform + " skill " + p.name)
                    continue
                prompts = p / "references/prompts.md"
                kind = (
                    "Prompt" if "prompt:" + p.name in lib.by_key and readable(prompts) else "Skill"
                )
                add(file_row(doc, kind, source, platform))
            for row in plugin_manifests(root, platform):
                add(row)
            folders.append(root / "prompts")
        except (OSError, ValueError, RuntimeError):
            lib.warnings.append("Some local " + platform + " metadata could not be read.")
    for folder in dict.fromkeys(folders):
        try:
            if not folder.is_dir() or not ordinary(folder):
                if str(folder) in state["sources"]:
                    lib.warnings.append("Prompt folder missing or linked. Check memory profile.")
                continue
            for p in children(folder):
                if (
                    p.suffix.lower() in (".md", ".txt")
                    and readable(p)
                    and p.name.lower() not in ("readme.md", "skill.md", "agents.md", "claude.md")
                ):
                    add(file_row(p, "Prompt", "prompt file", "both"))
        except (OSError, ValueError, RuntimeError):
            lib.warnings.append("Some prompt metadata could not be read.")
    # Offer the bundled diagnostic procedure if no owned copy exists.
    if "skill:regression-trace" not in lib.by_key:
        starter = Library(SimpleNamespace(live=None, library=str(STARTER)))
        add(starter.by_key["skill:regression-trace"], starter)
        lib.by_key["skill:regression-trace"]["source_label"] = "bundled troubleshooting"
    for k, locations in lib.locations.items():
        if k in lib.by_key:
            lib.by_key[k]["locations"] = locations


def use_local(row, host):
    if not readable(Path(row["doc"])) or not ordinary(Path(row["doc"])):
        raise ValueError("Local resource moved. Run search again.")
    result = {"read": row["doc"], "status": "local source found", "source_host": row["host"]}
    if row.get("requires_plugin") or row["type"] == "Plugin":
        result["activation"] = "Check plugin activation and sign-in on this host."
    if row["host"] not in (host, "both"):
        result["status"] = "other host guidance only"
    return result
