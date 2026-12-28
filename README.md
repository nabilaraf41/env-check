# env-check

[![tests](https://github.com/nabilaraf41/env-check/actions/workflows/test.yml/badge.svg)](https://github.com/nabilaraf41/env-check/actions/workflows/test.yml)

"Works on my machine" is often one missing line in `.env`. This finds it before your app crashes.

```
$ python env_check.py
missing    DB_URL is in .env.example but not in .env
empty      API_KEY has no value in .env
undocumented  REDIS_URL is used in app/cache.py but not in .env.example
DANGER     .env is committed to git. Run: git rm --cached .env, then change those secrets
```

It prints variable names only, never their values, so the output is safe to paste in a chat or a CI log.

## Install

```
pip install git+https://github.com/nabilaraf41/env-check
env-check            # this folder
env-check ../my-app  # another one
```

Or grab the single file: `curl -O https://raw.githubusercontent.com/nabilaraf41/env-check/main/env_check.py`, then `python env_check.py`.

It exits with 1 if it finds a problem. No dependencies, Python 3.8+.

### Before every commit (pre-commit)

```yaml
# .pre-commit-config.yaml
repos:
  - repo: https://github.com/nabilaraf41/env-check
    rev: v0.1.0
    hooks:
      - id: env-check
```

### In Claude Code

```
/plugin marketplace add nabilaraf41/env-check
/plugin install env-check@env-check
```

Then type `/env-check`. It runs the check and offers to fix `.env.example` for you.

### In CI

```yaml
- uses: actions/checkout@v4
- run: pip install git+https://github.com/nabilaraf41/env-check && env-check
```

## What it reads

- `.env` and `.env.example` (change them with `--env` and `--example`)
- Python: `os.environ["X"]`, `os.environ.get("X")`, `os.environ.setdefault("X", ...)`, `os.getenv("X")`
- JavaScript and TypeScript: `process.env.X`, `process.env["X"]`, `import.meta.env.X`, `const { X } = process.env`

## Limits

- Names built while the code runs, like `os.getenv(prefix + "_KEY")`, are not found.
- It only looks at whether `.env` is tracked now. A secret in older commits is still there.
