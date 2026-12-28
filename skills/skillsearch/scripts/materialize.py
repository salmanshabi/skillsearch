"""Install individual bundles or locate native plugins. No arbitrary catalogue commands."""

import io
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
import zipfile
from pathlib import Path

HOSTS = {"codex": ".agents", "claude": ".claude"}
MARKETS = {
    "claude-plugins-official": "anthropics/claude-plugins-official",
    "layered-rails-skills": "palkan/layered-rails-skills",
    "knowledge-work-plugins": "anthropics/knowledge-work-plugins",
}
SLUG = r"[a-z0-9][a-z0-9-]{0,95}"


def validate_slug(s):
    if not isinstance(s, str) or not re.fullmatch(SLUG, s):
        raise ValueError("Invalid package name.")
    return s


def directory(project, *parts, create=False):
    folder = project
    for part in parts:
        folder = folder / part
        if folder.is_symlink() or (folder.exists() and not folder.is_dir()):
            raise ValueError("Refusing a link or non-directory at " + str(folder))
        if create:
            folder.mkdir(exist_ok=True, mode=0o700)
    return folder


def readable(f):
    return f.is_file() and not f.is_symlink()


def previous(project, host):
    result = []
    for root in [HOSTS[host]] + ([".codex"] if host == "codex" else []):
        folder = directory(project, root, "skills")
        if folder.is_dir():
            for p in sorted(folder.iterdir()):
                if p.is_dir() and not p.is_symlink() and readable(p / "SKILL.md"):
                    result.append(str(p.relative_to(project)))
    copies = directory(project, ".skillsearch", "sources")
    if copies.is_dir():
        result.extend(
            str(p.relative_to(project))
            for p in sorted(copies.iterdir())
            if p.is_dir() and not p.is_symlink() and not p.name.startswith(".")
        )
    return result


def checked_files(blob, slug, name):
    # Strip exactly one package root. Only the original Drive kit has an outer wrapper.
    kit = (slug, name) == ("motion-design-archive", "motion-design")
    prefix = ("Motion Design/" if kit else "") + name + "/"
    seen = set()
    items = []
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        if len(z.infolist()) > 5000 or sum(i.file_size for i in z.infolist()) > 128 * 1024**2:
            raise ValueError("Package exceeds extraction limits.")
        for info in z.infolist():
            path = info.orig_filename
            mode = info.external_attr >> 16
            if (
                "\\" in path
                or ":" in path
                or any(ord(c) < 32 for c in path)
                or any(p.casefold() in ("", ".", "..", ".git") for p in path.rstrip("/").split("/"))
                or stat.S_IFMT(mode) not in (0, stat.S_IFREG, stat.S_IFDIR)
            ):
                raise ValueError("Unsafe archive member.")
            if info.is_dir():
                continue
            if kit and path == "Motion Design/START HERE.md":
                rel = "START HERE.md"
            elif path.startswith(prefix):
                rel = path[len(prefix) :]
            else:
                raise ValueError("Unexpected archive folder.")
            if not rel or rel.casefold() in seen:
                raise ValueError("Duplicate archive member.")
            seen.add(rel.casefold())
            items.append((rel, z.read(info), bool(mode & 0o111)))
    doc = next((data.decode("utf-8-sig") for rel, data, _ in items if rel == "SKILL.md"), "")
    match = re.search(r"""^name:\s*["']?([\w.-]+)""", doc, re.M)
    if not match or match[1] != name:
        raise ValueError("Skill name does not match its package.")
    return items


