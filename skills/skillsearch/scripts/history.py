"""Read local chat evidence on explicit request. No database, excerpts, or persistent cache."""

import json
import os
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from intent import enrich
from lanes import categories
from library_next import key
from materialize import HOSTS, directory, readable
from rank import CUES, group, words

NAME = r"[a-zA-Z0-9][\w.-]{0,80}(?::[a-zA-Z0-9][\w.-]{0,80})?"
SKILL_PATH = re.compile(
    r"(?:^|[/\\])(" + NAME + r")[/\\]SKILL\.md(?=$|[\s'\x22\x60\\;|),])", re.IGNORECASE
)
SKIP = set(
    [
        "used",
        "previously",
        "previous",
        "earlier",
        "last",
        "one",
        "once",
        "other",
        "old",
        "remember",
        "chat",
        "chats",
        "history",
        "session",
        "sessions",
        "conversation",
        "conversations",
        "name",
        "named",
        "did",
        "made",
        "produce",
        "produced",
        "created",
        "built",
        "making",
        "again",
        "when",
        "where",
        "was",
        "which",
        "had",
        "used",
        "before",
        "look",
        "called",
        "chatgpt",
        "claude",
        "codex",
        "showed",
        "show",
        "these",
        "those",
        "used",
        "time",
    ]
)
STRENGTH = {"invoked": 4, "read instructions": 3, "requested": 2, "mentioned": 1}
LINE_LIMIT = 4 * 1024**2


def transcript_files(source):
    home = Path.home()
    codex = Path(os.getenv("CODEX_HOME") or home / ".codex")
    claude = Path(os.getenv("CLAUDE_CONFIG_DIR") or home / ".claude")
    roots = [
        ("codex", codex / "sessions"),
        ("codex", codex / "archived_sessions"),
        ("claude", claude / "projects"),
    ]
    matches = []
    for host, root in roots:
        if source not in ("both", host) or root.is_symlink() or not root.is_dir():
            continue
        for path in root.rglob("*.jsonl"):
            try:
                if (
                    path.is_symlink()
                    or not path.is_file()
                    or "subagents" in path.relative_to(root).parts
                ):
                    continue
                if host == "codex" and not path.name.startswith("rollout-"):
                    continue
                matches.append((path.stat().st_mtime, host, path))
            except OSError:
                continue
    return sorted(matches, reverse=True)


def records(path, counts):
    with path.open("rb") as f:
        while True:
            b = f.readline(LINE_LIMIT)
            if not b:
                break
            if len(b) == LINE_LIMIT and not b.endswith(b"\n"):
                while b and not b.endswith(b"\n"):
                    b = f.readline(LINE_LIMIT)
                counts["oversize_records"] += 1
                continue
            try:
                entry = json.loads(b)
                if isinstance(entry, dict):
                    yield entry
            except (ValueError, RecursionError):
                counts["invalid_records"] += 1


def calls(name, args):
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except ValueError:
            args = {"cmd": args}
    if not isinstance(args, dict):
        return []
    name = name.lower().split(".")[-1]
    if name == "skill" and isinstance(args.get("skill"), str):
        return [(args["skill"], "invoked")]
    if name == "read":
        target = str(args.get("file_path", ""))
    elif name in ("bash", "exec_command", "shell", "shell_command", "exec"):
        target = args.get("cmd") or args.get("command") or ""
        if isinstance(target, list):
            target = " ".join(str(x) for x in target)
        if not isinstance(target, str) or len(target) > 24000:
            return []
        # Only count direct reads. Do not mistake pasted source, grep or a generated file for usage.
        if name == "exec":
            commands = re.findall(r"""(?:cmd|command)\s*:\s*\s*(['"\x60])(.{1,2000}?)\1""", target)
            return [item for _, cmd in commands for item in calls("exec_command", {"cmd": cmd})]
        parts = re.split(r"[;|\n]|&&", target)
        return [
            (skill, "read instructions")
            for cmd in parts
            if re.match(r"^\s*(?:/[\w/]+/)?(?:cat|head|sed|less|bat|tail|more|Get-Content)\s", cmd)
            for skill in SKILL_PATH.findall(cmd)
        ]
    else:
        return []
    return [(skill, "read instructions") for skill in SKILL_PATH.findall(target)]


