---
description: Find missing, empty and undocumented .env variables in this project
---
Run `pip install -q git+https://github.com/nabilaraf41/env-check` if `env-check` is not installed, then run `env-check $ARGUMENTS`.
Show the result. Never open or print the .env file itself: it holds secrets.
For each "undocumented" line, offer to add the name to .env.example with an empty value (ask first).
For a DANGER line, explain the fix step by step and say the secrets in it must be changed, since they are already in git history.
