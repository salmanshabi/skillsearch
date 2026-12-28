"""Read-only project checks, local media observations and installation health."""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from materialize import readable
from memory import visible
from planner import conflicts, stack
from rank import signals

IGNORE = {
    "node_modules",
    "dist",
    "build",
    "vendor",
    "tmp",
    "out",
    "target",
    "coverage",
    "__pycache__",
    "Pods",
}
SOURCE = {
    ".html",
    ".htm",
    ".vue",
    ".svelte",
    ".astro",
    ".tsx",
    ".jsx",
    ".css",
    ".js",
    ".ts",
    ".scss",
}


def audit(lib, project, host, category, query=""):
    issues = {}

    def note(name, impact, path, query):
        item = issues.setdefault(
            name, {"finding": name, "priority": impact, "paths": [], "task": query}
        )
        if len(item["paths"]) < 4:
            item["paths"].append(str(path.relative_to(project)))

    checked = 0
    limited = False
    for root, dirs, files in os.walk(project):
        dirs[:] = sorted(
            d
            for d in dirs
            if d not in IGNORE and not d.startswith(".") and not (Path(root) / d).is_symlink()
        )
        for f in sorted(files):
            path = Path(root) / f
            ext = path.suffix.lower()
            if f.startswith(".") or path.is_symlink() or not readable(path):
                continue
            checked += 1
            if checked > 1600:
                limited = True
                break
            size = path.stat().st_size
            if ext in (".png", ".jpg", ".jpeg", ".webp", ".gif") and size > 1_500_000:
                note(
                    "Image over 1.5 MB",
                    "medium",
                    path,
                    "optimize large images and page loading performance",
                )
            if ext in (".glb", ".gltf", ".obj", ".fbx") and size > 5_000_000:
                note("Heavy model asset", "medium", path, "threejs performance 3d model")
            if ext not in SOURCE or size > 512000 or ".min." in f:
                continue
            text = path.read_text(errors="ignore").lower()
            if (
                ext in (".html", ".htm")
                and "<html" in text
                and not re.search(r"\bname\s*=\s*['\"]?viewport", text)
            ):
                note("Missing mobile viewport", "high", path, "responsive layout on mobile")
            if re.search(r"<img\b(?![^>]*\balt\s*=)[^>]*>", text):
                note("Image may lack alt text", "high", path, "accessibility interface design")
            if re.search(
                r"<button\b(?![^>]*(?:aria-label|title)\s*=)[^>]*>\s*(?:<svg|</button)", text
            ):
                note(
                    "Button may lack an accessible name",
                    "high",
                    path,
                    "accessibility browser tests",
                )
            if (
                re.search(
                    r"\b(?:gsap\.|scrolltrigger\.|animation\s*:|requestanimationframe\()", text
                )
                and "prefers-reduced-motion" not in text
            ):
                note(
                    "Check motion fallback across files",
                    "medium",
                    path,
                    "motion animation reduced motion",
                )
            if re.search(r"(?<![\w-])width\s*:\s*[6-9]\d\dpx|(?<![\w-])width\s*:\s*\d{4}px", text):
                note(
                    "Fixed width may overflow a phone", "medium", path, "layout overflow on mobile"
                )
            if re.search(r"<video\b", text) and "<track" not in text:
                note("Check video caption coverage", "medium", path, "video captions")
            if re.search(r"\b(?:lorem ipsum|your headline here|insert copy here)\b", text):
                note("Placeholder copy", "medium", path, "marketing copywriting headlines")
        if limited:
            break
    for i in issues.values():
        i["matches"] = [r["key"] for r in stack(lib, project, host, i["task"], category)["steps"]][
            :4
        ]
    return {
        "requested_focus": stack(lib, project, host, query, category) if query else None,
        "files_considered": min(checked, 1600),
        "partial": limited,
        "findings": sorted(issues.values(), key=lambda x: x["priority"]),
        "next": "Static leads only. Confirm in the running project and inspect the brief, layout and behavior before editing.",
    }


