"""End-to-end tests with a temporary home, example library and synthetic transcripts."""

import base64
import hashlib
import io
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "skills" / "skillsearch"
CLI = DIST / "scripts" / "skillsearch.py"


class SkillSearchTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.project = self.home / "current"
        self.project.mkdir()
        self.env = {
            **os.environ,
            "HOME": str(self.home),
            "USERPROFILE": str(self.home),
            "CODEX_HOME": str(self.home / ".codex"),
            "CLAUDE_CONFIG_DIR": str(self.home / ".claude"),
        }
        self.env.pop("SKILLSEARCH_LIBRARY", None)

    def execute(self, *args, success=True):
        res = subprocess.run(
            [sys.executable, "-I", *map(str, args)],
            cwd=self.project,
            env=self.env,
            capture_output=True,
            text=True,
            check=False,
            timeout=20,
        )
        self.assertEqual(res.returncode == 0, success, (res.stdout, res.stderr))
        return res.stdout

    def run_cli(self, *args, host="codex", cli=CLI):
        return json.loads(self.execute(cli, "--host", host, *args))

    def test_reusable_install_and_shortcuts(self):
        for _ in range(2):
            self.execute(ROOT / "install.py")
        for host, folder in (("codex", ".agents"), ("claude", ".claude")):
            parent = self.home / folder / "skills"
            self.assertEqual(len(list(parent.glob("skillsearch*/SKILL.md"))), 15)
            cli = parent / "skillsearch/scripts/skillsearch.py"
            for lane, query, want in [
                ("design", "typography", "layout-rhythm"),
                ("dev", "bug fix", "regression-trace"),
                ("motion", "animation", "interaction-timing"),
                ("3d", "webgl", "scene-budget"),
                ("video", "captions", "render-preflight"),
                ("marketing", "campaign", "launch-copy"),
            ]:
                doc = parent / ("skillsearch-" + lane) / "SKILL.md"
                self.assertTrue(doc.is_file())
                self.assertTrue((doc.parent / "../skillsearch/SKILL.md").is_file())
                data = self.run_cli("search", query, "--category", lane, host=host, cli=cli)
                self.assertEqual(data["matches"]["skill"][0]["key"], "skill:" + want)
        changed = self.home / ".agents/skills/skillsearch/SKILL.md"
        changed.write_text("local")
        self.execute(ROOT / "install.py", success=False)
        self.assertEqual(changed.read_text(), "local")
        self.assertFalse(list(self.project.iterdir()))

    def test_project_reuse_and_conflict(self):
        (self.project / "index.html").touch()
        for host, base in (("codex", ".agents"), ("claude", ".claude")):
            for expected in ("installed", "already present"):
                data = self.run_cli("apply", "skill:layout-rhythm", "prompt:assembly-view", host=host)[
                    "results"
                ]
                self.assertEqual(data["skill:layout-rhythm"]["status"], expected)
                self.assertTrue(Path(data["prompt:assembly-view"]["also_read"]).is_file())
            status = self.run_cli("status", host=host)
            self.assertIn("html", status["stack"])
            self.assertEqual(len(status["present"]), 2)
            existing = self.project / base / "skills/layout-rhythm/SKILL.md"
            existing.write_text("personal")
            self.execute(CLI, "--host", host, "apply", "skill:layout-rhythm", success=False)
            self.assertEqual(existing.read_text(), "personal")

    def test_custom_catalogue(self):
        f = self.home / "custom.json"
        skill = {
            "type": "Skill",
            "slug": "type-scale",
            "summary": "Choose a modular type scale.",
            "title": "Type scale",
            "categories": ["design"],
            "body": "Preserve baseline spacing.",
        }
        f.write_text(json.dumps({"resources": [skill]}))
        self.execute(ROOT / "install.py", "--library", f)
        data = self.run_cli("apply", "skill:type-scale")
        self.assertIn(skill["body"], Path(data["results"]["skill:type-scale"]["read"]).read_text())
        skill["slug"] = "../escape"
        f.write_text(json.dumps({"resources": [skill]}))
        self.execute(CLI, "--host", "codex", "search", "type", success=False)

    def test_sync_requires_hidden_terminal(self):
        result = subprocess.run(
            [
                sys.executable,
                "-I",
                str(ROOT / "install.py"),
                "--sync-library",
                "https://example.invalid/",
            ],
            cwd=self.project,
            env=self.env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"Terminal", result.stderr)
        self.assertFalse((self.home / ".config/skillsearch").exists())
        self.assertFalse((self.home / ".agents").exists())

    @unittest.skipUnless(shutil.which("node"), "Encrypted library sync requires Node.js 20+")
    def test_sync_full_catalogue_offline_and_failed_refresh(self):
        sys.path.insert(0, str(ROOT))
        sys.path.insert(0, str(DIST / "scripts"))
        import install
        import library_next
        import sync_library

        binary = subprocess.check_output(["node", "-p", "process.execPath"], text=True).strip()
        self.env["PATH"] = str(Path(binary).parent) + os.pathsep + self.env["PATH"]
        seal = """
        const c = require('node:crypto'), input = require('node:fs').readFileSync(0);
        const secret = input.subarray(0,32), salt = c.randomBytes(32), iv = c.randomBytes(12);
        const index = process.argv[1] === 'index';
        const key = index ? c.pbkdf2Sync(secret, salt, 1200000, 32, 'sha256') : secret;
        const cipher = c.createCipheriv('aes-256-gcm', key, iv);
        process.stdout.write(Buffer.concat([...(index ? [salt] : []), iv,
            cipher.update(input.subarray(32)), cipher.final(), cipher.getAuthTag()]));
        """

        def encrypt(data, key, mode):
            return subprocess.check_output([binary, "-e", seal, mode], input=key + data)

        password = secrets.token_hex(16)
        key = secrets.token_bytes(32)
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w") as z:
            z.writestr("river-guide/SKILL.md", "---\nname: river-guide\ndescription: Map rivers.\n---\n")
        package = encrypt(archive.getvalue(), key, "package")
        pid = hashlib.sha256(package).hexdigest()[:40]
        encoded = base64.b64encode(key).decode()
        rows = [
            {
                "id": "river",
                "slug": "river-guide",
                "title": "River guide",
                "type": "Skill",
                "summary": "Map rivers",
                "media": {"image": [pid, encoded]},
            }
        ]
        cfg = self.home / ".config/skillsearch/library"
        snapshot = cfg.with_name("full-library.html")

        def site():
            body = sync_library.block("data", rows) + sync_library.block(
                "files", {"river-guide": [pid, encoded]}
            )
            index = encrypt(body, password.encode(), "index")
            ref = "data/" + hashlib.sha256(index).hexdigest()[:40] + ".bin"
            return {"": ref.encode(), ref: index, "data/" + pid + ".bin": package}

        server = site()

        def sync():
            install.install("both", None, "https://example.invalid/private/")

        with ExitStack() as mocks:
            mocks.enter_context(patch.dict(os.environ, self.env, clear=True))
            mocks.enter_context(patch.object(sys.stdin, "isatty", return_value=True))
            mocks.enter_context(
                patch.object(library_next, "fetch", side_effect=lambda url, path="": server[path])
            )
            prompt = mocks.enter_context(
                patch.object(library_next.getpass, "getpass", return_value="incorrect")
            )
            with self.assertRaises(ValueError):
                sync()
            self.assertFalse(cfg.exists() or snapshot.exists() or (self.home / ".agents").exists())
            prompt.return_value = password
            sync()
            self.assertEqual(prompt.call_count, 2)
            self.assertEqual(cfg.read_text().strip(), str(snapshot))
            self.assertEqual(snapshot.stat().st_mode & 0o777, 0o600)
            self.assertEqual(cfg.stat().st_mode & 0o777, 0o600)
            self.assertEqual(cfg.parent.stat().st_mode & 0o777, 0o700)
            original = snapshot.read_bytes()
            for f in self.home.rglob("*"):
                if f.is_file():
                    for value in (password.encode(), key, encoded.encode()):
                        self.assertNotIn(value, f.read_bytes())
            with (
                patch.object(sync_library.time, "sleep"),
                patch.object(
                    library_next.Library, "archive", side_effect=ConnectionError("interrupted")
                ) as interrupted,
            ):
                with self.assertRaises(ConnectionError):
                    sync()
                self.assertEqual(interrupted.call_count, 3)
                self.assertEqual(snapshot.read_bytes(), original)
            server["data/" + pid + ".bin"] = package[:-4]
            with self.assertRaises(ValueError):
                sync()
            self.assertEqual(snapshot.read_bytes(), original)
            rows[0]["title"] = "Updated river guide"
            server = site()
            sync()
            self.assertNotEqual(snapshot.read_bytes(), original)
            self.assertEqual(prompt.call_count, 5)
        for host, base in (("codex", ".agents"), ("claude", ".claude")):
            helper = self.home / base / "skills/skillsearch/scripts/skillsearch.py"
            data = self.run_cli("show", "skill:river-guide", host=host, cli=helper)
            self.assertEqual(data["skill:river-guide"]["title"], "Updated river guide")
            applied = self.run_cli("apply", "skill:river-guide", host=host, cli=helper)
            self.assertEqual(applied["results"]["skill:river-guide"]["status"], "installed")

    def test_plugin_and_host_boundaries(self):
        plugin = self.run_cli("search", "browser", "--type", "plugin")["matches"]["plugin"][0]
        self.assertEqual(plugin["key"], "plugin:playwright")
        item = json.loads(self.execute(CLI, "--host", "codex", "apply", plugin["key"], success=False))
        self.assertEqual(item["results"][plugin["key"]]["status"], "unavailable")
        self.execute(CLI, "--host", "codex", "apply", plugin["key"], "--install-plugin", success=False)
        self.assertFalse(list(self.project.iterdir()))

    def logs(self, rel, events):
        dest = self.home / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text("\n".join(map(json.dumps, events)) + "\n" + "unreadable row\n", encoding="utf-8")

    def test_history_evidence_scope_privacy_and_categories(self):
        def codex(kind, **fields):
            return {"type": kind, "payload": fields}

        events = [
            codex("session_meta", cwd=str(self.project)),
            codex(
                "event_msg",
                type="user_message",
                message="Create a glass product viewer internal_phrase_42",
            ),
            codex(
                "response_item",
                type="function_call",
                name="exec_command",
                call_id="a",
                arguments=json.dumps({"cmd": "cat ~/.agents/skills/scene-budget/SKILL.md"}),
            ),
            codex(
                "response_item",
                type="function_call_output",
                call_id="a",
                output="Process exited with code 0\nOutput:\nopaque text",
            ),
            codex(
                "response_item",
                type="function_call",
                name="exec_command",
                call_id="b",
                arguments='{"cmd":"cat ~/.agents/skills/missing-one/SKILL.md"}',
            ),
            codex("response_item", type="function_call_output", call_id="b", output="Exit code: 1"),
            codex(
                "response_item",
                type="message",
                role="assistant",
                content=[{"type": "output_text", "text": "I used layout-rhythm."}],
            ),
        ]
        self.logs(".codex/sessions/2026/rollout-abc.jsonl", events)

        def claude(role, content):
            return {
                "type": role,
                "cwd": str(self.home / "other"),
                "message": {"role": role, "content": content},
            }

        self.logs(
            ".claude/projects/other/abc.jsonl",
            [
                claude("user", "Build a rotating glass viewer. private_detail_87"),
                claude(
                    "assistant",
                    [
                        {
                            "type": "tool_use",
                            "id": "x",
                            "name": "Skill",
                            "input": {"skill": "assembly-view"},
                        }
                    ],
                ),
                claude(
                    "user", [{"type": "tool_result", "tool_use_id": "x", "content": "do not expose"}]
                ),
                claude(
                    "assistant",
                    [
                        {
                            "type": "tool_use",
                            "id": "y",
                            "name": "Read",
                            "input": {"file_path": "/tmp/bad-one/SKILL.md"},
                        }
                    ],
                ),
                claude("user", [{"type": "tool_result", "tool_use_id": "y", "is_error": True}]),
            ],
        )
        local = self.run_cli("history", "glass viewer")
        self.assertEqual([i["skill"] for i in local["matches"]], ["scene-budget", "layout-rhythm"])
        self.assertEqual(local["matches"][1]["evidence"], "mentioned")
        allhits = self.run_cli(
            "history",
            "which skill did I use in one of my chats to create a glass viewer",
            "--scope",
            "all",
            "--category",
            "3d",
            "--max-files",
            "0",
            host="claude",
        )
        self.assertEqual(
            [(i["skill"], i["evidence"]) for i in allhits["matches"]],
            [("assembly-view", "invoked"), ("scene-budget", "read instructions")],
        )
        only = self.run_cli("history", "rotating", "--scope", "all", "--source", "claude")
        self.assertEqual([r["host"] for r in only["matches"]], ["claude"])
        for text in (
            "opaque text",
            "private_detail_87",
            "internal_phrase_42",
            "do not expose",
            str(self.home),
        ):
            self.assertNotIn(text, json.dumps([local, allhits, only]))
        self.assertFalse(list(self.project.iterdir()))
        self.assertEqual(self.run_cli("history", "bananas")["matches"], [])

    def test_codex_custom_tool_and_archived_sessions(self):
        self.logs(
            ".codex/archived_sessions/rollout-old.jsonl",
            [
                {"type": "session_meta", "payload": {"cwd": str(self.project)}},
                {
                    "type": "response_item",
                    "payload": {
                        "type": "message",
                        "role": "user",
                        "content": [{"text": "Animate the carousel."}],
                    },
                },
                {
                    "type": "response_item",
                    "payload": {
                        "type": "custom_tool_call",
                        "call_id": "a",
                        "name": "exec",
                        "input": "await tools.exec_command({cmd:'cat /home/demo/interaction-timing/SKILL.md'})",
                    },
                },
                {
                    "type": "response_item",
                    "payload": {
                        "type": "custom_tool_call_output",
                        "call_id": "a",
                        "output": "---\nname: interaction-timing\n---",
                    },
                },
            ],
        )
        result = self.run_cli("history", "carousel", "--category", "motion")
        self.assertEqual(result["matches"][0]["keys"], ["skill:interaction-timing"])

    def test_recall_finds_current_instructions_for_an_uncatalogued_skill(self):
        def event(role, content):
            return {"type": role, "cwd": "/old/store", "message": {"role": role, "content": content}}

        self.logs(
            ".claude/projects/old/other.jsonl",
            [
                event("user", "Preserve the drawer position when the transition reverses."),
                event(
                    "assistant",
                    [
                        {
                            "type": "tool_use",
                            "id": "a",
                            "name": "Skill",
                            "input": {"skill": "drawer-ease"},
                        }
                    ],
                ),
                event("user", [{"type": "tool_result", "tool_use_id": "a", "content": "success"}]),
            ],
        )
        docs = [
            self.project / ".agents/skills/drawer-ease/SKILL.md",
            self.home / ".codex/skills/drawer-ease/SKILL.md",
            self.home / ".claude/skills/drawer-ease/SKILL.md",
        ]
        for doc in docs:
            doc.parent.mkdir(parents=True)
            doc.write_text("---\nname: drawer-ease\n---\nLocal instructions.\n")
        args = ["history", "drawer position", "--scope", "all", "--category", "motion"]
        codex = self.run_cli(*args)
        match = codex["matches"][0]
        self.assertEqual(match["keys"], [])
        self.assertEqual(match["host"], "claude")
        self.assertEqual(codex["target_host"], "codex")
        self.assertEqual(
            match["installed"],
            ["./.agents/skills/drawer-ease/SKILL.md", "~/.codex/skills/drawer-ease/SKILL.md"],
        )
        claude = self.run_cli(*args, host="claude")
        self.assertEqual(claude["matches"][0]["installed"], ["~/.claude/skills/drawer-ease/SKILL.md"])
        for text in ("Local instructions.", str(self.home), "/old/store"):
            self.assertNotIn(text, json.dumps([codex, claude]))

        docs[0].unlink()
        docs[0].symlink_to(docs[2])
        fresh = self.run_cli(*args)
        self.assertEqual(fresh["matches"][0]["installed"], ["~/.codex/skills/drawer-ease/SKILL.md"])


if __name__ == "__main__":
    unittest.main()
