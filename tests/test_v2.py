"""Behavioral tests for everyday requests, workflows and local discovery."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "skills/skillsearch/scripts/skillsearch.py"


class Local(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.project = self.home / "store"
        self.project.mkdir()
        (self.project / "index.html").write_text(
            "<html><img src='photo.jpg'><button></button><style>div{animation:spin 2s}</style></html>"
        )
        self.env = {
            "HOME": str(self.home),
            "PATH": os.environ["PATH"],
            "CLAUDE_CONFIG_DIR": str(self.home / ".claude"),
            "CODEX_HOME": str(self.home / ".codex"),
        }
        self.state = self.home / ".config/skillsearch/state.json"

    def cli(self, *args, host="codex", fail=False, cwd=None):
        proc = subprocess.run(
            [sys.executable, "-I", str(CLI), "--host", host, *map(str, args)],
            capture_output=True,
            text=True,
            env=self.env,
            cwd=cwd or self.project,
            timeout=25,
        )
        self.assertNotIn("Traceback", proc.stderr)
        self.assertEqual(proc.returncode == 0, not fail, (proc.stderr, proc.stdout))
        return json.loads(proc.stdout) if not fail else proc.stderr

    def skill(self, root, name, desc):
        path = root / "skills" / name / "SKILL.md"
        path.parent.mkdir(parents=True)
        path.write_text(f"---\nname: {name}\ndescription: {desc}\n---\n\nPrivate example text")
        return path

    def test_basic_words_and_negative_control(self):
        self.skill(
            self.home / ".agents", "gsap-scrolltrigger", "Pin elements with scroll animation."
        )
        self.skill(self.home / ".claude", "durable-objects", "Keep server objects alive.")
        for query, expected in [
            ("keep the object still while the page moves past it", "gsap-scrolltrigger"),
            ("pin a heading", "gsap-scrolltrigger"),
            ("the pictures move at different speeds", "gsap-scrolltrigger"),
            ("my page feels too plain", "layout-rhythm"),
            ("the title looks like someone is typing", "interaction-timing"),
            ("sticky title in a long section", "gsap-scrolltrigger"),
            ("the background moves slower than everything else", "gsap-scrolltrigger"),
            ("my cart forgets what I typed", "regression-trace"),
            ("the button stopped working", "regression-trace"),
            ("this looks cramped and hard to read", "layout-rhythm"),
            ("words appear one by one", "interaction-timing"),
            ("add subtitles while people talk", "render-preflight"),
        ]:
            result = self.cli("search", query, "--type", "skill")
            self.assertEqual(result["matches"]["skill"][0]["key"], "skill:" + expected, query)
        self.assertTrue(self.cli("stack", "quantize earthquake seismograms")["gaps"])
        self.assertFalse(self.state.exists())

    def test_stack_and_visual(self):
        for name in ("gsap-scrolltrigger", "gsap-core"):
            self.skill(self.project / ".agents", name, "Build motion on scroll using GSAP.")
        query = "Keep the title still as the story passes by"
        data = self.cli("visual", query)
        self.assertIn("pinned scrolling", data["concepts"])
        keys = [item["key"] for item in data["steps"]]
        self.assertEqual(keys, ["skill:gsap-core", "skill:gsap-scrolltrigger", "plugin:playwright"])
        self.assertTrue(data["checks"])
        data = self.cli("stack", query + " without gsap")
        self.assertFalse(any("gsap" in item["key"] for item in data["steps"]))
        self.cli("visual", "--frames", self.home / "frames", fail=True)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "Optional FFmpeg")
    def test_sample_local_clip(self):
        media = self.home / "example.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                "color=blue:size=100x80:rate=12",
                "-t",
                "1",
                "-c:v",
                "mpeg4",
                str(media),
            ],
            env=self.env,
            check=True,
        )
        target = self.home / "samples"
        data = self.cli("visual", "--media", media, "--frames", target)["media"]
        self.assertEqual((data["width"], data["height"], len(data["frames"])), (100, 80, 6))
        for item in data["frames"]:
            self.assertEqual(Path(item["path"]).stat().st_mode & 0o777, 0o600)
        self.cli("visual", "--media", media, "--frames", target, fail=True)

    def test_discovery_and_host_separation(self):
        doc = self.skill(
            self.project / ".claude",
            "river-profile",
            "Plot river depth charts with graduated levels.",
        )
        self.skill(self.home / ".codex", "crystal-map", "Identify crystal structures.")
        hidden = self.project / ".claude/skills/link"
        hidden.symlink_to(doc.parent, target_is_directory=True)
        cache = self.home / ".codex/plugins/cache/demo/atlas/1.0.0"
        (cache / ".codex-plugin").mkdir(parents=True)
        (cache / ".codex-plugin/plugin.json").write_text(
            json.dumps({"name": "atlas", "description": "Map rivers"})
        )
        self.skill(cache, "river-map", "Find rivers on a map.")
        self.assertEqual(
            self.cli("search", "crystal structures")["matches"]["skill"][0]["key"],
            "skill:crystal-map",
        )
        result = self.cli("show", "skill:river-profile", "plugin:atlas", "skill:river-map")
        self.assertNotIn("Private example text", json.dumps(result))
        self.assertEqual(len(result["skill:river-profile"]["locations"]), 1)
        self.assertEqual(result["skill:river-map"]["requires_plugin"], "atlas")
        r = self.cli("apply", "skill:river-profile")["results"]["skill:river-profile"]
        self.assertEqual(r["status"], "other host guidance only")
        self.assertEqual(
            self.cli("apply", "skill:river-profile", host="claude")["results"][
                "skill:river-profile"
            ]["read"],
            str(doc),
        )

    def test_registered_libraries_and_local_prompts(self):
        folder = self.home / "briefs"
        folder.mkdir()
        (folder / "orbital.md").write_text(
            "---\ndescription: An orbital journey around a galaxy\n---\nOriginal instructions"
        )
        self.cli("memory", "source", folder)
        self.assertIn("prompt:orbital", self.cli("show", "prompt:orbital"))
        self.cli("memory", "remove-source", folder)
        self.cli("show", "prompt:orbital", fail=True)
        library = self.home / "other.json"
        library.write_text(
            json.dumps(
                {
                    "resources": [
                        {
                            "type": "Skill",
                            "slug": "chord-layout",
                            "title": "Chord layout",
                            "categories": ["design"],
                            "summary": "Arrange chord diagrams.",
                            "body": "Place the labels along the circumference.",
                        }
                    ]
                }
            )
        )
        self.cli("memory", "source", library)
        data = self.cli("apply", "skill:chord-layout", "skill:layout-rhythm")["results"]
        self.assertIn("circumference", Path(data["skill:chord-layout"]["read"]).read_text())
        self.assertIn("spacing", Path(data["skill:layout-rhythm"]["read"]).read_text())
        library.unlink()
        self.assertFalse(self.cli("doctor")["ready"])

    def remember(self, name="gliding-title", outcome="accepted"):
        return self.cli(
            "save",
            name,
            "skill:interaction-timing",
            "plugin:playwright",
            "--step",
            "Keep the title still inside its section",
            "--goal",
            "Moonlit staircase",
            "--check",
            "Verify the release at the end",
            "--lesson",
            "Internal-only detail",
            "--file",
            "index.html",
            "--setting",
            "Use the existing heading offset",
            "--outcome",
            outcome,
        )

    def test_memory_control_and_portability(self):
        self.remember()
        self.assertEqual(self.state.stat().st_mode & 0o777, 0o600)
        other = self.home / "other"
        other.mkdir()
        result = self.cli("search", "Moonlit staircase", cwd=other, host="claude")
        self.assertEqual(result["matches"]["skill"][0]["saved_outcome"], "accepted")
        self.assertEqual(result["workflows"][0]["name"], "gliding-title")
        for phrase in ("gliding-title", "use gliding-title on this page", "repeat gliding title"):
            saved = self.cli("stack", phrase, cwd=other)
            self.assertEqual(saved["workflow"], "gliding-title")
            self.assertEqual(len(saved["steps"]), 2)
            self.assertFalse(saved["gaps"])
        self.assertEqual(
            self.cli("stack", "gliding-title without Playwright")["gaps"], ["plugin:playwright"]
        )
        self.assertIn(
            "Internal-only detail", self.cli("run", "gliding-title", cwd=other)["lessons"]
        )
        out = other / "public.json"
        self.cli("export", "gliding-title", out)
        for term in ("Internal-only", "store", "index.html", "accepted", str(self.home)):
            self.assertNotIn(term, out.read_text())
        self.cli("export", "gliding-title", out, fail=True)
        self.cli("memory", "exclude")
        self.assertFalse(self.cli("memory", "list", cwd=other)["workflows"])
        self.cli("run", "gliding-title", cwd=other, fail=True)
        self.cli("memory", "include")
        self.cli("memory", "forget", "gliding-title")
        self.assertEqual(self.cli("import", out, host="claude")["outcome"], "unverified")
        self.assertFalse(self.cli("run", "gliding-title")["lessons"])
        self.cli("create", "unreviewed", "--recipe", "gliding-title", fail=True)

    def test_preferences_rejections_and_sensitive_values(self):
        self.remember(outcome="rejected")
        self.cli("create", "private", "--recipe", "gliding-title", fail=True)
        self.assertEqual(
            self.cli("memory", "prefer", "cinematic motion")["preferences"]["cinematic motion"],
            "prefer",
        )
        self.cli("memory", "avoid", "skill:layout-rhythm")
        self.cli("memory", "reset", "cinematic motion")
        self.assertEqual(
            self.cli("memory", "profile")["preferences"], {"skill:layout-rhythm": "avoid"}
        )
        for value in (
            "password is example",
            "/Users/person/client",
            "someone@example.invalid",
            "token=example",
        ):
            self.cli("memory", "prefer", value, fail=True)
            self.assertNotIn(value, self.state.read_text())

    def test_generate_and_exercise_new_skill(self):
        self.remember()
        result = self.cli("create", "story-title", "--recipe", "gliding-title")
        text = (Path(result["path"]) / "SKILL.md").read_text()
        self.assertIn("Verify the release", text)
        self.assertNotIn("Internal-only", text)
        self.cli("create", "story-title", "--recipe", "gliding-title", fail=True)
        draft = self.home / "spec.json"
        spec = {
            "description": "Use to verify heading length.",
            "steps": ["Check the heading."],
            "checks": ["Test a short example."],
            "files": {
                "tests/check.py": "assert len('A short title') < 50\n",
                "references/info.md": "Use a legible type size.",
            },
        }
        draft.write_text(json.dumps(spec))
        created = self.cli("create", "title-review", "--spec", draft, "--install", host="claude")
        subprocess.run(
            [sys.executable, "-I", str(Path(created["path"]) / "tests/check.py")],
            check=True,
            env=self.env,
        )
        self.assertIn("skill:title-review", self.cli("show", "skill:title-review"))
        spec["files"] = {"scripts/../escape.py": "print('bad path')"}
        draft.write_text(json.dumps(spec))
        self.cli("create", "bad-output", "--spec", draft, fail=True)

    def test_audit_and_doctor(self):
        findings = self.cli("audit")["findings"]
        self.assertTrue(any("alt text" in entry["finding"] for entry in findings))
        self.assertTrue(any("motion fallback" in entry["finding"] for entry in findings))
        self.assertTrue(all(entry["paths"] == ["index.html"] for entry in findings))
        health = self.cli("doctor")
        self.assertTrue(health["ready"])
        self.assertEqual(health["shortcuts"], 14)
        self.assertEqual(health["catalogue"], "starter")
        self.assertFalse(self.cli("--library", self.home / "absent.json", "doctor")["ready"])

    def test_recall_different_words_and_project_exclusion(self):
        old = self.home / "earlier"
        old.mkdir()
        self.skill(self.home / ".agents", "gsap-scrolltrigger", "Pin a section on scroll.")
        session = self.home / ".claude/projects/demo/chat.jsonl"
        session.parent.mkdir(parents=True)
        events = [
            ("user", "Pin the perfume bottle on scroll"),
            (
                "assistant",
                [
                    {
                        "type": "tool_use",
                        "id": "a",
                        "name": "Skill",
                        "input": {"skill": "gsap-scrolltrigger"},
                    }
                ],
            ),
            ("user", [{"type": "tool_result", "tool_use_id": "a", "content": "Private response"}]),
        ]
        session.write_text(
            "".join(
                json.dumps({"cwd": str(old), "type": role, "message": {"content": content}}) + "\n"
                for role, content in events
            )
        )
        q = "the object stayed in place as I moved down the page"
        self.assertFalse(self.cli("recall", q)["matches"])
        data = self.cli("recall", q, "--scope", "all")
        self.assertEqual(data["matches"][0]["evidence"], "invoked")
        self.assertEqual(data["candidate"]["steps"][0]["key"], "skill:gsap-scrolltrigger")
        self.assertNotIn("perfume", json.dumps(data))
        self.assertNotIn("Private response", json.dumps(data))
        self.cli("memory", "exclude", cwd=old)
        self.assertFalse(self.cli("recall", q, "--scope", "all")["matches"])
        self.cli("recall", q, cwd=old, fail=True)

    def test_apply_everywhere(self):
        key = "skill:layout-rhythm"
        for host, base in (("claude", ".claude"), ("codex", ".agents")):
            doc = self.home / base / "skills/layout-rhythm/SKILL.md"
            for status in ("installed", "already present"):
                data = self.cli("apply", key, "--everywhere", host=host, cwd=self.home)
                self.assertEqual(data["scope"], "every project")
                self.assertEqual(data["results"][key]["status"], status)
                self.assertEqual(Path(data["results"][key]["read"]), doc)
            doc.write_text("my edits")
            self.cli("apply", key, "--everywhere", host=host, fail=True)
            self.assertEqual(doc.read_text(), "my edits")
        self.assertEqual([p.name for p in self.project.iterdir()], ["index.html"])
        self.cli("apply", key, cwd=self.home, fail=True)

    def test_plugin_everywhere_uses_user_scope(self):
        tools = self.home / "bin"
        tools.mkdir()
        fake = tools / "claude"
        log = self.home / "args"
        fake.write_text(f'#!/bin/sh\necho "$@" >> "{log}"\n')
        fake.chmod(0o700)
        self.env["PATH"] = f"{tools}:{self.env['PATH']}"
        # A copy limited to this project must not count as installed everywhere.
        copy = self.home / "cache"
        copy.mkdir()
        (copy / "README.md").write_text("Playwright")
        registry = self.home / ".claude/plugins/installed_plugins.json"
        registry.parent.mkdir(parents=True)
        entry = {"scope": "local", "projectPath": str(self.project), "installPath": str(copy)}
        registry.write_text(
            json.dumps({"plugins": {"playwright@claude-plugins-official": [entry]}})
        )
        flags = ("apply", "plugin:playwright", "--install-plugin")
        self.cli(*flags, host="claude")
        self.assertFalse(log.exists())
        self.cli(*flags, "--everywhere", host="claude")
        self.assertIn("install playwright", log.read_text())
        self.assertIn("--scope user", log.read_text())

    def test_installer_preserves_local_edits_with_upgrade(self):
        cmd = [sys.executable, "-I", str(ROOT / "install.py"), "--host", "both", "--upgrade"]
        for _ in range(2):
            subprocess.run(cmd, env=self.env, check=True, capture_output=True)
        path = self.home / ".claude/skills/skillsearch/SKILL.md"
        path.write_text("local version")
        self.assertNotEqual(subprocess.run(cmd, env=self.env, capture_output=True).returncode, 0)
        self.assertEqual(path.read_text(), "local version")


if __name__ == "__main__":
    unittest.main()
