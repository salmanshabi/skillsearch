"""Build a private, local Skillsearch export from an authorized encrypted catalogue.

Nothing here persists the sign-in document, asset keys, application code or credentials.
"""

import base64
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from urllib.error import HTTPError, URLError

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent / "skills" / "skillsearch" / "scripts"))
from library_next import LIMIT, Library, read_script  # noqa: E402


def atomic_private_write(path, data):
    """Use an owner-only file and publish only complete writes."""
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError("The library destination must be a regular file.")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".sync-", dir=path.parent) as tmp:
        stage = Path(tmp) / "new"
        with os.fdopen(os.open(stage, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(stage, path)


def get_archive(lib, row):
    """Retry transient transport failures only. Never save the unsealed manifest."""
    for attempt in range(3):
        try:
            content = lib.archive(row)
            break
        except (URLError, TimeoutError, ConnectionError) as exc:
            if attempt == 2 or (
                isinstance(exc, HTTPError) and exc.code not in (408, 429, 500, 502, 503, 504)
            ):
                raise
            time.sleep(1 + attempt)
    if not zipfile.is_zipfile(io.BytesIO(content)):
        raise ValueError("A library package is invalid.")
    return row["slug"], base64.b64encode(content).decode("ascii")


def block(name, obj):
    data = json.dumps(obj, separators=(",", ":"), ensure_ascii=False).replace("<", r"\u003c")
    return f'<script id="{name}" type="application/json">{data}</script>\n'.encode()


def download(url):
    try:
        node = subprocess.run(
            ["node", "--version"],
            capture_output=True,
            check=True,
            timeout=10,
            env={k: v for k, v in os.environ.items() if k not in ("NODE_OPTIONS", "NODE_PATH")},
        )
        major = int(node.stdout.strip().lstrip(b"v").split(b".")[0])
        if major < 20:
            raise ValueError
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise ValueError(
            "A working Node.js 20+ installation is required to unlock the library."
        ) from exc
    print("Unlock the full library once to install a private offline copy for this user.", flush=True)
    # The normal live reader prompts on a real TTY and decrypts locally via a private pipe.
    lib = Library(SimpleNamespace(live=url, library=None))
    rows = [
        {k: v for k, v in row.items() if k not in ("media", "image", "textures", "cover")}
        for row in lib.rows
    ]
    packages = [row for row in rows if row.get("slug")]
    # Resolve the manifest once for read-only use by the download workers.
    lib._files = read_script(lib.html, "files")
    if (
        not packages
        or len(lib._files) != len(packages)
        or set(lib._files) != {x["slug"] for x in packages}
    ):
        raise ValueError(
            "The catalogue and package list differ. Try again after the library is published."
        )
    if any(not isinstance(v, list) or len(v) != 2 for v in lib._files.values()):
        raise ValueError("Unexpected encrypted package list.")
    data = block("data", rows)
    total = len(data)
    files = {}
    print(f"Verified {len(rows)} entries. Downloading {len(packages)} packages…", flush=True)
    with ThreadPoolExecutor(max_workers=6) as pool:
        for slug, encoded in pool.map(lambda r: get_archive(lib, r), packages):
            total += len(encoded)
            if total > LIMIT:
                raise ValueError("Library exceeds the local reader's limit.")
            files[slug] = encoded
            if len(files) % 40 == 0:
                print(f"Downloaded {len(files)} of {len(packages)} packages.", flush=True)
    payload = data + block("files", files)
    if len(payload) > LIMIT:
        raise ValueError("Library exceeds the local reader's limit.")
    return payload, len(rows), len(files)