def install(lib, row, project, host):
    slug = validate_slug(row["slug"])
    name = validate_slug(row.get("originalName", slug))
    root = directory(project, HOSTS[host], "skills")
    dest = directory(root, name)
    files = checked_files(lib.archive(row), slug, name)
    if dest.exists():
        for path, data, _ in files:
            directory(dest, *Path(path).parts[:-1])
            old = dest / path
            if not readable(old) or old.stat().st_size != len(data) or old.read_bytes() != data:
                raise ValueError(
                    f"Existing {dest} differs. Inspect the local version. Nothing replaced."
                )
        state = "already present"
    else:
        root = directory(project, HOSTS[host], "skills", create=True)
        with tempfile.TemporaryDirectory(prefix=".skillsearch-", dir=root) as tmp:
            stage = Path(tmp) / name
            for path, data, executable in files:
                output = stage / path
                output.parent.mkdir(parents=True, exist_ok=True)
                with output.open("xb") as handle:
                    handle.write(data)
                output.chmod(0o700 if executable else 0o600)
            if dest.is_symlink() or dest.exists():
                raise ValueError("Destination changed during install.")
            stage.rename(dest)
        state = "installed"
    result = {"status": state, "read": str(dest / "SKILL.md"), "files": len(files)}
    if row["type"] == "Prompt":
        result["also_read"] = str(dest / "references/prompts.md")
        for rel in ("assets/study.html", "assets/interaction.js", "assets/controls.css"):
            if readable(dest / rel):
                result.setdefault("assets", []).append(str(dest / rel))
    return result


