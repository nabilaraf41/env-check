import subprocess
import tempfile
import unittest
from pathlib import Path

from env_check import check


class EnvCheck(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def test_clean_project(self):
        self.write(".env", "export A=1\nB='x'\n# C=3\n")
        self.write(".env.example", "A=\nB=\n")
        self.write("app.py", "import os\nos.environ['A']; os.getenv('B')\n")
        self.assertEqual(check(self.root), [])

    def test_missing_and_empty(self):
        self.write(".env", "B=\n")
        self.write(".env.example", "A=\nB=changeme\n")
        text = "\n".join(check(self.root))
        self.assertIn("missing    A", text)
        self.assertIn("empty      B", text)

    def test_undocumented_in_js_and_python(self):
        self.write("web/a.ts", "process.env.API_URL; import.meta.env.VITE_KEY; process.env.NODE_ENV")
        self.write("b.py", "os.environ.get('DB_URL')")
        self.write("node_modules/x/i.js", "process.env.NOT_MINE")
        self.write(".venv312/pyvenv.cfg", "")
        self.write(".venv312/Scripts/y.py", "os.getenv('LIB_ONLY')")
        text = "\n".join(check(self.root))
        for name in ("API_URL", "VITE_KEY", "DB_URL"):
            self.assertIn(name, text)
        self.assertNotIn("NODE_ENV", text)
        self.assertNotIn("NOT_MINE", text)
        self.assertNotIn("LIB_ONLY", text)

    def test_never_prints_values(self):
        self.write(".env", "OLD=supersecret123\n")
        self.write(".env.example", "NEW=\n")
        self.assertNotIn("supersecret123", "\n".join(check(self.root)))

    def test_committed_env(self):
        self.write(".env", "A=1\n")
        for cmd in (["init", "-q"], ["add", "-f", ".env"]):
            subprocess.run(["git", *cmd], cwd=self.root, check=True, capture_output=True)
        self.assertIn("DANGER", "\n".join(check(self.root)))


if __name__ == "__main__":
    unittest.main()
