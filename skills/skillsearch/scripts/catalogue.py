"""Portable JSON catalogues. Generate only the selected text bundle in memory."""

import json
import re
from io import BytesIO
from zipfile import ZipFile

from lanes import DEFAULTS

STARTER_KEYS = frozenset(
    (
        "type",
        "title",
        "slug",
        "summary",
        "body",
        "prompt",
        "interaction",
        "categories",
        "keywords",
        "repo",
        "market",
        "note",
        "topic",
        "family",
    )
)


def load_json(data):
    doc = json.loads(data)
    entries = doc.get("resources") if isinstance(doc, dict) else None
    if not isinstance(entries, list) or not entries:
        raise ValueError('Expected a JSON object with a nonempty "resources" list.')
    for index, row in enumerate(entries, 1):

        def invalid(reason, index=index):
            raise ValueError(f"Resource {index}: {reason}")

        if not isinstance(row, dict) or row.keys() - STARTER_KEYS:
            invalid("invalid resource or unrecognized field")
        if row.get("type") not in ("Skill", "Prompt", "Plugin"):
            invalid("choose Skill, Prompt or Plugin")
        for k, v in row.items():
            if k in ("categories", "keywords"):
                if not isinstance(v, list) or not all(isinstance(w, str) and w.strip() for w in v):
                    invalid(k + " must be a list of words")
            elif not isinstance(v, str) or not v.strip():
                invalid(k + " must be nonempty text")
        for field in ("title", "summary"):
            if not row.get(field):
                invalid("missing " + field)
        if not row.get("categories") or set(row["categories"]) - DEFAULTS.keys():
            invalid("choose at least one valid category")
        kind = row["type"]
        if kind == "Plugin" and "slug" in row:
            invalid("a plugin uses its marketplace title as its key, omit slug")
        name = row["title"] if kind == "Plugin" else row.get("slug", "")
        if (
            not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name)
            or len(name) > 64
            or name.split("-")[0] == "skillsearch"
        ):
            invalid("use a unique lowercase hyphenated name, up to 64 characters")
        if kind == "Plugin":
            if not row.get("market") or not row.get("repo"):
                invalid("plugin needs a market and repo")
        elif not row.get("body" if kind == "Skill" else "prompt"):
            invalid("a Skill needs body and a Prompt needs prompt")
        row["id"] = kind.lower() + "-" + name
    return entries


def package(row):
    name = row["slug"]
    summary = json.dumps(row["summary"], ensure_ascii=False)
    doc = f"---\nname: {name}\ndescription: {summary}\n---\n\n# {row['title']}\n\n"
    buf = BytesIO()
    with ZipFile(buf, "w") as archive:
        if row["type"] == "Prompt":
            doc += "Read [the project brief](references/prompts.md) and adapt it to the user's project."
            brief = row["prompt"]
            if row.get("interaction"):
                brief += "\n\n## Interaction\n\n" + row["interaction"]
            archive.writestr(name + "/references/prompts.md", brief + "\n")
        else:
            doc += row["body"]
        archive.writestr(name + "/SKILL.md", doc + "\n")
    return buf.getvalue()
