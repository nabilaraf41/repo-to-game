import ast
import contextlib
import io
import json
import re
import tempfile
import unittest
import warnings
from pathlib import Path
from unittest import mock

from repo_to_game import build, make_levels
from repo_to_game.__main__ import main
from repo_to_game.reader import read_functions

SAMPLE = '''
import os

def load(
    path,
    *, strict: bool = False,
) -> list:
    """Read the settings file.

    A long story that should not
    become part of the level.
    """
    text = open(path).read()
    if strict and not text:
        raise ValueError("empty </script> file")
    # TODO: cache this
    return text.splitlines()

def total(prices, tax):
    amount = 0
    for price in prices:
        amount += round(price * tax)
    amount = max(amount, 0)
    return amount

class Shop:
    def label(self, name, *extra, **options):
        clean = name.strip().title()
        if extra:
            clean += ", ".join(extra)
        options.pop("colour", None)
        return f"{clean} shop"

async def fetch(url, retries):
    for attempt in range(retries):
        page = await get(url)
        if page:
            break
    return page or None

def show(rows):
    width = max(len(row) for row in rows)
    for row in rows:
        line = row.ljust(width)
        print(line)
    return width
'''


class GameTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "shop.py").write_text(SAMPLE, encoding="utf-8")

    def questions(self):
        """Every question that any seed can produce."""
        for seed in range(150):
            for level in make_levels(self.root, per_level=9, seed=seed):
                for f in level["functions"]:
                    for q in f["questions"]:
                        yield f["name"], q

    def test_reads_functions(self):
        found = {f.name: f for f in read_functions(self.root)}
        self.assertEqual(set(found), {"load", "total", "Shop.label", "fetch", "show"})
        self.assertEqual(found["load"].params, ("path", "strict"))
        self.assertEqual(found["Shop.label"].params, ("name", "*extra", "**options"))
        self.assertNotIn("long story", "\n".join(found["load"].source))

    def test_line_numbers_and_colours_match_the_file(self):
        real = SAMPLE.split("\n")
        for f in read_functions(self.root):
            for number, line, spans in zip(f.numbers, f.source, f.spans, strict=True):
                self.assertEqual(real[number - 1].strip(), line.strip())
                self.assertEqual("".join(text for text, _ in spans), line)

    def test_answers_are_right_and_wrong_options_are_wrong(self):
        tree = {n.name: n for n in ast.walk(ast.parse(SAMPLE)) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        kinds = set()
        for name, q in self.questions():
            body = ast.get_source_segment(SAMPLE, tree[name.split('.')[-1]])
            right = q["options"][q["answer"]]
            wrong = [o for o in q["options"] if o != right]
            self.assertGreaterEqual(len(wrong), 2)
            self.assertEqual(len(set(q["options"])), len(q["options"]))
            kind = re.sub(r"[\w.]+\(\)|\n.*", "", q["q"])
            kinds.add(kind)
            if "call?" in q["q"]:
                self.assertRegex(body, rf"\b{right[:-2]}\(")
                for w in wrong:
                    self.assertNotRegex(body, rf"\b{w[:-2]}\b")
            elif "ate a line" in q["q"]:
                lines = [l.strip() for l in body.split("\n")]
                before, _, after = (l.strip() for l in q["code"].split("\n"))
                i = lines.index(right)
                self.assertEqual(lines[i + 1], after)
                for w in wrong:
                    self.assertNotIn(w, lines)
                for option in q["options"]:  # a complete line, not a piece of one
                    ast.parse("async def f():\n while 1:\n  " + option + (" pass" if option.endswith(":") else ""))
            elif "return?" in q["q"]:
                returned = [ast.unparse(n.value) for n in ast.walk(tree[name.split('.')[-1]]) if isinstance(n, ast.Return)]
                self.assertIn(right, returned)
                self.assertFalse(set(wrong) & set(returned))
        self.assertEqual(len(kinds), 5, kinds)

    def test_same_repo_same_game(self):
        self.assertEqual(build(self.root, "shop"), build(self.root, "shop"))

    def test_code_cannot_break_out_of_the_page(self):
        html, _ = build(self.root, "</script><b>")
        self.assertEqual(html.count("</script>"), 2)  # the data block and the game
        data = re.search(r'type="application/json">(.*?)</script>', html, re.S)[1]
        self.assertEqual(json.loads(data)["title"], "</script><b>")

    def test_survives_broken_and_empty_repos(self):
        (self.root / "shop.py").write_text("print 'python 2'", encoding="utf-8")
        (self.root / "bad.py").write_bytes(b"\xff\xfe\x00")
        self.assertEqual(make_levels(self.root), [])

    def test_skips_a_file_python_cannot_parse(self):
        before = make_levels(self.root)
        (self.root / "generated.py").write_text("x = " + "-" * 20000 + "1", encoding="utf-8")
        for terms in (1500, 5000):  # the first one parses everywhere, but is too deep to walk through
            long_sum = " + ".join(["1"] * terms)
            (self.root / f"sum{terms}.py").write_text(f"def f(a):\n    b = a\n    c = b\n    d = c\n    return (\n{long_sum}\n)\n", encoding="utf-8")
        self.assertEqual(make_levels(self.root), before)

    def test_quiet_about_warnings_in_other_peoples_code(self):
        (self.root / "old.py").write_text('pattern = "\\d+"\n', encoding="utf-8")
        with warnings.catch_warnings(record=True) as seen:
            warnings.simplefilter("always")
            make_levels(self.root)
        self.assertEqual([str(w.message) for w in seen if issubclass(w.category, (SyntaxWarning, DeprecationWarning))], [])

    def test_makes_the_output_folder(self):
        out = self.root / "games" / "new" / "shop.html"
        with contextlib.redirect_stdout(io.StringIO()):
            main([str(self.root), "-o", str(out)])
        self.assertIn("<html", out.read_text(encoding="utf-8"))

    def test_only_makes_levels_from_that_part(self):
        for folder in ("src/api", "web"):
            (self.root / folder).mkdir(parents=True)
            (self.root / folder / "code.py").write_text(SAMPLE.replace("amount", folder[-3:]), encoding="utf-8")
        for only in ("src/api", "src/api/", "./src/api", "src\\api", "src/api/code.py"):
            self.assertEqual([l["file"] for l in make_levels(self.root, only=only)], ["src/api/code.py"], only)
        self.assertEqual(len(make_levels(self.root)), 3)
        self.assertEqual(len(make_levels(self.root, only=".")), 3)

    def test_only_still_takes_wrong_answers_from_the_whole_repo(self):
        (self.root / "one.py").write_text("def add_up(rows):\n    size = 2\n    total = 3\n    size = size or 1\n    return total\n", encoding="utf-8")
        self.assertEqual([l["file"] for l in make_levels(self.root, only="one.py")], ["one.py"])
        (self.root / "shop.py").unlink()  # alone, it has nothing to take wrong answers from
        self.assertEqual(make_levels(self.root, only="one.py"), [])

    def test_only_with_a_typo_names_the_folder(self):
        with self.assertRaises(SystemExit) as stop:
            main([str(self.root), "--only", "scr/api", "-o", str(self.root / "game.html")])
        self.assertIn("scr/api", str(stop.exception))
        self.assertFalse((self.root / "game.html").exists())

    def test_says_so_when_git_is_missing(self):
        with mock.patch("subprocess.run", side_effect=FileNotFoundError), self.assertRaises(SystemExit) as stop:
            main(["https://example.com/some/repo"])
        self.assertIn("needs git", str(stop.exception))


class Website(unittest.TestCase):
    def test_site_loads_the_code_of_this_version(self):
        top = Path(__file__).parent.parent
        version = re.search(r'version = "(.+?)"', (top / "pyproject.toml").read_text(encoding="utf-8"))[1]
        self.assertIn(f"repo-to-game@v{version}/", (top / "docs/play.html").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
