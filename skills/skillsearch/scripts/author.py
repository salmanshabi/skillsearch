"""Build a new, reviewable skill from original guidance or an approved workflow."""

import json
import re
import tempfile
from pathlib import Path

from materialize import HOSTS, directory, readable
from memory import PRIVATE, plain, require_allowed, slug, value_list, visible


def create(args, state, project):
    require_allowed(state, project)
    name = slug(args.name)
    if bool(args.recipe) == bool(args.spec):
        raise ValueError("Choose --recipe NAME or --spec FILE with reviewed original guidance.")
    if args.recipe:
        data = visible(state, project).get(args.recipe)
        if not data or data["outcome"] != "accepted":
            raise ValueError("Use a local accepted workflow or supply an original reviewed spec.")
        obj = {
            "description": data["goal"],
            "steps": data["steps"],
            "checks": data["checks"],
            "settings": data["settings"],
        }
    else:
        if not readable(args.spec) or args.spec.stat().st_size > 131072:
            raise ValueError("Use a small regular draft JSON file.")
        obj = json.loads(args.spec.read_text("utf-8"))
    if not isinstance(obj, dict) or set(obj) - {
        "description",
        "steps",
        "checks",
        "settings",
        "examples",
        "files",
    }:
        raise ValueError("Unexpected skill specification fields.")
    desc = plain(obj.get("description"), 280)
    text = (
        f"---\nname: {name}\ndescription: {json.dumps(desc, ensure_ascii=False)}\n---\n\n# {name}\n"
    )
    for k, title in (
        ("examples", "Example requests"),
        ("settings", "Adapt to the target"),
        ("steps", "Procedure"),
        ("checks", "Verify the result"),
    ):
        values = value_list(obj.get(k, []))
        if k in ("steps", "checks") and not values:
            raise ValueError("Provide concrete steps and checks.")
        if values:
            text += "\n## " + title + "\n\n" + "".join("- " + v + "\n" for v in values)
    extras = obj.get("files", {})
    if not isinstance(extras, dict) or len(extras) > 12:
        raise ValueError("Supply up to 12 original text files.")
    for rel, content in extras.items():
        if (
            not re.fullmatch(
                r"(?:references|assets|scripts|tests)/[a-zA-Z0-9][a-zA-Z0-9_-]{0,72}\.(?:md|txt|py|js|mjs|css|json|ts|html)",
                rel,
            )
            or not isinstance(content, str)
            or not content.strip()
            or PRIVATE.search(content)
            or "\x00" in content
        ):
            raise ValueError(
                "Invalid supporting file or sensitive-looking content. Inspect the draft."
            )
    if extras:
        text += "\n## Supporting files\n\n" + "".join(f"- [{f}]({f})\n" for f in extras)
    root = (
        directory(project, HOSTS[args.host], "skills", create=True)
        if args.install
        else directory(project, ".skillsearch", "drafts", create=True)
    )
    dest = root / name
    if dest.exists() or dest.is_symlink():
        raise ValueError("Skill destination already exists. Preserving it.")
    with tempfile.TemporaryDirectory(dir=root) as temp:
        src = Path(temp) / name
        src.mkdir(mode=0o700)
        for rel, content in {"SKILL.md": text, **extras}.items():
            file = src / rel
            file.parent.mkdir(exist_ok=True, mode=0o700)
            file.write_text(content, encoding="utf-8")
            file.chmod(0o600)
        if dest.exists() or dest.is_symlink():
            raise ValueError("Target changed while creating skill.")
        src.rename(dest)
    return {
        "path": str(dest),
        "files": ["SKILL.md", *extras],
        "status": "project install" if args.install else "draft",
        "verify": "Inspect the package for client-specific data. Exercise its checks on a fresh example. No scripts have been executed.",
    }
