"""Makes questions about a function. Every right answer comes from the parsed code, never from a guess."""
import re


def pick(rng, right, wrong, text, why, code=None):
    """Mix the right answer with up to three wrong ones. None if there aren't enough."""
    wrong = sorted({w for w in wrong if w != right})
    if len(wrong) < 2:
        return None
    options = rng.sample(wrong, min(3, len(wrong))) + [right]
    rng.shuffle(options)
    return {"q": text, "code": code, "options": options, "answer": options.index(right), "why": why}


def words(func):
    return set(re.findall(r"\w+", "\n".join(func.source)))


def full_lines(func):
    """{position: text} of lines that make sense on their own."""
    lines = {i: func.source[i].strip() for i in func.statements}
    return {i: l for i, l in lines.items() if 12 <= len(l) <= 64 and l[0] not in "#\"'@" and l[-1] not in "([{,\\"}


def ask_missing_line(func, others, rng):
    stripped = [l.strip() for l in func.source]
    good = [i for i, l in full_lines(func).items() if 0 < i < len(stripped) - 1 and stripped.count(l) == 1]
    if not good:
        return None
    i = rng.choice(good)
    opens_block = stripped[i].endswith(":")
    wrong = {l for o in others for l in full_lines(o).values() if l.endswith(":") == opens_block} - set(stripped)
    indent = func.source[i][:len(func.source[i]) - len(stripped[i])]
    code = "\n".join([func.source[i - 1], indent + "????????", func.source[i + 1]])
    return pick(rng, stripped[i], wrong, f"A bug ate a line of {func.name}(). Which one goes back?",
                f"It's line {func.numbers[i]} of {func.file}.", code)


def ask_calls(func, others, rng):
    own_name = func.name.split(".")[-1]
    ours = sorted(c for c in func.calls if len(c) > 2 and c != own_name)
    if not ours:
        return None
    seen = words(func)
    wrong = {c for o in others for c in o.calls if len(c) > 2} - seen
    right = rng.choice(ours)
    return pick(rng, right + "()", {c + "()" for c in wrong}, f"Which of these does {func.name}() call?",
                f"{right}() is in there. The others never appear in it.")


def ask_params(func, others, rng):
    show = lambda p: "(" + ", ".join(p) + ")"
    wrong = {show(o.params) for o in others if set(o.params) != set(func.params)}
    return pick(rng, show(func.params), wrong, f"What does {func.name}() take in?",
                f"{func.name}{show(func.params)}")


def ask_returns(func, others, rng):
    ours = [r for r in func.returns if len(r) <= 60]
    if not ours:
        return None
    wrong = {r for o in others for r in o.returns if len(r) <= 60} - set(func.returns)
    right = rng.choice(ours)
    return pick(rng, right, wrong, f"What can {func.name}() return?", f"return {right}")


def ask_doc(func, others, rng):
    if not 15 <= len(func.doc) <= 120 or func.name.split(".")[-1].lower() in func.doc.lower():
        return None
    wrong = {o.name + "()" for o in others if o.doc != func.doc and o.name != func.name}
    return pick(rng, func.name + "()", wrong, f"Which function says this about itself?\n\u201c{func.doc}\u201d",
                f"That's the docstring of {func.name}().")


KINDS = [ask_missing_line, ask_calls, ask_returns, ask_params, ask_doc]


def questions_for(func, others, rng, count):
    """Up to `count` questions, each of a different kind."""
    kinds = KINDS[:]
    rng.shuffle(kinds)
    made = (kind(func, others, rng) for kind in kinds)
    return [q for q in made if q][:count]
