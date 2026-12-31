---
description: Turn this Python repo into a game you can play in the browser
argument-hint: [folder or https:// git address]
---

Run this from the user's project folder. Use `$ARGUMENTS` as the repo if it is given, otherwise `.`:

```
PYTHONPATH="${CLAUDE_PLUGIN_ROOT}" python -m repo_to_game <repo> -o game.html
```

If the user names one part of the repo, add `--only <path>`, written from the top of the repo (like `src/api`).

Tell the user how many levels it made and the full path of `game.html`. Don't commit the file. If the repo is private, say that the page contains parts of its code, so it shouldn't be put online.

If it finds no level, explain why from the message. Don't change the user's code to make levels.