def evidence(path, host, project, scope, counts, excluded=()):
    """Correlate a read or invocation with a successful tool result and nearby user task."""
    cwd = None
    pending = {}
    current = older = set()
    latest = ""

    def is_target():
        if excluded and (
            not cwd or any(Path(os.path.normpath(cwd)).is_relative_to(x) for x in excluded)
        ):
            return False
        if scope == "all":
            return True
        if not cwd:
            return False
        return Path(os.path.normpath(cwd)).is_relative_to(project)

    def message(text, role):
        nonlocal current, older, latest
        if (
            not isinstance(text, str)
            or not text
            or text.lstrip().startswith(
                (
                    "<environment_context>",
                    "<permissions",
                    "<system-reminder>",
                    "# AGENTS.md",
                    "<local-command-",
                )
            )
        ):
            return
        if role == "user":
            skill_block = re.search(r"<skill>\s*<name>(" + NAME + r")</name>", text)
            if skill_block:
                yield (skill_block[1], "requested", current, older)
                return
            if text != latest:
                older, current = current, set(words(text[:8000])) | enrich(text[:8000])
                latest = text
        # Keep only names. The caller checks unconfirmed mentions against the catalogue.
        if role == "assistant":
            for token in re.findall(
                r"(?i)\b(?:using|used|applied|loaded|invoked)\s+(?:the\s+)?[`*$]*(" + NAME + r")\b",
                text[:8000],
            ):
                yield (token, "mentioned", current, older)
        for token in re.findall(r"(?<!\S)\$(" + NAME + r")\b", text[:8000]):
            if token.isupper():
                continue
            yield (token, "requested" if role == "user" else "mentioned", current, older)
        for token in re.findall(r"<command-name>/(" + NAME + r")</command-name>", text[:8000]):
            yield (token, "requested", current, older)

    for e in records(path, counts):
        kind = e.get("type")
        if host == "codex":
            p = e.get("payload")
            if not isinstance(p, dict):
                continue
            if kind in ("session_meta", "turn_context") and isinstance(p.get("cwd"), str):
                cwd = p["cwd"]
            if not is_target():
                continue
            t = p.get("type")
            if kind == "event_msg" and t == "user_message":
                yield from message(p.get("message"), "user")
            if kind != "response_item":
                continue
            if t == "message" and p.get("role") in ("user", "assistant"):
                for c in p.get("content") or ():
                    if isinstance(c, dict):
                        yield from message(c.get("text"), p["role"])
            elif t in ("function_call", "custom_tool_call") and isinstance(p.get("call_id"), str):
                hits = calls(str(p.get("name")), p.get("arguments", p.get("input")))
                if hits:
                    pending[p["call_id"]] = (hits, current, older)
            elif t in ("function_call_output", "custom_tool_call_output") and isinstance(
                p.get("call_id"), str
            ):
                item = pending.pop(p["call_id"], None)
                if not item:
                    continue
                out = str(p.get("output", ""))[:1600]
                if re.search(
                    r"(?i)(exit(?:ed with)?[_ ]code\D{0,5}[1-9]|no such file|permission denied|failed to|not found)",
                    out,
                ):
                    continue
                if re.search(
                    r"(?i)(exit(?:ed with)?[_ ]code\D{0,5}0|^name:\s|[\r\n]name:\s|^---)", out
                ):
                    for token, label in item[0]:
                        yield token, label, item[1], item[2]
        else:
            if isinstance(e.get("cwd"), str):
                cwd = e["cwd"]
            if kind not in ("user", "assistant") or not is_target():
                continue
            msg = e.get("message")
            if not isinstance(msg, dict):
                continue
            content = msg.get("content")
            if isinstance(content, str):
                yield from message(content, kind)
            elif isinstance(content, list):
                for part in content:
                    if not isinstance(part, dict):
                        continue
                    if part.get("type") == "text":
                        yield from message(part.get("text"), kind)
                    if (
                        part.get("type") == "tool_use"
                        and kind == "assistant"
                        and isinstance(part.get("id"), str)
                    ):
                        hits = calls(str(part.get("name")), part.get("input"))
                        if hits:
                            pending[part["id"]] = (hits, current, older)
                    if part.get("type") == "tool_result" and isinstance(
                        part.get("tool_use_id"), str
                    ):
                        item = pending.pop(part["tool_use_id"], None)
                        if item and not part.get("is_error"):
                            for token, label in item[0]:
                                yield token, label, item[1], item[2]


