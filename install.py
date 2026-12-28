#!/usr/bin/env python3
"""Install skillsearch for this user. Run with python3 -I install.py from a reviewed checkout."""

import argparse
import hashlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "skills"
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "skillsearch/scripts"))
from distribution import CORE, NAMES, VERSION

HOSTS = {"codex": ".agents", "claude": ".claude"}

# Bootstrap older releases published before per-install receipts were added.
RECEIPT = ".skillsearch-installed.sha256"
PREVIOUS = {
    "skillsearch": (
        "a4fe3dd4742137accb3587c48dea8adb7aeec3205d1582fa21225f19cbe4fff4",  # 1.x
        "07406fb4e11e216d14f48f19e68e3a0eb25b404e7c772790aac14c344af07dfc",  # 2.0.0
        "44b4e6c8ce005b9fc3e2820134bd7853a047378c4b3bfafbc40f79aba4dd5da7",  # 2.0.0 with Windows support
        "d1bda5f69d6f925cc05b9d4e7f67d58c52cc958eb0ba5d013a26b2360cd4ff0b",  # 2.1.0
    ),
    "skillsearch-3d": ("f5bd0daf628ec54e14d81b8b768c5100b6c9778f4fb507cf0ba448aa3bc4b868",),
    "skillsearch-design": ("e678255c72f4fd51356340f3806242ba546acd917891cfbda4b087992b53c762",),
    "skillsearch-dev": ("471dfd99b49cb0a8df109a59ad181c611844642500aeaa2bf2e5d2296a33c9d3",),
    "skillsearch-marketing": ("4b80d113b30b2339c78a839040d3fc27929c98b9141609ea59a6e4068e376f3d",),
    "skillsearch-motion": ("86c085c52d7a58947952ce54353195d1927c49b1b646900eb3222c3a538d364e",),
    "skillsearch-video": ("7f5cbc3bea09bfbcae894470162b7f9230a4995feb4f4a5fd4f84b996f528038",),
    "skillsearch-recall": ("da06eefcb724d04c2c7c1f75a2f3844168265cc98dc2fb326b99cf35da2f03cd",),
    "skillsearch-visual": ("64a8b611a1bfc6c648e8dbcc05fe92f92ca74917683f567e16405177eedbd501",),
    "skillsearch-audit": ("8e60d3aaea3aca76ce15997a2b9e6d14b0b4967c9e32dc816ea90e6085876fa2",),
    "skillsearch-stack": ("6cf6926766ca0931e0cbd78c39421154fffa9f4b340d89d2bc1d76e7b9519dc7",),
    "skillsearch-save": ("2194e54eaf4e3d7256f08e0116b2176af8ce76c6e9ffb4e10acea7c7b7c4dd9a",),
    "skillsearch-create": ("1a8cff7368c1e6c6dd3957f14c7552b477937afa16b92e8ac8e71eae61011441",),
    "skillsearch-memory": ("ca20fa44ee32b3fe9cd9978c5f3b53291dceb1aa12e090c20e64d50176bf303e",),
    "skillsearch-doctor": ("6e2ce9f82dcaeb83964ca513f347aa77d2da550c3dc1232aeb400651b992c0d5",),
}


def fingerprint(dest, files=None):
    h = hashlib.sha256()
    # Path objects sort differently on Windows. Compare plain name parts instead.
    paths = dest.rglob("*") if files is None else (dest / rel for rel in files)
    for file in sorted(paths, key=lambda p: p.relative_to(dest).parts):
        if file.is_symlink():
            raise ValueError("Preserving linked files in " + str(dest))
        if file == dest / RECEIPT:
            continue
        if file.is_dir() or (file.parent.name == "__pycache__" and file.suffix == ".pyc"):
            continue
        if not file.is_file() or file.stat().st_size > 1024 * 1024:
            raise ValueError("Unexpected installation file.")
        h.update((file.relative_to(dest).as_posix() + "\0").encode())
        h.update(hashlib.sha256(file.read_bytes().replace(b"\r\n", b"\n")).digest())
    return h.hexdigest()


