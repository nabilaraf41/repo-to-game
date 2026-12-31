import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from . import build


def main(argv=None):
    p = argparse.ArgumentParser(prog="repo-to-game", description="Turn a Python repo into a game you play in the browser.")
    p.add_argument("repo", nargs="?", default=".", help="a folder, or a https:// git address (default: this folder)")
    p.add_argument("-o", "--out", default="game.html", help="file to write (default: game.html)")
    p.add_argument("--levels", type=int, default=8, help="most levels to make (default: 8)")
    p.add_argument("--only", default="", metavar="PATH", help="only make levels from files whose path starts with this, like src/api")
    a = p.parse_args(argv)

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        root = Path(a.repo)
        if re.match(r"https://", a.repo):
            root = Path(tmp) / "repo"
            try:
                done = subprocess.run(["git", "clone", "--quiet", "--depth", "1", "--", a.repo, str(root)],
                                      env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})  # fail instead of asking for a password
            except FileNotFoundError:
                sys.exit("Downloading a repo needs git. Install it, or give me a folder instead.")
            if done.returncode:
                sys.exit("Couldn't download that repo.")
            title = a.repo.rstrip("/").removesuffix(".git").rsplit("/", 1)[-1]
        elif root.is_dir():
            title = root.resolve().name
        else:
            sys.exit(f"{a.repo} is not a folder or a https:// address.")
        html, levels = build(root, title, max_levels=max(1, a.levels), only=a.only)

    if not levels and a.only:
        sys.exit(f"No level found in {a.only}. Write the path from the top of the repo, like src/api. "
                 "Tests, docs and examples are skipped.")
    if not levels:
        sys.exit("No level found. It needs Python functions of 5 to 32 lines, and enough of them to ask questions.")
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(html, encoding="utf-8")
    print(f"{len(levels)} levels from {title}. Open {a.out} in your browser.")


if __name__ == "__main__":
    main()