def installed_instructions(project, target_host, name):
    """Resolve exact names in the target host, never paths supplied by an old conversation."""
    if not re.fullmatch(r"[a-zA-Z0-9][\w.-]{0,80}", name):
        return []
    home = Path.home()
    local = [HOSTS[target_host]] + ([".codex"] if target_host == "codex" else [])
    roots = [(project / folder, "./" + folder) for folder in local]
    if target_host == "codex":
        roots.append((home / ".agents", "~/.agents"))
    var = "CODEX_HOME" if target_host == "codex" else "CLAUDE_CONFIG_DIR"
    default = ".codex" if target_host == "codex" else ".claude"
    configured = Path(os.getenv(var) or home / default)
    if configured.is_absolute():
        roots.append((configured, "~/" + default if configured == home / default else "$" + var))
    found = []
    for root, display in roots:
        try:
            if root.is_symlink():
                continue
            doc = directory(root, "skills", name) / "SKILL.md"
            if readable(doc):
                found.append(f"{display}/skills/{name}/SKILL.md")
        except (OSError, ValueError):
            continue
    return found


def recall(
    lib, project, query, scope, source, category, limit, max_files, target_host, excluded=()
):
    names = defaultdict(list)
    for row in lib.rows:
        if group(row) == "reference":
            continue
        for name in {
            row.get("slug"),
            row.get("originalName"),
            row["title"].lstrip("/"),
            row["title"].split(":")[-1],
        }:
            if name:
                names[name.lower()].append(row)
    q = (set(words(query)) | enrich(query)) - SKIP
    if not q:
        raise ValueError("Describe a past task or skill with at least one specific term.")
    related = {v for t in q for v in CUES.get(t, ())} - q
    scores = {}
    groups = {}
    files = transcript_files(source)
    counts = Counter()
    for stamp, host, path in files[: max_files or None]:
        try:
            for token, label, task, older in evidence(path, host, project, scope, counts, excluded):
                if not re.fullmatch(NAME, token) or token.lower().startswith("skillsearch"):
                    continue
                known = names[token.casefold()]
                if label == "mentioned" and not known:
                    continue
                if (
                    label == "requested"
                    and not known
                    and not re.fullmatch(r"[\w-]+:[\w-]+|[a-z0-9]+(?:-[a-z0-9]+)+", token)
                ):
                    continue
                if (
                    category != "all"
                    and known
                    and not any(category in categories(r) for r in known)
                ):
                    continue
                direct = q & (task | set(words(token)))
                # Restrict inferred history matches to an actual prior behavior or skill name.
                # Keep literal terms more influential than expanded aliases.
                context = q & older
                near = related & task
                if not direct and not near and not context:
                    continue
                score = (
                    len(direct) * 2
                    + len(direct & set(words(query))) * 4
                    + len(context - direct) * 1.25
                    + len(near) * 2
                ) * STRENGTH[label]
                identifier = token.lower()
                if identifier in scores and scores[identifier][0] >= score:
                    continue
                item = {
                    "skill": token,
                    "evidence": label,
                    "host": host,
                    "session_day": datetime.fromtimestamp(stamp, timezone.utc).date().isoformat(),
                    "matched": sorted(direct | context | near),
                    "keys": list(dict.fromkeys(key(r) for r in known)),
                }
                if not known:
                    item["catalogue"] = "No current match. Check installed skills or plugins."
                scores[identifier] = (score, item)
                # Keep only the grouping during this search. Never emit session paths or text.
                groups[identifier] = (path, task)
            counts["files_scanned"] += 1
        except (OSError, TypeError, ValueError, OverflowError, RecursionError):
            counts["unreadable_files"] += 1
    matches = [v for _, v in sorted(scores.values(), key=lambda s: -s[0])[:limit]]
    anchor = next((m for m in matches if m["evidence"] in ("invoked", "read instructions")), None)
    for match in matches:
        if anchor and groups[anchor["skill"].lower()] == groups[match["skill"].lower()]:
            match["same_task"] = True
        match["installed"] = installed_instructions(project, target_host, match["skill"])
        if not match["keys"] and match["installed"]:
            match["catalogue"] = "Local skill available outside the catalogue."
    return {
        "target_host": target_host,
        "scope": scope,
        "source": source,
        "category": category,
        "available_files": len(files),
        "counts": dict(counts),
        "matches": matches,
    }