def managed_fingerprint(dest):
    """Only replace an untouched release. Do not adopt user-added files."""
    digest = fingerprint(dest)
    receipt = dest / RECEIPT
    if receipt.exists():
        if not receipt.is_file() or receipt.stat().st_size > 80:
            raise ValueError(f"Preserving an unexpected installation receipt in {dest}.")
        if receipt.read_bytes() != (digest + "\n").encode("ascii"):
            raise ValueError(f"Preserving a modified installation in {dest}.")
        return digest
    return digest if digest in PREVIOUS.get(dest.name, ()) else None


def folder(home, *parts):
    current = home
    for part in parts:
        current = current / part
        if current.is_symlink() or (current.exists() and not current.is_dir()):
            raise ValueError(f"Expected a directory here without a symlink: {current}")
    return current


def install(host, library, sync_url=None, upgrade=False):
    home = Path.home().resolve()
    targets = []
    for platform, base in HOSTS.items():
        if host not in ("both", platform):
            continue
        for name in NAMES:
            files = ["SKILL.md", "agents/openai.yaml"] + (CORE if name == "skillsearch" else [])
            dest = folder(home, base, "skills", name)
            previous = managed_fingerprint(dest) if dest.exists() and upgrade else None
            for rel in files:
                src = ROOT / name / rel
                if (
                    not src.resolve().is_relative_to(ROOT.resolve())
                    or src.is_symlink()
                    or not src.is_file()
                ):
                    raise ValueError(f"Missing or invalid distribution file: {src}")
                if dest.exists() and previous is None:
                    old = dest / rel
                    folder(dest, *Path(rel).parts[:-1])
                    if (
                        old.is_symlink()
                        or not old.is_file()
                        or old.read_bytes() != src.read_bytes()
                    ):
                        raise ValueError(
                            f"Preserving a different version of {dest}. Move it aside before reinstalling."
                        )
            if not dest.exists() or (
                previous is not None and previous != fingerprint(ROOT / name, files)
            ):
                targets.append((dest, files, previous))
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
    for dest, files, previous in targets:
        dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dest.parent, prefix=".new-") as tmp:
            stage = Path(tmp) / dest.name
            for rel in files:
                output = stage / rel
                output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                output.write_bytes((ROOT / dest.name / rel).read_bytes())
                output.chmod(0o600)
            # The receipt moves with the complete folder. No separate database,
            # release list updates or network requests are needed to recognize it.
            receipt = stage / RECEIPT
            receipt.write_bytes((fingerprint(stage) + "\n").encode("ascii"))
            receipt.chmod(0o600)
            if previous is not None:
                if dest.is_symlink() or managed_fingerprint(dest) != previous:
                    raise ValueError("Previous version changed while installing.")
                # Keep the old directory until the new one is in place.
                old = Path(tmp) / "previous"
                dest.rename(old)
                try:
                    stage.rename(dest)
                except BaseException:
                    old.rename(dest)
                    raise
                continue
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
    print(
        f"skillsearch {VERSION}. Installed or updated {len(targets)} folders. All {len(NAMES) - 1} shortcuts are ready for {host}."
    )
    if library:
        print("Configured a local library path. The catalogue stays in place.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", choices=("both", *HOSTS), default="both")
    parser.add_argument(
        "--upgrade", action="store_true", help="Replace only verified unmodified earlier installations"
    )
    sources = parser.add_mutually_exclusive_group()
    sources.add_argument(
        "--library",
        type=Path,
        help="Optional JSON or offline HTML file to use as the personal default",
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
        install(args.host, args.library, args.sync_library, args.upgrade)
    except (KeyError, IndexError, TypeError, subprocess.SubprocessError):
        parser.error("Full library verification failed. No starter catalogue was selected.")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
