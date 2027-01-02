"""Cross-check narrow, observable facts. Never infer personal authorship from a keyword."""
import re
from .retrieval125 import retrieve, TEST
from .concepts import manipulation

TECH = re.compile(r"\b(redis|jwt|docker|kubernetes|mongodb|sqlite|postgresql|mysql|react|flask|fastapi|django|kafka)\b",re.I)
TECH_ALIASES = {"sqlite":"sqlite3?", "docker":"docker(?:file)?", "postgresql":"postgres(?:ql)?|psycopg2?",
                "kubernetes":"kubernetes|k8s", "jwt":"jwt|jsonwebtoken|pyjwt", "mongodb":"mongodb|pymongo"}
RUN_COUNT = re.compile(r"^(?:Ran\s+(\d+)\s+tests?\b|# tests\s+(\d+)\s*$)", re.I)
CLAIM_COUNT = re.compile(r"\b(\d+)\s+(?:(?:unit|unittest|api|and)\s+)*tests?\b", re.I)


def cite(repo, b):
    return dict(type="code",repo=repo,path=b["path"],start_line=b["start"],end_line=b["end"])


def check_project(project, index, paths, logs):
    repo = project["repo"]
    markers = " ".join(paths) + "\n" + "\n".join(b["text"] for b in index)
    totals = {}
    for line in logs:
        line=line.strip()
        if manipulation(line):
            continue
        match=RUN_COUNT.search(line)
        if match:
            totals[int(match[1] or match[2])]=line
        if project["build_status"]=="failure" and re.search(r"fatal error:|error:|FAILED \(",line,re.I):
            if not project.get("build_issue"):
                project["build_issue"]=line[:150]
                project["statements"].append(dict(text="Build diagnostic: "+line[:150],
                    evidence=[dict(type="build",repo=repo,quote=line[:150])]))
    for claim in project["claims"]:
        text=claim["claim"]
        if manipulation(text):
            claim["review"]="Grading directive excluded."
            continue
        missing=[]
        for tech in sorted(set(TECH.findall(text.lower()))):
            if not re.search(r"\b(?:"+TECH_ALIASES.get(tech,tech)+r")\b",markers,re.I):
                missing.append(tech)
        count=CLAIM_COUNT.search(text)
        hits=retrieve(index,"",text,"testing" if count else "program")
        if count and "unittest" in text.lower():
            framework=next((b for b in index if TEST.search(b["path"]) and
                            re.search(r"(?m)^(?:import unittest\b|from unittest\b)",b["text"])),None)
            if framework:
                hits=[framework]+hits[:1]
        claim["review"]="Related implementation only. Contribution and full scope need confirmation." if hits else "No specific implementation match."
        if hits:
            claim["evidence"].append(cite(repo,hits[0]))
        if count and len(totals)==1:
            observed,line=next(iter(totals.items()))
            log_ev=dict(type="build",repo=repo,quote=line)
            claim["evidence"].append(log_ev)
            claim["review"]=f"Claim mentions {count[1]} tests. The supplied run reports {observed}. Scope and authorship are separate."
            if int(count[1])==observed and hits and re.fullmatch(
                    r"\d+\s+(?:unit )?tests?(?: written with unittest)?[.]?",text,re.I):
                if "unittest" not in text.lower() or re.search(r"\bimport unittest\b|\bfrom unittest\b",markers):
                    claim["status"]="verified"
            project["statements"].append(dict(text=f"Supplied run reports {observed} tests.",
                evidence=[log_ev]+[cite(repo,b) for b in hits[:1]]))
        if missing:
            claim["missing_markers"]=missing
            claim["review"]="No matching identifier in sampled code or paths for "+", ".join(missing)+". Ask for the implementation."
    related=next((ev for c in project["claims"] for ev in c["evidence"] if ev["type"]=="code"),None)
    if related:
        project["statements"].append(dict(text=f"Inspect {related['path']} at lines {related['start_line']}–{related['end_line']} for the related operation.",
                                         evidence=[related]))
    project["source_files"]=len({b["path"] for b in index if not TEST.search(b["path"])})


def heuristics(projects, rows, criteria):
    def entry(name,value,threshold,verdict,source):
        return dict(name=name,raw_value=value,threshold=threshold,verdict=verdict,source=source)
    result=[]
    for p in projects:
        result.append(entry("Job overlap · "+p["name"],p["priority"],
                     "Each shared requirement adds 2 for must-have or 1 for preferred. Sort descending.",
                     p["relevance"],"Job priority categories. Required skills get twice the planning weight."))
    result.append(entry("Ownership",sum(bool(r["matched"] and r["topic"]=="git") for r in rows),
        "One personal revision linked to resume contact and a separate level 2+ mechanism attributed to that revision, per project.",
        "All projects must agree for a decisive overall verdict.",
        "Require independent corroboration to avoid inferring authorship from a commit message."))
    result.append(entry("Contribution denial",sum(bool(r.get("confirmed")) for r in rows),
        "Two explicit whole-project denials including a scope confirmation, with related code and no conflicting claim.",
        "Apply per project. Mixed verdicts stay inconclusive.",
        "A second answer distinguishes a denied task from a denial of all work. Code identifies scope only."))
    result.append(entry("Index scope",sum(p["source_files"] for p in projects),
        "First 200 commits and up to 10000 source lines per project. Index files up to 300000 characters. Return checks up to 250000.",
        "Limited sample. Missing markers are not disproof.","Bound preparation time and memory on large projects."))
    result.append(entry("Semantic review limits",sum(r["review_label"]=="unreviewed" for r in rows),
        "One leading excerpt up to 1050 characters, question plus reply up to 1500. Model timeout 14 seconds.",
        "Unreviewed answers get no depth credit.","Leave reply time inside the 20-second method budget."))
    result.append(entry("Ranking weights",sum(w for _,w in criteria),
        "Score = 4 times weighted fit plus signed ownership times maximum fit. Unknown authorship contributes zero.",
        "Tie by candidate ID.","One ownership step equals a quarter of the full fit range, preserving fit as primary."))
    for n,r in enumerate(rows,1):
        if r.get("retrieval"):
            stats=r["retrieval"]
            result.append(entry(f"Q{n} excerpt selection",str(stats),
                "2 shared terms, or named function/path with overlap, or exact dotted anchor. Sum 1+ln((N+1)/(df+1)), question-only ×0.15, path +12, name +10, dotted match or test boundary +8. Divide by 1+characters/2100 (twice the model excerpt budget).",
                "Highest score for review only.", "Prefer explicit source identifiers over common words. Windows of 26 lines, stride 18 for overlap."))
        result.append(entry(f"Q{n} depth",r.get("review_label") or r["status"],
            "1 describe, 2 mechanism, 3 benefit and cost, 4 adaptation plus check. No support means no level.",
            str(r["level"] or "Insufficient evidence"),"Problem statement skill scale, evaluated on the strongest supported reply per topic."))
    return result
