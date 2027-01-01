"""Standalone deterministic ranking. No model, database or network access."""
import re
from pathlib import Path


def norm(s):
    return " ".join(re.findall(r"[\w+#]+",s.casefold()))


def requirements(text):
    """Read Markdown requirements, retaining wrapped lines and priority."""
    rows = []
    inside = not re.search(r"(?im)^#+\s+requirements\b",text)
    weight = 2
    continuation = False
    for line in text.splitlines():
        raw = line.strip()
        if raw.startswith("#"):
            if re.match(r"^#+\s+requirements\b",raw,re.I):
                inside=True
            elif rows and inside and len(raw)-len(raw.lstrip("#")) <= 2:
                break
            continuation=False
            raw=raw.lstrip("# ")
        if not inside:
            continue
        title=raw.strip("*: ").lower()
        if title in {"nice to have","preferred","optional","must have","required"}:
            weight=1 if title in {"nice to have","preferred","optional"} else 2
            continuation=False
        elif re.match(r"^[-*•]\s+",raw):
            rows.append([raw[1:].strip(),weight])
            continuation=True
        elif raw and continuation and line[:1].isspace():
            rows[-1][0]+=" "+raw
        else:
            continuation=False
    return rows or [[s.strip(),2] for s in re.split(r"[,;\n]",text) if s.strip()]


def backed(evidence):
    if not isinstance(evidence,list):
        return False
    def text(x):
        return isinstance(x,str) and bool(x.strip())
    def positive(x):
        return type(x) is int and x>0
    ev=[x for x in evidence if isinstance(x,dict)]
    answer=any(x.get("type")=="answer" and positive(x.get("turn")) and text(x.get("quote")) for x in ev)
    repo=any(text(x.get("repo")) and (
        (x.get("type")=="code" and text(x.get("path")) and positive(x.get("start_line"))
         and positive(x.get("end_line")) and x["end_line"]>=x["start_line"])
        or (x.get("type")=="commit" and re.fullmatch("[0-9a-f]{7,40}",str(x.get("commit",""))))
        or x.get("type")=="build") for x in ev)
    return answer and repo


def rank_reports(jd,reports):
    criteria = requirements(jd)
    if not criteria:
        raise ValueError("Supply a shared job description.")
    ids=set()
    entries=[]
    for row in reports:
        cid=row["candidate"]
        if not cid.strip() or cid in ids:
            raise ValueError("Candidate IDs must be nonempty and unique.")
        ids.add(cid)
        report=row["report"]
        verdict=report.get("verdict")
        if verdict not in ("Author","Not Author","Inconclusive") or not isinstance(report.get("job_fit"),list):
            raise ValueError("Expected a final report with verdict and job_fit.")
        if verdict!="Inconclusive" and not backed(report.get("evidence")):
            verdict="Inconclusive"
        ownership={"Author":1,"Inconclusive":0,"Not Author":-1}[verdict]
        levels={}
        for item in report["job_fit"]:
            if not isinstance(item,dict) or not isinstance(item.get("requirement"),str):
                raise ValueError("Invalid job_fit entry.")
            level=item.get("level")
            if level is not None and (type(level) is not int or not 1<=level<=4):
                raise ValueError("Invalid job-fit level.")
            key=norm(item["requirement"])
            if key in levels:
                raise ValueError("Duplicate requirement.")
            levels[key]=level if level and backed(item.get("evidence")) else None
        total=0
        details=[]
        for requirement,weight in criteria:
            key=norm(requirement)
            short=norm(requirement.split(":")[0])
            level=levels.get(key,levels.get(short))
            total+=(level or 0)*weight
            details.append(dict(requirement=requirement,weight=weight,level=level))
        maximum=4*sum(w for _,w in criteria)
        # Compare exact integer values. Unknown authorship is neutral.
        score=4*total+ownership*maximum
        known=sum(d["level"] is not None for d in details)
        reason=(f"Evidence-backed job fit {total}/{maximum} across {known}/{len(details)} requirements. "
                +{"Author":"Authorship supported.","Inconclusive":"Authorship uncertain, no penalty.",
                  "Not Author":"Report disputes authorship."}[verdict])
        entries.append(dict(candidate=cid,reason=reason,score=score,details=details))
    entries.sort(key=lambda x:(-x["score"],x["candidate"]))
    for item in entries:
        if sum(x["score"]==item["score"] for x in entries)>1:
            item["reason"]+=" Tied on evidence, ordered by ID."
    return dict(ranking=entries)


def rank(job_description,reports):
    return rank_reports(Path(job_description["path"]).read_text(encoding="utf-8-sig"),reports)
