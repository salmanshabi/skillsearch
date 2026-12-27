"""Data access for the NEXT library. Never run code from the site or a project."""

import base64
import getpass
import hashlib
import json
import os
import re
import subprocess
import sys
import warnings
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, build_opener

from catalogue import load_json, package

LIMIT = 256 * 1024 * 1024
CONFIG = Path.home() / ".config" / "skillsearch" / "library"
STARTER = Path(__file__).resolve().parents[1] / "references" / "starter.json"
URGE = "Use --library with an absolute JSON or HTML path, or --live with a compatible HTTPS URL."


def read_script(html, key):
    marker = ('<script id="' + key + '" type="application/json">').encode()
    i = html.find(marker)
    end = html.find(b"</script>", i + len(marker))
    if i < 0 or end < 0:
        raise ValueError(
            "Missing NEXT data. Use the offline export or --live for the hosted sign-in page."
        )
    return json.loads(html[i + len(marker) : end])


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("Unexpected redirect from the NEXT library.")


def fetch(base, asset=""):
    u = urlsplit(base)
    if (
        u.scheme != "https"
        or not u.hostname
        or u.username is not None
        or u.password is not None
        or u.query
        or u.fragment
    ):
        raise ValueError("Use a plain HTTPS library address with no credentials, query or fragment.")
    if asset and not re.fullmatch(r"data/[a-f0-9]{40}\.bin", asset):
        raise ValueError("Invalid NEXT asset reference.")
    with build_opener(NoRedirect()).open(base + asset, timeout=25) as response:
        data = response.read((32 if asset else 5) * 1024 * 1024 + 1)
    if asset and hashlib.sha256(data).hexdigest()[:40] != asset[5:-4]:
        raise ValueError("Incomplete or incorrect NEXT asset.")
    return data


def decrypt(data, secret, password=False):
    # Match the existing NEXT installer. Only a private pipe carries the password or key.
    js = """
    const c=require('node:crypto'), b=require('node:fs').readFileSync(0);
    const n=b.readUInt32BE(0),s=b.subarray(4,4+n),v=b.subarray(4+n);
    const pass=process.argv[1]==='index';
    const key=pass?c.pbkdf2Sync(s,v.subarray(0,32),1200000,32,'sha256'):s;
    const box=v.subarray(pass?32:0);
    try {
      const aes=c.createDecipheriv('aes-256-gcm',key,box.subarray(0,12));
      aes.setAuthTag(box.subarray(-16));
      process.stdout.write(Buffer.concat([aes.update(box.subarray(12,-16)),aes.final()]));
    } finally {key.fill(0);b.fill(0)}
    """
    env = {k: v for k, v in os.environ.items() if k not in ("NODE_OPTIONS", "NODE_PATH")}
    result = subprocess.run(
        ["node", "-e", js, "index" if password else "package"],
        input=len(secret).to_bytes(4, "big") + secret + data,
        capture_output=True,
        check=False,
        env=env,
        timeout=40,
    )
    if result.returncode:
        raise ValueError(
            "Could not verify the protected library or package. Check your password and Node installation."
        )
    return result.stdout


class Library:
    def __init__(self, args):
        self.live = args.live
        self.portable = False
        self._files = None
        if self.live:
            if not sys.stdin.isatty():
                raise ValueError(
                    "Use --live only in an interactive terminal with a hidden password prompt."
                )
            self.source = args.live.rstrip("/") + "/"
            ref = re.search(rb"data/[a-f0-9]{40}\.bin", fetch(self.source))
            if not ref:
                raise ValueError("No catalogue in the NEXT sign-in page.")
            packet = fetch(self.source, ref[0].decode())
            with warnings.catch_warnings():
                warnings.simplefilter("error", getpass.GetPassWarning)
                try:
                    secret = getpass.getpass("NEXT library password: ").encode()
                except (getpass.GetPassWarning, EOFError):
                    raise ValueError("A private interactive prompt is required.") from None
            self.html = decrypt(packet, secret, True)
            del secret
        else:
            selected = args.library or os.getenv("SKILLSEARCH_LIBRARY")
            if not selected and CONFIG.is_file():
                selected = CONFIG.read_text(encoding="utf-8").strip()
            if not selected:
                selected = STARTER
            file = Path(selected).expanduser()
            if not file.is_absolute() or not file.is_file():
                raise ValueError("Library path unavailable. " + URGE)
            if file.stat().st_size > LIMIT:
                raise ValueError("Unexpectedly large NEXT export.")
            self.html = file.read_bytes()
            self.source = str(file)
            self.portable = file.suffix.lower() == ".json"
        self.rows = load_json(self.html) if self.portable else read_script(self.html, "data")
        self.ids = {r["id"]: r for r in self.rows}
        if not self.ids or len(self.ids) != len(self.rows):
            raise ValueError("Missing or duplicate catalogue IDs.")
        self.by_key = {key(r): r for r in self.rows}
        if len(self.by_key) != len(self.rows):
            raise ValueError("Duplicate package identifiers in catalogue.")

    def archive(self, row):
        if self.portable:
            return package(row)
        if self._files is None:
            self._files = read_script(self.html, "files")
        entry = self._files[row["slug"]]
        if self.live:
            ident, encoded = entry
            return decrypt(
                fetch(self.source, "data/" + ident + ".bin"), base64.b64decode(encoded, validate=True)
            )
        return base64.b64decode(entry, validate=True)

    def get(self, handle):
        if handle not in self.by_key:
            raise ValueError("Use the complete key returned by search, including its prefix: " + handle)
        r = self.by_key[handle]
        if r.get("slug", "").split("-")[0] == "skillsearch":
            raise ValueError("skillsearch cannot install itself.")
        return r


def key(row):
    kind = row["type"]
    if kind in ("Skill", "Prompt"):
        return kind.lower() + ":" + row["slug"]
    if kind == "Plugin":
        return "plugin:" + row["title"]
    return "id:" + row["id"]
