"""Retrieve bounded excerpts, preserving original file and line coordinates."""
import ast
import re
from collections import Counter
from math import log

from .integrity import repository_text

TEST = re.compile(r"(^|/)(tests?/|test_|smoke\.|Test[A-Z])|\.test\.|Test\.\w+$|_test\.", re.I)
STOP = set("the and for are was has this that with there they from your using used function returns what about part were have project would should could which when each into also implementation implemented test checks does one".split())


def terms(text):
    split = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    words = set(re.findall(r"[a-z_]\w{2,}|\d{3}", text.lower()))
    keys = (words | set(re.findall("[a-z]{3,}", split.lower()))) - STOP
    if "empty" in keys or re.search(r"\(\s*\[\s*\]\s*\)",text):
        keys.add("empty_collection")
    if "zero" in keys or re.search(r"\b0\b",text):
        keys.add("zero_value")
    return keys


def spans(path, code, size):
    if path.endswith(".py"):
        try:
            tree = ast.parse(code)
        except (SyntaxError, ValueError, RecursionError):
            tree = None
        if tree:
            functions = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
            if functions:
                imports=[n for n in tree.body if isinstance(n,(ast.Import,ast.ImportFrom))]
                for node in imports:
                    yield "",node.lineno,node.end_lineno,[]
                for node in functions:
                    updates = []
                    for child in ast.walk(node):
                        if not isinstance(child, ast.ExceptHandler) or not isinstance(child.type, ast.Name):
                            continue
                        step = child.body[0]
                        if (isinstance(step, ast.AugAssign) and isinstance(step.target, ast.Name)
                                and isinstance(step.op, ast.Add) and isinstance(step.value, ast.Constant)
                                and step.value.value == 1):
                            updates.append((child.type.id,step.target.id,child.lineno,step.lineno))
                    yield node.name, node.lineno, node.end_lineno, updates
                return
    if path.lower().endswith((".js",".ts",".jsx",".tsx")):
        # Align windows with top-level functions and test cases. Preserve preambles.
        boundaries=[]
        for i,line in enumerate(code.split("\n")[:size],1):
            m=re.match(r"^(?:(?:export |async )*function\s+(\w+)|(?:it|test)\s*\()",line)
            if m:
                boundaries.append((i,m[1] or ""))
        if boundaries:
            if boundaries[0][0]!=1:
                boundaries.insert(0,(1,""))
            for (first,name),(after,_) in zip(boundaries,boundaries[1:]+[(size+1,"")]):
                yield name,first,after-1,[]
            return
    yield "", 1, size, []


def index_file(path, code):
    if len(code) > 300_000:
        return
    lines = code.removesuffix("\n").split("\n")[:10000]
    for name, first, last, updates in spans(path, code, len(lines)):
        last = min(last, len(lines))
        for start in range(first, last + 1, 18):
            end = min(start + 25, last)
            kept = []
            for raw in lines[start-1:end]:
                line = raw.strip()
                if not line or line.startswith(("#", "//", "/*", "*", '"""', "'''")) or len(line) > 280:
                    continue
                if repository_text(line) == line:
                    kept.append(raw.rstrip())
            text = "\n".join(kept)
            if text:
                yield dict(path=path, name=name, start=start, end=end, text=text, terms=terms(text),
                           updates=[u for u in updates if start<=u[2] and u[3]<=end])
            if end == last:
                break


def retrieve(index, question, answer, topic):
    """Prefer explicit paths, identifiers and rare answer terms. Limit repeat windows."""
    docs = [item for item in index if bool(TEST.search(item["path"])) == (topic == "testing")]
    answer_terms = terms(answer)
    query = answer_terms | terms(question)
    frequencies = Counter(token for d in docs for token in d["terms"] & query)
    weights = {term: 1 + log((len(docs)+1)/(count+1)) for term,count in frequencies.items()}
    anchors = set(re.findall(r"\b\w+(?:\.\w+)+\b", answer.lower()))
    ranked = []
    for d in docs:
        if topic=="testing" and not re.search(r"\b(?:assert\w*|expect|check|should|verify\w*|test\w*)\b",d["text"],re.I):
            continue
        shared = d["terms"] & answer_terms
        named = bool(d["name"] and d["name"].lower() in query)
        explicit = d["path"].lower() in answer.lower()
        exact = sum(a in d["text"].lower() for a in anchors)
        if len(shared) < 2 and not ((named and shared) or exact or (explicit and shared)):
            continue
        score = sum(weights[t] for t in sorted(shared))
        score += sum(weights[t]*0.15 for t in sorted((d["terms"] & query)-shared))
        score += 12*explicit + 10*named + 8*exact
        if topic=="testing":
            score+=8*len(shared & {"zero_value","empty_collection"})
        # Break ties in favor of a focused excerpt with the same anchors.
        score /= 1+len(d["text"])/2100
        ranked.append((score,d))
    results = []
    for score,d in sorted(ranked, key=lambda pair:-pair[0]):
        if any(b["path"]==d["path"] and b["start"]<=d["end"] and d["start"]<=b["end"] for b in results):
            continue
        results.append(dict(d,score=round(score,5),overlap=len(d["terms"] & answer_terms)))
        if len(results)==2:
            break
    return results


def counter_check(index, repo, question, answer, previous):
    """Only check a named, unconditional first increment in a named exception handler."""
    text = answer.lower().replace("\x60","").replace("’","'")
    matches = {}
    for block in index:
        name = block["name"]
        if not name or not re.search(r"\b"+re.escape(name)+r"\b",question,re.I):
            continue
        for error,var,start,end in block["updates"]:
            if not re.search(r"\b"+re.escape(error)+r"\b",text,re.I):
                continue
            update = r"\bincrements? (?:the )?"+re.escape(var.lower())+r"\b"
            if not re.search(update,text):
                continue
            negative = re.search(r"\b(?:never|doesn't|does not|won't|will not) "+update,text)
            fact = [repo,block["path"],end,"increment",name]
            if negative or any(r["status"]=="contradicted" and r["fact"]==fact for r in previous):
                hit = dict(type="code",repo=repo,path=block["path"],start_line=start,end_line=end)
                status = "contradicted" if negative else "verified"
                matches[tuple(fact)] = (status,f"The {error} handler increments {var} on line {end}.",hit,fact)
    if len(matches)==1:
        return next(iter(matches.values()))
