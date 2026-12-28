"""Exercise upgrades across successive source changes without hard-coded new hashes."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ".skillsearch-installed.sha256"


class Upgrades(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.src = self.home / "checkout"
        shutil.copytree(ROOT / "skills", self.src / "skills")
        shutil.copyfile(ROOT / "install.py", self.src / "install.py")
        self.targets = [self.home / base / "skills" for base in (".agents", ".claude")]

    def install(self, success=True):
        result = subprocess.run(
            [sys.executable, "-I", str(self.src / "install.py"), "--host", "both", "--upgrade"],
            env={**os.environ, "HOME": str(self.home), "USERPROFILE": str(self.home)},
            cwd=self.home,
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        self.assertEqual(result.returncode == 0, success, result.stderr)
        return result.stdout

    def change(self, n):
        for name in ("skillsearch", "skillsearch-recall"):
            path = self.src / "skills" / name / "SKILL.md"
            path.write_bytes(path.read_bytes() + f"\nEdit {n}\n".encode())

    def test_unlisted_releases_and_idempotence(self):
        self.install()
        for n in range(3):
            self.change(n)
            self.install()
            for target in self.targets:
                for name in ("skillsearch", "skillsearch-recall"):
                    installed = target / name
                    self.assertEqual(
                        (installed / "SKILL.md").read_bytes(),
                        (self.src / "skills" / name / "SKILL.md").read_bytes(),
                    )
                    self.assertRegex((installed / RECEIPT).read_text(), r"^[\da-f]{64}\n$")
        self.assertIn("updated 0 folders", self.install())

    def test_unmanaged_file_stops_upgrade_before_any_replacement(self):
        self.install()
        local = self.targets[1] / "skillsearch-recall" / "notes.txt"
        local.write_text("keep")
        original = (self.targets[0] / "skillsearch" / "SKILL.md").read_bytes()
        self.change(1)
        self.install(success=False)
        self.assertEqual(local.read_text(), "keep")
        self.assertEqual((self.targets[0] / "skillsearch" / "SKILL.md").read_bytes(), original)

    def test_changed_receipt_refuses_replacement(self):
        self.install()
        receipt = self.targets[0] / "skillsearch" / RECEIPT
        receipt.write_text("invalid")
        self.change(1)
        self.install(success=False)
        self.assertEqual(receipt.read_text(), "invalid")


if __name__ == "__main__":
    unittest.main()