def local_plugins(name, host, project, everywhere=False):
    # Cache paths are useful for reading even before a client reload. A cache is not proof of activation.
    home = Path.home()
    if host == "claude":
        reg = home / ".claude/plugins/installed_plugins.json"
        if readable(reg):
            plugins = json.loads(reg.read_text("utf-8")).get("plugins", {})
            for ident, entries in plugins.items():
                if ident.split("@")[0].casefold() != name.casefold():
                    continue
                for ent in entries:
                    if ent.get("scope") in ("local", "project") and (
                        everywhere or ent.get("projectPath") != str(project)
                    ):
                        continue
                    if ent.get("installPath"):
                        d = Path(ent["installPath"])
                        if d.is_absolute() and d.is_dir():
                            yield d, ident
    else:
        root = Path(os.environ.get("CODEX_HOME") or home / ".codex") / "plugins/cache"
        if root.is_dir():
            for folder in root.glob("*/" + name):
                for d in sorted(folder.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
                    if d.is_dir() and (d / ".codex-plugin").is_dir():
                        yield d, name + "@" + folder.parent.name


def member_file(root, row):
    kind = row["type"]
    if kind == "Plugin":
        for file in ("README.md", ".claude-plugin/plugin.json", ".codex-plugin/plugin.json"):
            f = root / file
            if readable(f) and f.resolve().is_relative_to(root.resolve()):
                return f
        return None
    name = row["title"].split(":")[-1]
    if not re.fullmatch(r"[\w.-]+", name):
        return None
    section = {"Included skill": "skills", "Agent": "agents", "Command": "commands"}[kind]
    folder = root / section
    if not folder.is_dir() or folder.is_symlink():
        return None
    for f in folder.rglob("SKILL.md" if section == "skills" else "*.md"):
        if not readable(f) or not f.resolve().is_relative_to(root.resolve()):
            continue
        stem = f.parent.name if section == "skills" else f.stem
        if stem.casefold() == name.casefold():
            return f
    return None


def parent_plugin(lib, row):
    parent = lib.ids[row["parent"]] if row.get("parent") else row
    if parent["type"] != "Plugin":
        raise ValueError("No standalone installer. Check access with show.")
    validate_slug(parent["title"])
    return parent


def plugin(lib, row, project, host, allow_install, everywhere=False):
    parent = parent_plugin(lib, row)
    name = parent["title"]

    def find(which):
        for root, ident in local_plugins(name, which, project, everywhere):
            if which == "claude" and ident.split("@")[-1] != parent["market"]:
                continue
            file = member_file(root, row)
            if file:
                return {
                    "status": "local source found",
                    "plugin": ident,
                    "source_host": which,
                    "read": str(file),
                    "activation": "Check the current session's tools and sign-in.",
                }

    matched = find(host)
    if matched:
        return matched
    if allow_install and host == "claude":
        if any(
            ident.split("@")[-1] == parent["market"]
            for _, ident in local_plugins(name, host, project, everywhere)
        ):
            return {
                "status": "unavailable",
                "plugin": name,
                "next": "Already installed. Check version and the selected member.",
            }
        market = MARKETS.get(parent["market"])
        if not market:
            raise ValueError("Unsupported marketplace.")
        # Resolve the full path because Windows npm installations use claude.cmd.
        claude = shutil.which("claude")
        if not claude:
            raise ValueError("The claude command is not on PATH.")
        scope = "user" if everywhere else "local"
        args = [claude, "plugin", "install", name, "--marketplace", market, "--scope", scope]
        subprocess.run(args, cwd=project, check=True, timeout=180, capture_output=True)
        matched = find(host)
        if matched:
            return {**matched, "status": "installed via Claude Code"}
        return {
            "status": "Claude accepted the installation. Verify the installed version and reload plugins.",
            "plugin": name,
        }
    if host == "codex":
        fallback = find("claude")
        if fallback:
            return {
                **fallback,
                "status": "Claude source only",
                "activation": "Read compatible guidance. Claude runtime features are unavailable in this source copy.",
            }
    return {
        "status": "unavailable",
        "plugin": name,
        "repo": parent.get("repo"),
        "next": "Install the project plugin with --install-plugin, or clone its source."
        if host == "claude"
        else "Use the matching Codex plugin if available, or clone the source for compatible guidance.",
    }


def clone(lib, row, project, host):
    if row["type"] == "Prompt" or (row["type"] == "Skill" and not row.get("repo")):
        return install(lib, row, project, host)
    parent = row if row["type"] == "Skill" else parent_plugin(lib, row)
    repo = parent["repo"]
    match = re.fullmatch(r"https://github\.com/([\w.-]+)/([\w.-]+)(?:/tree/([\w.-]+)/([\w./-]+))?", repo)
    if not match:
        raise ValueError("No supported GitHub clone target.")
    owner, repo_name, branch, sub = match.groups()
    if parent.get("title") == "marketing" and not sub:
        sub = "marketing"
    if any(
        s in ("", ".", "..") or s.startswith("-")
        for s in [owner, repo_name, branch or "HEAD"] + (sub.split("/") if sub else [])
    ):
        raise ValueError("Invalid GitHub target.")
    url = "https://github.com/" + owner + "/" + repo_name.removesuffix(".git") + ".git"
    base = directory(project, ".skillsearch", create=True)
    ignore = base / ".gitignore"
    if not ignore.exists():
        with ignore.open("x") as f:
            f.write("*\n")
    root = directory(base, "sources", create=True)
    name = validate_slug(parent["id"])
    dest = directory(root, name)
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_TERMINAL_PROMPT="0",
        GIT_ALLOW_PROTOCOL="https",
    )

    def git(*args, where=root):
        return subprocess.run(
            ["git", "-c", "core.hooksPath=" + os.devnull, *args],
            cwd=where,
            env=env,
            capture_output=True,
            text=True,
            check=True,
            timeout=120,
        ).stdout.strip()

    if dest.exists():
        if (
            not (dest / ".git").is_dir()
            or (dest / ".git").is_symlink()
            or git("config", "--local", "--get", "remote.origin.url", where=dest) != url
        ):
            raise ValueError("Existing source folder differs. No changes made.")
        state = "existing checkout"
    else:
        with tempfile.TemporaryDirectory(dir=root, prefix=".staging-") as tmp:
            args = ["clone", "--depth=1", "--single-branch", "--no-tags"]
            if branch:
                args += ["--branch", branch]
            if sub:
                args += ["--filter=blob:none", "--sparse"]
            git(*args, "--", url, "checkout", where=tmp)
            stage = Path(tmp) / "checkout"
            if sub:
                git("sparse-checkout", "set", "--cone", "--", sub, where=stage)
            directory(stage, *(sub.split("/") if sub else []))
            if sub and not (stage / sub).is_dir():
                raise ValueError("Plugin subdirectory was not found.")
            if dest.exists() or dest.is_symlink():
                raise ValueError("Existing source preserved.")
            stage.rename(dest)
        state = "cloned"
    source = directory(dest, *(sub.split("/") if sub else []))
    if row["type"] == "Skill":
        file = next(
            (
                f
                for f in source.rglob("SKILL.md")
                if f.parent.name == row["slug"]
                and readable(f)
                and f.resolve().is_relative_to(source.resolve())
            ),
            None,
        )
    else:
        file = member_file(source, row)
    return {
        "status": state,
        "source": str(source),
        "revision": git("rev-parse", "HEAD", where=dest),
        "read": str(file) if file else None,
        "activation": "Source checkout only. Inspect before using.",
    }
