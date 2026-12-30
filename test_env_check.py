import contextlib
import io
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from env_check import check, main, names_in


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
        self.write("manage.py", "os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'site.settings')")
        self.write("node_modules/x/i.js", "process.env.NOT_MINE")
        self.write(".venv312/pyvenv.cfg", "")
        self.write(".venv312/Scripts/y.py", "os.getenv('LIB_ONLY')")
        text = "\n".join(check(self.root))
        for name in ("API_URL", "VITE_KEY", "DB_URL"):
            self.assertIn(name, text)
        self.assertNotIn("NODE_ENV", text)
        self.assertNotIn("DJANGO", text)
        self.assertNotIn("NOT_MINE", text)
        self.assertNotIn("LIB_ONLY", text)

    def test_unpacked_in_javascript(self):
        code = """const {
          API_URL, // the server, NOT_THIS
          DB_URL: db,
          MODE_NAME = "a, B, c",
          ...rest
        } = process.env;
        const { VITE_KEY } = import.meta.env; const { x } = process.env.CONFIG; const { y } = props"""
        self.assertEqual(sorted(names_in(code)), ["API_URL", "CONFIG", "DB_URL", "MODE_NAME", "VITE_KEY"])

    def test_setting_is_not_reading(self):
        code = """os.environ["SET"] = "1"; os.environ.setdefault("PORT", "80")
        if os.environ["READ"] == "1": pass"""
        self.assertEqual(sorted(names_in(code)), ["PORT", "READ"])

    def test_never_prints_values(self):
        self.write(".env", "OLD=supersecret123\n")
        self.write(".env.example", "NEW=\n")
        self.assertNotIn("supersecret123", "\n".join(check(self.root)))

    def test_value_over_several_lines(self):
        self.write(".env.example", 'KEY="-----BEGIN KEY-----\nabcDEF123==\n-----END KEY-----"\nNEXT=\n')
        self.write(".env", "OTHER=1\n")
        text = "\n".join(check(self.root))
        self.assertNotIn("abcDEF123", text)
        self.assertIn("missing    KEY", text)
        self.assertIn("missing    NEXT", text)

    def test_quote_that_never_closes(self):
        self.write(".env", 'A="oops\nB=2\n')
        self.write(".env.example", "A=\nB=\n")
        self.assertEqual(check(self.root), [])

    def test_env_saved_by_powershell_or_an_old_editor(self):
        self.write(".env.example", "A=\nB=\n")
        for data in ("A=1\r\nB=2\r\n".encode("utf-16"), b"A=1\nB=caf\xe9\n"):
            (self.root / ".env").write_bytes(data)
            self.assertEqual(check(self.root), [])

    def test_wrong_folder(self):
        with self.assertRaises(SystemExit) as stop, contextlib.redirect_stderr(io.StringIO()) as err:
            main([str(self.root / "typo")])
        self.assertEqual(stop.exception.code, 2)
        self.assertIn("is not a folder", err.getvalue())

    def test_works_without_git(self):
        self.write(".env", "A=1\n")
        self.write(".env.example", "A=\n")
        with mock.patch("subprocess.run", side_effect=FileNotFoundError), contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(check(self.root), [])
        self.assertIn("git not found", err.getvalue())

    def test_committed_env(self):
        self.write(".env", "A=1\n")
        for cmd in (["init", "-q"], ["add", "-f", ".env"]):
            subprocess.run(["git", *cmd], cwd=self.root, check=True, capture_output=True)
        self.assertIn("DANGER", "\n".join(check(self.root)))


if __name__ == "__main__":
    unittest.main()