def doctor(lib, project, host, state, names, core):
    issues = [i for i in lib.warnings if not i.startswith("Duplicate")]
    warnings = [i for i in lib.warnings if i.startswith("Duplicate")]
    root = Path(__file__).resolve().parents[1]
    for path in [root / p for p in core] + [
        root.parent / name / file for name in names for file in ("SKILL.md", "agents/openai.yaml")
    ]:
        if not readable(path):
            issues.append("Missing distribution file " + str(path.relative_to(root.parent)))
    for name, data in visible(state, project).items():
        for k in data["keys"]:
            if k not in lib.by_key:
                issues.append(name + " cannot resolve " + k)
        issues.extend(conflicts(data["keys"]))
    if not lib.portable and not lib.live and Path(lib.source).stat().st_mode & 0o077:
        issues.append("Offline HTML is readable beyond the owner. Review its permissions.")
    deps = {
        name: bool(shutil.which(name))
        for name in ("git", "node", "ffmpeg", "ffprobe", "claude", "codex")
    }
    if (project / "package.json").is_file() and not (project / "node_modules").is_dir():
        issues.append("No local node_modules. Check workspace or package manager before building.")
    return {
        "ready": not issues,
        "issues": issues,
        "warnings": warnings,
        "python": sys.version.split()[0],
        "optional_tools": deps,
        "core": root.name,
        "shortcuts": len(names) - 1,
        "resources": len(lib.by_key),
        "catalogue_entries": lib.catalogue_count,
        "catalogue": "starter"
        if lib.portable
        and Path(lib.source).resolve() == (root / "references/starter.json").resolve()
        else "configured JSON"
        if lib.portable
        else "offline NEXT",
        "local_keys": len(lib.locations),
        "stack": signals(project),
        "note": "Missing optional tools affect only their corresponding operations. Cached plugin files do not prove activation.",
    }


def visual(path, folder=None):
    if not readable(path) or path.suffix.lower() not in {
        ".mp4",
        ".mov",
        ".webm",
        ".m4v",
        ".gif",
        ".png",
        ".jpg",
        ".jpeg",
        ".webp",
        ".avif",
    }:
        raise ValueError("Choose a regular local image or video.")
    result = {
        "file": path.name,
        "next": "Inspect the image or timed frames with host vision. Describe observable behavior, then search on those observations.",
    }
    if not shutil.which("ffprobe") or not shutil.which("ffmpeg"):
        result["fallback"] = "Use host media tools or ask for screenshots of key moments."
        return result
    src = [
        "-v",
        "error",
        "-protocol_whitelist",
        "file",
        "-f",
        {
            ".mp4": "mov",
            ".m4v": "mov",
            ".mov": "mov",
            ".webm": "matroska",
            ".gif": "gif",
            ".avif": "mov",
        }.get(path.suffix.lower(), "image2pipe"),
    ]
    # Local input only. Explicit formats prevent playlist or network resolution.
    src += ["-i", str(path.resolve())]
    p = subprocess.run(
        [
            "ffprobe",
            *src,
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height:format=duration",
            "-of",
            "json",
        ],
        check=False,
        capture_output=True,
        timeout=18,
    )
    info = json.loads(p.stdout)
    if p.returncode or not info.get("streams"):
        raise ValueError("Media unreadable. Inspect it with the host's media tools.")
    w, h = [int(info["streams"][0][d]) for d in ("width", "height")]
    duration = float(info.get("format", {}).get("duration") or 0)
    if not (0 < w * h <= 50_000_000 and 0 <= duration < 86400):
        raise ValueError("Unsupported media size or duration.")
    result.update(width=w, height=h, duration=duration)
    if folder:
        if (
            folder.exists()
            or folder.is_symlink()
            or folder.parent.resolve() != folder.parent.absolute()
        ):
            raise ValueError("Choose a fresh private folder without links.")
        folder.mkdir(mode=0o700)
        n = 6 if duration > 0.4 else 1
        frames = []
        for i in range(n):
            sec = duration * i / n
            frame = folder / f"frame-{i:02d}.jpg"
            r = subprocess.run(
                [
                    "ffmpeg",
                    "-nostdin",
                    "-n",
                    *src[:2],
                    *(["-ss", str(sec)] if sec else []),
                    *src[2:],
                    "-frames:v",
                    "1",
                    "-vf",
                    "scale=960:960:force_original_aspect_ratio=decrease",
                    "-q:v",
                    "3",
                    str(frame),
                ],
                check=False,
                capture_output=True,
                timeout=30,
            )
            if r.returncode or not readable(frame):
                raise ValueError(
                    "Frame extraction failed. Check partial output and use native media inspection."
                )
            frame.chmod(0o600)
            frames.append({"seconds": round(sec, 3), "path": str(frame)})
        result["frames"] = frames
    return result
