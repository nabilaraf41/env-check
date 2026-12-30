"""Find .env problems before they break your app. Prints variable names only, never values."""
import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

CODE = {".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte"}
SKIP = {".git", "node_modules", ".venv", "venv", "dist", "build", ".next", "__pycache__", "site-packages"}
KEY = re.compile(r"^\s*(?:export\s+)?([A-Za-z_]\w*)\s*=\s*(.*)$")
USED = re.compile(
    r"""(?:process\.env|import\.meta\.env)\.([A-Z_][A-Z0-9_]*)"""
    r"""|process\.env\[\s*['"](\w+)['"]"""
    r"""|os\.environ\[\s*['"](\w+)['"]\s*\](?!\s*=[^=])"""  # not when it is being set
    r"""|(?:os\.environ\.(?:get|setdefault)|os\.getenv|\bgetenv)\(\s*['"](\w+)['"]"""
)
# const { A, B: b, C = "x" } = process.env
UNPACKED = re.compile(r"\{([^{}]*)\}\s*=\s*(?:process|import\.meta)\.env\b(?!\s*[.\[])")
BUILT_IN = {"NODE_ENV", "MODE", "DEV", "PROD", "SSR", "BASE_URL", "PATH", "HOME", "CI", "GITHUB_ACTIONS",
            "DJANGO_SETTINGS_MODULE"}


def read_text(path):
    """PowerShell 5 saves UTF-16 when you use >, so look at the first bytes."""
    data = path.read_bytes()
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", errors="replace")
    return data.decode("utf-8-sig", errors="replace")


def read_env(path):
    """Returns {name: has_a_value}."""
    found = {}
    if path.exists():
        lines = read_text(path).splitlines()
        skip_to = 0
        for i, line in enumerate(lines):
            if i < skip_to:
                continue
            m = KEY.match(line)
            if m:
                value = m[2].strip()
                found[m[1]] = value not in ("", '""', "''") and not value.startswith("#")
                quote = value[:1]
                if quote in ('"', "'") and quote not in value[1:]:  # the value goes on over the next lines
                    skip_to = next((j + 1 for j in range(i + 1, len(lines)) if quote in lines[j]), 0)
    return found


def names_in(text):
    for m in USED.finditer(text):
        yield next(g for g in m.groups() if g)
    for m in UNPACKED.finditer(text):
        inside = re.sub(r"""//.*|"[^"\n]*"|'[^'\n]*'""", "", m[1])
        for part in inside.split(","):
            name = re.match(r"\s*([A-Za-z_]\w*)\s*(?=[:=]|$)", part)
            if name:
                yield name[1]


def used_in_code(root):
    """Returns {name: first file that reads it}."""
    found = {}
    for folder, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP and not Path(folder, d, "pyvenv.cfg").exists())
        for path in (Path(folder, f) for f in sorted(files)):
            if path.suffix in CODE:
                for name in names_in(path.read_text(encoding="utf-8", errors="ignore")):
                    found.setdefault(name, path.relative_to(root).as_posix())
    return {k: v for k, v in found.items() if k not in BUILT_IN}


def check(root=".", env=".env", example=".env.example"):
    """Returns a list of problems as text."""
    root = Path(root)
    have, want, used = read_env(root / env), read_env(root / example), used_in_code(root)
    out = []
    if (root / env).exists():
        out += [f"missing    {k} is in {example} but not in {env}" for k in want if k not in have]
        out += [f"empty      {k} has no value in {env}" for k in want if have.get(k) is False and want[k]]
    out += [f"undocumented  {k} is used in {used[k]} but not in {example}" for k in used if k not in want]
    try:
        tracked = subprocess.run(["git", "ls-files", "--", env], cwd=root, capture_output=True, text=True).stdout
    except FileNotFoundError:
        tracked = ""
        print(f"note: git not found, so I couldn't check if {env} is committed", file=sys.stderr)
    if tracked.strip():
        out.append(f"DANGER     {env} is committed to git. Run: git rm --cached {env}, then change those secrets")
    return out


def main(argv=None):
    p = argparse.ArgumentParser(prog="env-check", description=__doc__)
    p.add_argument("root", nargs="?", default=".", help="project folder (default: here)")
    p.add_argument("--env", default=".env")
    p.add_argument("--example", default=".env.example")
    a = p.parse_args(argv)
    if not Path(a.root).is_dir():
        p.error(f"{a.root} is not a folder")
    problems = check(a.root, a.env, a.example)
    print("\n".join(problems) or "ok: no .env problems found")
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main())
