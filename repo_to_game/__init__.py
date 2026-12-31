"""Turn a Python repo into a platform game where the code is the level."""
import json
import random
from collections import defaultdict
from pathlib import Path

from .questions import questions_for
from .reader import read_functions

BOSS_QUESTIONS = 3
POOL = 200  # how many other functions to take wrong answers from


def make_levels(root, max_levels=8, per_level=3, seed=0, only=""):
    rng = random.Random(seed)  # same repo, same game
    functions = read_functions(root)
    by_file = defaultdict(list)
    only = only.replace("\\", "/").removeprefix("./")
    only = "" if only == "." else only
    for f in functions:
        if f.file.startswith(only):
            by_file[f.file].append(f)
    levels = []
    for file, funcs in by_file.items():
        ready = []
        for f in sorted(funcs, key=lambda f: -len(f.source)):
            pool = rng.sample(functions, min(POOL, len(functions)))
            others = [o for o in pool if o.source != f.source]
            questions = questions_for(f, others, rng, BOSS_QUESTIONS)
            if questions:
                ready.append((f, questions))
            if len(ready) == per_level:
                break
        ready.reverse()  # longest last: that one is the boss
        if ready:
            levels.append({"file": file, "functions": [
                {"name": f.name, "numbers": f.numbers, "lines": f.spans, "questions": q if f is ready[-1][0] else q[:1]}
                for f, q in ready]})
    size = lambda level: sum(len(f["lines"]) for f in level["functions"])
    return sorted(sorted(levels, key=size, reverse=True)[:max_levels], key=size)


def build(root, title, **options):
    """The whole game as one HTML page. Returns (html, levels)."""
    levels = make_levels(root, **options)
    data = json.dumps({"title": title, "levels": levels}).replace("<", "\\u003c")  # code may contain </script>
    page = (Path(__file__).parent / "game.html").read_text(encoding="utf-8")
    return page.replace("__GAME_DATA__", data), levels
