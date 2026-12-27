#!/usr/bin/env python3
"""Install skillsearch for this user. Run with python3 -I install.py from a reviewed checkout."""

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "skills"
NAMES = ["skillsearch"] + [
    "skillsearch-" + s for s in ("design", "dev", "motion", "3d", "video", "marketing")
]
HOSTS = {"codex": ".agents", "claude": ".claude"}
CORE = ["references/starter.json"] + [
    "scripts/" + s + ".py"
    for s in ("catalogue", "history", "lanes", "library_next", "materialize", "rank", "skillsearch")
]


def folder(home, *parts):
    current = home
    for part in parts:
        current = current / part
        if current.is_symlink() or (current.exists() and not current.is_dir()):
            raise ValueError(f"Expected a directory here without a symlink: {current}")
    return current


def install(host, library, sync_url=None):
    home = Path.home().resolve()
    targets = []
    for platform, base in HOSTS.items():
        if host not in ("both", platform):
            continue
        for name in NAMES:
            files = ["SKILL.md", "agents/openai.yaml"] + (CORE if name == "skillsearch" else [])
            dest = folder(home, base, "skills", name)
            for rel in files:
                src = ROOT / name / rel
                if (
                    not src.resolve().is_relative_to(ROOT.resolve())
                    or src.is_symlink()
                    or not src.is_file()
                ):
                    raise ValueError(f"Missing or invalid distribution file: {src}")
                if dest.exists():
                    old = dest / rel
                    folder(dest, *Path(rel).parts[:-1])
                    if old.is_symlink() or not old.is_file() or old.read_bytes() != src.read_bytes():
                        raise ValueError(
                            f"Preserving a different version of {dest}. Move it aside before reinstalling."
                        )
            if not dest.exists():
                targets.append((dest, files))
    if library and sync_url:
        raise ValueError("Choose one library source.")
    if sync_url:
        if not sys.stdin.isatty():
            raise ValueError("Run this command in Terminal to unlock the full library privately.")
        if not sync_url.startswith("https://"):
            raise ValueError("An HTTPS library address is required.")
        if os.environ.get("SKILLSEARCH_LIBRARY"):
            raise ValueError("Unset SKILLSEARCH_LIBRARY before connecting a new default library.")
        config_dir = folder(home, ".config", "skillsearch")
        config = config_dir / "library"
        snapshot = config_dir / "full-library.html"
        for path in (config, snapshot):
            if path.is_symlink() or (path.exists() and not path.is_file()):
                raise ValueError("Expected regular files in the library configuration directory.")
        if snapshot.exists():
            with snapshot.open("rb") as current:
                if not current.read(64).startswith(b'<script id="data" type="application/json">'):
                    raise ValueError("Preserving an unrelated file at the library destination.")
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(ROOT.parent))
        from sync_library import atomic_private_write, download

        payload, entries, packages = download(sync_url)
    elif library:
        if (
            library.is_symlink()
            or not library.is_file()
            or library.suffix.lower() not in (".html", ".json")
        ):
            raise ValueError("Expected a local JSON library or an offline HTML export.")
        value = str(library.resolve()) + "\n"
        if len(value.splitlines()) != 1:
            raise ValueError("Invalid path.")
        config = folder(home, ".config", "skillsearch") / "library"
        if config.is_symlink() or (config.exists() and config.read_text(encoding="utf-8") != value):
            raise ValueError(
                f"Refusing to overwrite {config}. Choose SKILLSEARCH_LIBRARY for a temporary override."
            )
    for dest, files in targets:
        dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dest.parent, prefix=".new-") as tmp:
            stage = Path(tmp) / dest.name
            for rel in files:
                output = stage / rel
                output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                output.write_bytes((ROOT / dest.name / rel).read_bytes())
                output.chmod(0o600)
            if dest.is_symlink() or dest.exists():
                raise ValueError(f"Destination changed: {dest}")
            stage.rename(dest)
    if sync_url:
        atomic_private_write(snapshot, payload)
        atomic_private_write(config, (str(snapshot) + "\n").encode())
        print(
            f"Connected the full library. {entries} entries and {packages} packages are available offline."
        )
    elif library and not config.exists():
        config.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with os.fdopen(
            os.open(config, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8"
        ) as f:
            f.write(value)
    print(f"Installed {len(targets)} new folders. The skill and all six shortcuts are ready for {host}.")
    if library:
        print("Configured a local library path. The catalogue stays in place.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", choices=("both", *HOSTS), default="both")
    sources = parser.add_mutually_exclusive_group()
    sources.add_argument(
        "--library", type=Path, help="Optional JSON or offline HTML file to use as the personal default"
    )
    sources.add_argument(
        "--sync-library", metavar="HTTPS_URL", help="Unlock and refresh a private offline library"
    )
    args = parser.parse_args()
    if sys.version_info < (3, 9):
        parser.error("Python 3.9 or newer required")
    try:
        # Distributors may include a public endpoint alongside the installer in their private ZIP.
        endpoint = ROOT.parent / "library-url.txt"
        if (
            not args.library
            and args.sync_library is None
            and (endpoint.is_file() or endpoint.is_symlink())
        ):
            if endpoint.is_symlink():
                raise ValueError("Refusing a symbolic link for the library address.")
            args.sync_library = endpoint.read_text(encoding="utf-8").strip()
        if args.sync_library is not None and not args.sync_library:
            raise ValueError("A library address is required.")
        install(args.host, args.library, args.sync_library)
    except (KeyError, IndexError, TypeError, subprocess.SubprocessError):
        parser.error("Full library verification failed. No starter catalogue was selected.")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
