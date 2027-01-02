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

def disclaims_work(answer, project):
    """Only whole statements about the entire project. Never classify a denied subtask."""
    text = " ".join(answer.casefold().replace("’", "'").split()).strip(" .!")
    target = r"(?:this project|the project|" + re.escape(project.casefold()) + ")"
    return bool(re.fullmatch(
        r"(?:i confirm(?: that)? )?i (?:"
        r"(?:did not|didn't) (?:contribute (?:anything )?to|work on|implement any part of|write any code for) "
        + target + r"|made no contributions? to " + target +
        r"|had no (?:role|involvement|part) in " + target + r")", text))


def contribution(rows, project, authors, last_change):
    positive = ownership(rows, authors, last_change)
    denials = [r for r in rows if r.get("disclaimer")]
    if not denials:
        if positive:
            return "Author", positive, "A personal revision and a separate explanation link to the same code."
        return "Inconclusive", [], "Missing a linked personal revision and separate code explanation."
    first = denials[0]
    i = rows.index(first)
    prior_claim = any(re.search(
        r"\b(?:I|we) (?:added|wrote|implemented|changed|fixed|built|contributed|worked|tested|reviewed|"
        r"designed|maintained|helped|documented|developed|created|authored|debugged|deployed)\b",
        r["answer"], re.I) for r in rows[:i])
    if (positive or prior_claim or len(denials) != 2 or i + 1 >= len(rows) or rows[i+1] is not denials[1]
            or not denials[1].get("confirmed") or len(rows) != i + 2):
        return "Inconclusive", [], "Contribution needs clarification or the statements changed."
    code = next((e for e in first["evidence"] if e["type"] == "code"), None)
    if not code or code["repo"] != project["repo"]:
        return "Inconclusive", [], "No related source excerpt for the project."
    return ("Not Author", [first["evidence"][0], denials[1]["evidence"][0], code],
            "Candidate twice explicitly denied any contribution. Code identifies the scope only.")


def ownership(rows, authors, last_change):
    """Require two distinct replies and one common revision. Never infer denial from missing history."""
    if any(re.search(r"\b(?:i retract|i take back|not my (?:code|change|commit)|"
                     r"i (?:did not|didn't|didn’t) (?:write|author|make|implement|add))\b",
                     row["answer"], re.I) for row in rows):
        return []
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
