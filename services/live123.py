"""Check narrow source facts without running candidate code."""
import ast
import re

from .integrity import repository_text


def simple_returns(path, source):
    if not path.endswith(".py") or len(source) > 250_000:
        return []
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError):
        return []
    facts = []
    lines = source.splitlines()
    for node in ast.walk(tree):
        if not isinstance(node, ast.FunctionDef) or node.decorator_list:
            continue
        body = node.body
        if ast.get_docstring(node) is not None:
            body = body[1:]
        if len(body) != 1 or not isinstance(body[0], ast.Return):
            continue
        ret = body[0]
        if ret.value is None or ret.lineno != ret.end_lineno:
            continue
        raw = lines[ret.lineno - 1]
        if len(raw) > 200 or repository_text(raw) != raw:
            continue
        facts.append((node.name, path, ret.lineno, ast.unparse(ret.value)))
    return facts


def check_return(facts, question, answer, repo):
    """Compare explicit source expressions. Different expressions can produce the same value."""
    claim = re.match(
        r"(?:(?:correction|i was wrong)[,:.]\s*)?(?:the\s+)?(?:(?:function|method)\s+)?"
        r"\x60?(\w+)\x60?(?:\([^()]*\))?(?:\s+(?:function|method))?\s+"
        r"(?:directly\s+)?returns?\s*:?\s*(.+)$",
        answer.strip(), re.I | re.S)
    if not claim:
        return
    name, expression = claim.groups()
    if not re.search(r"\b"+re.escape(name)+r"\b",question,re.I):
        return
    expression = re.sub(r"^\x60{3}(?:python|py)?\s*", "", expression.strip())
    expression = expression.split("\x60\x60\x60")[0].strip()
    expression = re.sub(r"^return\s+", "", expression)
    hits = [fact for fact in facts if fact[0] == name]
    if len(hits) != 1 or len(expression) > 1500:
        return
    _, path, number, expected = hits[0]
    # Parse only the leading expression, allowing a separate explanation below it.
    parts = expression.splitlines()
    for end in range(1, min(len(parts), 12)+1):
        fragment = "\n".join(parts[:end]).strip().removesuffix(".").strip("\x60")
        try:
            given = ast.parse(fragment, mode="eval").body
            exact = ast.unparse(given) == expected
            break
        except (SyntaxError, ValueError, RecursionError):
            continue
    else:
        return
    if not exact and (end < len(parts) or not isinstance(given, (ast.Call, ast.Constant, ast.Subscript, ast.Attribute))):
        return
    if not exact and "directly return" not in answer.lower():
        return
    citation = dict(type="code", repo=repo, path=path, start_line=number, end_line=number)
    status = "verified" if exact else "contradicted"
    text = ("Matches" if exact else "Differs from") + f" the return expression in {name} at {path}:{number}."
    return status, text, citation, [repo, path, number, name]


def live_notes(rows):
    notes = dict(verified=[], contradicted=[], unclear=[])
    for turn, row in enumerate(rows, 1):
        text = f"Q{turn} · {row['repo'] or 'General'} · {row['assessment']}"
        evidence = list(row["evidence"])
        if row["status"] == "contradicted" and row["fact"]:
            for later, reply in enumerate(rows[turn:], turn+1):
                if reply["fact"] == row["fact"] and reply["status"] == "verified":
                    text += f" Corrected at Q{later}."
                    evidence.append(reply["evidence"][0])
                    break
        notes[row["status"]].append(dict(text=text, evidence=evidence))
    return notes
