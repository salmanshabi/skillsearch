"""Simulated Windows conditions: no fcntl or O_NOFOLLOW, and mode bits that look shared."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PRELUDE = """
import os, subprocess, sys, tempfile, types
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
calls = []
def locking(fd, mode, size):
    calls.append((mode, size))
    if len(calls) == 1:
        raise OSError("busy")
sys.modules["fcntl"] = None
sys.modules["msvcrt"] = types.SimpleNamespace(LK_NBLCK=2, locking=locking)
import memory
class Windows:
    name = "nt"
    def __getattr__(self, key):
        if key == "O_NOFOLLOW":
            raise AttributeError(key)
        return getattr(os, key)
memory.os = Windows()
"""

CHECK = """
import review, skillsearch
memory.update(lambda s: s["preferences"].update(motion="existing tools"))
state = memory.config() / "state.json"
state.chmod(0o666)
assert memory.read()["preferences"] == {"motion": "existing tools"}
assert calls == [(2, 1), (2, 1)], calls
"""


class Windows(unittest.TestCase):
    def run_check(self, code):
        with tempfile.TemporaryDirectory() as home:
            proc = subprocess.run(
                [sys.executable, "-I", "-c", code, str(ROOT / "skills/skillsearch/scripts")],
                env={"HOME": home, "PATH": os.environ["PATH"]},
                capture_output=True,
                text=True,
                timeout=25,
            )
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_memory_without_posix_modules(self):
        self.run_check(PRELUDE + CHECK)


if __name__ == "__main__":
    unittest.main()
