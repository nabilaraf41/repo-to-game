"""Reads Python files and picks the functions that make good levels. Never runs the code."""
import ast
import io
import keyword
import os
import tokenize
import warnings
from dataclasses import dataclass, field

SKIP_DIRS = {"venv", "env", "node_modules", "build", "dist", "site-packages", "tests", "test", "docs", "examples", "vendor"}
MIN_LINES, MAX_LINES = 5, 32
MAX_WIDTH = 100


@dataclass
class Function:
    file: str
    name: str
    source: list  # lines, without the common indent, docstring cut to its first line
    numbers: list  # line number in the file, one per line
    statements: list  # which lines of source are a whole statement, or the whole first line of an if, for...
    params: tuple
    calls: set
    returns: list
    doc: str
    spans: list = field(default_factory=list)  # per line: [[text, colour class], ...]


def python_files(root):
    for folder, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
        for name in sorted(files):
            if name.endswith(".py") and not name.startswith("test_") and name not in ("setup.py", "conftest.py"):
                yield os.path.join(folder, name)


def own_nodes(func):
    """Everything inside a function, but not inside the functions or classes nested in it."""
    stack = list(ast.iter_child_nodes(func))
    while stack:
        node = stack.pop()
        yield node
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            stack.extend(ast.iter_child_nodes(node))


def functions_in(tree, owner=""):
    """(name, node) for every function. Methods are named Class.method."""
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            yield owner + node.name, node
            yield from functions_in(node)
        elif isinstance(node, ast.ClassDef):
            yield from functions_in(node, node.name + ".")
        else:
            yield from functions_in(node, owner)


def call_name(node):
    if isinstance(node.func, ast.Name):
        return node.func.id
    if isinstance(node.func, ast.Attribute):
        return node.func.attr
    return None


def whole_statements(func, block, keep):
    """Positions in the shortened source. Leaves out the docstring and anything spread over several lines."""
    found = set()
    for node in own_nodes(func):
        if not isinstance(node, ast.stmt) or isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            continue
        line = node.lineno - func.lineno
        if node.lineno == node.end_lineno or hasattr(node, "body") and block[line].endswith(":"):
            found.add(line)
    return [i for i, line in enumerate(keep) if line in found]


def param_names(args):
    names = [a.arg for a in args.posonlyargs + args.args]
    if args.vararg:
        names.append("*" + args.vararg.arg)
    names += [a.arg for a in args.kwonlyargs]
    if args.kwarg:
        names.append("**" + args.kwarg.arg)
    return tuple(n for n in names if n not in ("self", "cls"))


def long_docstring(func):
    """Which lines of the function are docstring, after its first line. Counted from the def line."""
    if not ast.get_docstring(func):
        return range(0)
    doc = func.body[0]
    return range(doc.lineno - func.lineno + 1, doc.end_lineno - func.lineno + 1)


def colour(text):
    """One list of [text, class] per line. k keyword, s string, c comment, n number, d def name."""
    lines = text.split("\n")
    marks = [[""] * len(line) for line in lines]
    previous = ""
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            kind = ""
            if tok.type == tokenize.COMMENT:
                kind = "c"
            elif tok.type == tokenize.NUMBER:
                kind = "n"
            elif tok.type == tokenize.STRING or tokenize.tok_name[tok.type].startswith("FSTRING"):
                kind = "s"
            elif tok.type == tokenize.NAME:
                kind = "d" if previous in ("def", "class") else "k" if keyword.iskeyword(tok.string) else ""
            if tok.string.strip():
                previous = tok.string
            if kind:
                (r1, c1), (r2, c2) = tok.start, tok.end
                for r in range(r1 - 1, min(r2, len(lines))):
                    a = c1 if r == r1 - 1 else 0
                    b = c2 if r == r2 - 1 else len(lines[r])
                    marks[r][a:b] = [kind] * len(marks[r][a:b])
    except (tokenize.TokenError, SyntaxError):
        pass  # colours are only decoration
    out = []
    for line, mark in zip(lines, marks):
        spans = []
        for char, kind in zip(line, mark):
            if spans and spans[-1][1] == kind:
                spans[-1][0] += char
            else:
                spans.append([char, kind])
        out.append(spans)
    return out


def read_functions(root):
    found = []
    for path in python_files(root):
        try:
            with tokenize.open(path) as f:
                text = f.read()
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")  # "invalid escape sequence" and so on: not the player's problem
                tree = ast.parse(text)
        except (SyntaxError, UnicodeDecodeError, ValueError, OSError, MemoryError, RecursionError):
            continue  # Python 2, templates, broken files, generated files nested too deep for the parser
        lines = text.split("\n")
        rel = os.path.relpath(path, root).replace(os.sep, "/")
        for name, node in functions_in(tree):
            block = [l.expandtabs(4).rstrip() for l in lines[node.lineno - 1:node.end_lineno]]
            block = [l[min(node.col_offset, len(l) - len(l.lstrip())):] for l in block]
            spans = colour("\n".join(block))
            keep = [i for i in range(len(block)) if i not in long_docstring(node)]
            statements = whole_statements(node, block, keep)
            block, spans = [block[i] for i in keep], [spans[i] for i in keep]
            if not MIN_LINES <= len(block) <= MAX_LINES or max(map(len, block)) > MAX_WIDTH:
                continue
            own = list(own_nodes(node))
            found.append(Function(
                file=rel, name=name, source=block, numbers=[node.lineno + i for i in keep],
                statements=statements,
                params=param_names(node.args),
                calls={c for n in ast.walk(node) if isinstance(n, ast.Call) for c in [call_name(n)] if c},
                returns=sorted({ast.unparse(n.value) for n in own if isinstance(n, ast.Return) and n.value}),
                doc=(ast.get_docstring(node) or "").split("\n")[0].strip(),
                spans=spans,
            ))
    return found
