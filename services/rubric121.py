"""Provisional indicators for already source-linked descriptions."""
import re

def depth(answer, matched):
    if not matched:
        return None
    def has(pattern):
        return bool(re.search(r"\b(?:"+pattern+r")\b", answer, re.I))
    mechanism = has(r"using|by|via|when|if|calls?|keyed|with|on (?:an?|the)|through|equals?|after|before|from|for") and has(
        r"returns?|fails?|raises?|checks?|rejects?|stores?|adds?|lookup|improves?|reduces?|keeps?|simplifies?|grouped|prevents?|writes?|appends?|gets?|expects?|avoids?|slices?|retrieves?|caps?|skips?")
    trade = has(r"but|however|at the cost of|instead of|rather than") and has(
        r"improves?|simplifies?|avoids?|reduces?|faster|cheaper|keeps?|saves?|easier") and has(
        r"costs?|loses?|slower|latency|memory|repeats?|volatile|overhead|requires?|extra|more|rewrite")
    if not mechanism:
        return 1
    if not trade:
        return 2
    if has(r"if|under|at scale|tenfold") and has(r"i would|we would|i'd") and has(
            r"benchmark|measure|verify|compare|test"):
        return 4
    return 3

def identity_matches(resume, email):
    address=email.strip().casefold()
    if not re.fullmatch(r"[\w.+-]+@[\w.-]+",address):
        return False
    if address in re.findall(r"[\w.+-]+@[\w.-]+",resume.casefold()):
        return True
    handle,domain=address.split("@")
    if not domain.startswith("users."):
        return False
    return bool(re.search(r"https?://"+re.escape(domain[6:])+"/"+re.escape(handle)+r"(?=[/\s|]|$)",resume,re.I))

def ownership(rows, authors, last_change):
    """Require two distinct replies and one common revision. Never infer denial from missing history."""
    for revision in rows:
        if not revision["matched"] or revision["topic"]!="git":
            continue
        commit=revision["evidence"][1]["commit"]
        if re.search(r"\b(?:not|never|didn't|didn’t|mistake|retract|incorrect)\b",revision["answer"],re.I):
            continue
        if commit not in authors or not re.search(r"\bI (?:added|wrote|implemented|changed|fixed|built)\b",revision["answer"],re.I):
            continue
        for row in rows:
            if row["topic"]!="program" or (row["level"] or 0)<2:
                continue
            code=row["evidence"][1]
            if last_change(code)==commit:
                return revision["evidence"]+row["evidence"]
    return []

def best(rows):
    row=max(rows,key=lambda r:r["level"] or 0,default=None)
    return dict(level=row["level"],evidence=row["evidence"]) if row and row["level"] else dict(level=None,evidence=[])
