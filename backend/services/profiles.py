import re, json
from copy import deepcopy
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit
import unicodedata
import pymupdf
from .github_service import github5, discover5, match5, fetch5, index5, link5, words5
def read_cv(filename="", pasted=""):
    if pasted.strip() and filename:
        raise ValueError("Choose a file or pasted text, not both.")
    links = []
    if pasted.strip():
        text = pasted
    else:
        if not filename:
            raise ValueError("Supply a CV file or text.")
        path = Path(filename)
        if path.suffix.lower() == ".txt":
            text = path.read_text(encoding="utf-8-sig")
        elif path.suffix.lower() == ".pdf":
            with pymupdf.open(stream=Path(path).read_bytes(),filetype="pdf") as pdf:
                if pdf.needs_pass:
                    raise ValueError("Use an unlocked copy of your CV.")
                pages = []
                for page in pdf:
                    pages.append(page.get_text("text"))
                    links.extend(a["uri"] for a in page.get_links() if a.get("uri"))
                text = "\n".join(pages)
        else:
            raise ValueError("Use PDF or UTF-8 TXT.")
    text = unicodedata.normalize("NFKC", text).replace("\u200b", "")
    if len(re.findall(r"\w", text)) < 40:
        raise ValueError("Too little readable text. Try a searchable PDF or paste text in CV_TEXT.")
    return text, links

SECTIONS = {
    "projects": "projects|personal projects|academic projects|selected projects|technical projects|key projects|project experience|projects & research",
    "skills": "skills|technical skills|technologies|technical expertise|skills & tools|core competencies|technical proficiencies|tech stack",
    "experience": "experience|work experience|professional experience|employment history|internships|internship experience|work history",
    "education": "education|academic background|educational qualifications|academics",
    "other": "certifications|certificates|achievements|interests|languages known|awards|references|summary|profile|objective|contact|publications|extracurricular activities|positions of responsibility|activities"
}

HEADINGS = {v:k for k, names in SECTIONS.items() for v in names.split("|")}

BULLET = re.compile(r"^(?:[-*•▪●◦–➢✓]\s*|\d+[.)]\s+)")

URL = re.compile(r"(?:https?://|www\.)[^\s<>|]+|(?<![\w.@/-])(?:github\.com|linkedin\.com)/[^\s<>|]+", re.I)

def cv_clean(value):
    value = URL.sub("", value)
    value = re.sub(r"\S+@\S+|(?<!\w)\+?\d(?:[ ().-]*\d){9,14}(?!\w)", "", value)
    return " ".join(value.split()).strip(" |")

def cv_sections(text):
    parts = {key: [] for key in SECTIONS}
    active = "other"
    for line in text.splitlines():
        line = " ".join(line.split())
        heading, sep, tail = line.partition(":")
        key = HEADINGS.get(heading.strip().casefold())
        if key:
            active = key
            line = tail.strip()
        line = cv_clean(line)
        if line and active != "other":
            parts[active].append(line)
    return parts

def cv_projects(lines):
    result = []
    for line in lines:
        detail = BULLET.sub("", line).strip()
        if not detail or detail.lower() in {"github", "demo", "live demo"}:
            continue
        title = re.split(r"\s+[-–—|]\s*|:\s+|\s+\(", detail, maxsplit=1)[0]
        looks_like_title = (
            len(title) <= 90 and not detail.endswith((".", ";", ","))
            and not re.match(r"(?i)^(built|used|created|designed|developed|implemented|added|wrote|tested|integrated|tools|tech stack|technologies)\b", detail)
            and (not BULLET.match(line) or re.search(r"\s+[-–—|]\s+|:\s+", detail))
        )
        if not result or looks_like_title:
            result.append({"name":title, "claims":[]})
            extra = detail[len(title):].strip(" :-–—|")
            if extra:
                result[-1]["claims"].append(extra)
        elif BULLET.match(line) or not result[-1]["claims"]:
            result[-1]["claims"].append(detail)
        else:
            result[-1]["claims"][-1] += " " + detail
    return result

def parse_cv(text, hyperlinks):
    sections = cv_sections(text)
    skills = {}
    for line in sections["skills"]:
        values = BULLET.sub("", line).split(":", 1)[-1]
        for token in re.split(r"[,;|•▪]", values):
            token = token.strip()
            if token and len(token) <= 60:
                skills.setdefault(token.casefold(), token)
    urls = {"github":[], "linkedin":[]}
    for link in hyperlinks + URL.findall(text):
        try:
            u = urlsplit(link if "://" in link else "https://" + link)
            host = (u.hostname or "").removeprefix("www.")
            if host not in {"github.com","linkedin.com","in.linkedin.com"} or u.username or not u.path.strip("/"):
                continue
            key = "github" if host == "github.com" else "linkedin"
            url = "https://" + host + u.path.rstrip(".,)/")
            if url not in urls[key]:
                urls[key].append(url)
        except ValueError:
            continue
    return dict(projects=cv_projects(sections["projects"]), skills=list(skills.values()),
                experience=sections["experience"], education=sections["education"], **urls)

SAMPLE_LI6 = """Anika Rao
Software engineer
Contact
anika@example.com
Top Skills
Python
PostgreSQL
Docker
FastAPI
Certifications
Testing REST APIs
Summary
I build small backend services and test how they handle invalid data.
Experience
Sample Grove Labs
Software Engineering Intern
June 2025 - September 2025 (4 months)
Added row-level validation for CSV imports.
Wrote pytest cases for missing values and duplicate rows.
Education
Sample Valley Institute of Technology
B.Tech in Computer Science and Engineering (2022 - 2026)
Projects
SeatFlow
Prevented duplicate seat bookings using a database constraint.
StudyLens
Compared retrieval quality for two chunk sizes."""

SAMPLE_CV6 = """TECHNICAL SKILLS
Python, SQL, FastAPI, PostgreSQL, pytest
WORK EXPERIENCE
Software Engineering Intern | Sample Grove Labs
June 2025 - August 2025
- Added CSV validation and tested duplicate rows.
PROJECTS
SeatFlow
- Built a workshop booking service.
StudyLens
- Compared retrieval results with labelled questions.
EDUCATION
Sample Valley Institute of Technology
B.Tech in Computer Science and Engineering (2022 - 2026)"""

LABELS6={
    "experience":["experience","work experience","professional experience","employment history","internships"],
    "education":["education","academic background","education and training"],
    "certifications":["certifications","licenses & certifications","licenses and certifications","certificates"],
    "skills":["top skills","skills","technical skills","skills & endorsements"],
    "projects":["projects","personal projects","selected projects"],
    "summary":["summary","about","professional summary"],
    "ignore":["contact","contact info","languages","honors & awards","publications","recommendations",
              "volunteering","volunteer experience","interests","courses","activity","organizations","patents","references"]}

HEAD6={name:k for k,values in LABELS6.items() for name in values}

def read_linkedin6(filename,pasted,layout="auto"):
    if bool(filename)==bool(pasted.strip()):
        raise ValueError("Supply one LinkedIn file or pasted text.")
    if layout not in {"auto","single","columns"}:
        raise ValueError("Unknown PDF layout.")
    if filename and Path(filename).suffix.lower()==".pdf":
        pages=[]
        with pymupdf.open(stream=Path(filename).read_bytes(),filetype="pdf") as doc:
            if doc.needs_pass:
                raise ValueError("Use an unlocked PDF.")
            for page in doc:
                rows=[]
                for b in page.get_text("dict",flags=pymupdf.TEXTFLAGS_TEXT)["blocks"]:
                    for line in b.get("lines",[]):
                        s="".join(span["text"] for span in line["spans"]).strip()
                        if s:
                            x,y,right,_=line["bbox"]
                            rows.append((y,x,right,s))
                mid=page.rect.width*.34
                left=[r for r in rows if r[1]<mid]
                right=[r for r in rows if r[1]>=mid]
                split=layout=="columns" or (layout=="auto" and len(right)>=3 and
                    any(r[3].casefold() in {"contact","top skills","certifications"} for r in left)
                    and any(r[3].casefold() in HEAD6 for r in right))
                ordered=sorted(left)+[(0,0,0,"Contact")]+sorted(right) if split else sorted(rows)
                pages.append("\n".join(r[3] for r in ordered))
                if not rows: print("No text on page",page.number+1)
        text="\n".join(pages)
    else:
        text,_=read_cv(filename,pasted)
    if len(re.findall(r"\w",text))<40 or re.fullmatch(r"https?://\S+",text.strip()):
        raise ValueError("Paste profile sections or supply a searchable PDF/TXT. A URL alone has no profile content.")
    return unicodedata.normalize("NFKC",text).replace("\u200b","")

def sections6(text):
    result={k:[] for k in LABELS6 if k!="ignore"}
    key="ignore"
    for raw in text.splitlines():
        s=" ".join(raw.split())
        if not s or re.fullmatch(r"(?:page\s*)?\d+\s*(?:of|/)\s*\d+",s,re.I): continue
        head,_,tail=s.partition(":")
        if head.strip().casefold() in HEAD6:
            key=HEAD6[head.strip().casefold()]
            s=tail.strip()
        if key=="ignore": continue
        s=cv_clean(s)
        if s and s.casefold() not in {"(linkedin)","(personal)","(company)"}:
            result[key].append(s)
    if not any(result.values()):
        raise ValueError("No English section headings found. Try pasting text under Experience, Education and Skills.")
    return result

MONTH6=r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"

DATE6=rf"(?:(?:{MONTH6})\s+)?(?:19|20)\d{{2}}"

SPAN6=re.compile(rf"\b({DATE6})\s*(?:-|–|—|to)\s*({DATE6}|present|current|now)\b",re.I)

def date6(s):
    parts=s.lower().split()
    if parts[-1] in {"current","now","present"}:return "present"
    return parts[-1]+("-"+parts[0][:3] if len(parts)>1 else "")

def jobs6(lines,order="company-first"):
    if order not in {"company-first","title-first"}: raise ValueError("Check JOB_ORDER6.")
    jobs=[]
    cursor=0
    for i,line in enumerate(lines):
        hit=SPAN6.search(line)
        if not hit: continue
        prefix=line[:hit.start()].strip(" (–—-|·")
        before=lines[cursor:i]+([prefix] if prefix else [])
        if not before: continue
        last=before[-1]
        pair=re.split(r"\s+(?:at|@|\||·)\s+",last,maxsplit=1,flags=re.I)
        if len(pair)==2:
            title,company=pair
            used=1
        elif len(before)>=2 and not before[-2].endswith("."):
            company,title=before[-2:]
            if order=="title-first": company,title=title,company
            used=2
        else:
            title,company=last,""
            used=1
        if jobs:jobs[-1]["details"].extend(before[:-used])
        jobs.append(dict(company=company,title=title,dates=[date6(hit[1]),date6(hit[2])],
                         header=before[-used:]+[line],details=[]))
        cursor=i+1
    if jobs:jobs[-1]["details"].extend(lines[cursor:])
    return jobs

def education6(lines):
    groups=[]
    pending=[]
    for line in lines:
        pending.append(line)
        if SPAN6.search(line):
            groups.append(" · ".join(pending))
            pending=[]
    if pending: groups.append(" · ".join(pending))
    return groups

def credentials6(lines):
    return [BULLET.sub("",s).strip() for s in lines if not re.match(
        r"^(?:issued\b|expires\b|credential (?:id|url)|show credential|skills:)",s,re.I)]

def key6(s):
    return " ".join(re.findall(r"[\w+#.]+",s.casefold())).strip(".")

def skills6(lines):
    seen={}
    for s in lines:
        for part in re.split(r"[,;|•·]",BULLET.sub("",s).split(":",1)[-1]):
            val=part.strip()
            if key6(val) and len(val)<=70 and not re.search(r"\d+ endorsements?",val,re.I):
                seen.setdefault(key6(val),val)
    return list(seen.values())

def compare_lists6(a,b):
    left={key6(s):s for s in a}
    right={key6(s):s for s in b}
    return {"both":[s for k,s in left.items() if k in right],
            "linkedin_only":[s for k,s in left.items() if k not in right],
            "cv_only":[s for k,s in right.items() if k not in left]}

def match_profiles6(li,cv):
    if cv is None:return None
    projects=[p["name"] for p in cv.get("projects",[]) if p.get("name")]
    found=[p for p in projects if any(key6(p)==key6(line) for line in li["projects"])]
    return dict(skills=compare_lists6(li["skills"],cv.get("skills",[])),
                matching_project_titles=found,
                cv_jobs=jobs6(cv.get("experience",[]),"title-first"))

def date_diff6(a,b):
    if a==b: return False
    if "present" in (a,b): return True
    return a[:4]!=b[:4] or (len(a)>4 and len(b)>4)

def checks6(li,match):
    if match is None: return []
    def identity(j):return key6(j["company"]),key6(j["title"])
    notes=[]
    for j in li["jobs"]:
        k=identity(j)
        if not all(k) or sum(identity(x)==k for x in li["jobs"])!=1:continue
        candidates=[x for x in match["cv_jobs"] if identity(x)==k]
        if len(candidates)!=1: continue
        other=candidates[0]
        if any(date_diff6(a,b) for a,b in zip(j["dates"],other["dates"])):
            notes.append(dict(role=j["title"],company=j["company"],linkedin=j["dates"],cv=other["dates"]))
    return notes

def unified_profile7(cv,li,notes,*,demo=False,github="",repos=None):
    GITHUB7, REPOS7, USE_SAMPLE_CODE7, demo_mode = github, repos or {}, demo, demo
    cv=cv or {}
    skills={}
    projects={}
    for origin,data in (("CV",cv),("LinkedIn",li)):
        for s in data.get("skills",[]):
            record=skills.setdefault(key6(s),dict(name=s,sources=[]))
            if origin not in record["sources"]:record["sources"].append(origin)
    def project(name):
        return projects.setdefault(key6(name),dict(name=name,claims={},code=[]))
    for p in cv.get("projects",[]):
        project(p["name"])["claims"].setdefault("CV",[]).extend(p["claims"])
    for p in cv_projects(li.get("projects",[])):
        project(p["name"])["claims"].setdefault("LinkedIn",[]).extend(p["claims"])
    if USE_SAMPLE_CODE7:
        code=("def reserve(cursor, workshop, seat):\n"
              "    cursor.execute('INSERT INTO bookings(workshop_id, seat_id) VALUES (?, ?) '\n"
              "                   'ON CONFLICT(workshop_id, seat_id) DO NOTHING', (workshop, seat))\n"
              "    return cursor.rowcount == 1")
        project("SeatFlow")["code"]=[dict(fn="reserve",path="demo_booking.py",url="fixture#L1-L4",
                                            code=code,start=1,end=4,origin="Illustrative snippet")]
    if GITHUB7 or REPOS7:
        if demo_mode: raise ValueError("Use personal mode for GitHub. Avoid linking real repos to a fictional CV.")
        names={p["name"] for p in projects.values()}
        if set(REPOS7)-names:raise ValueError(f"Check project titles against {sorted(names)}")
        targets=[github5(GITHUB7)] if GITHUB7 else []
        for value in REPOS7.values():
            if "/" not in github5("https://github.com/"+value):raise ValueError("Supply owner/repository.")
        targets.extend(REPOS7.values())
        repos=discover5(list(dict.fromkeys(targets)))
        matches=match5({"projects":list(projects.values())},repos,REPOS7)
        for name,repo in list(matches.items())[:3]:
            p=project(name)
            claims=[s for group in p["claims"].values() for s in group]
            items=index5(fetch5(repo,claims))
            linked=link5(claims,items)
            p["code"]=[dict(x,origin="GitHub") for x in (linked or items)[:2]]

    jobs=[]
    for origin,entries,raw in [("LinkedIn",li.get("jobs",[]),li.get("experience",[])),
                               ("CV",jobs6(cv.get("experience",[]),"title-first"),cv.get("experience",[]))]:
        if not entries and raw:entries=[dict(title="Work experience",company="",details=raw)]
        for j in entries:
            same=next((x for x in jobs if x["company"] and key6(x["company"])==key6(j["company"])
                       and key6(x["title"])==key6(j["title"]) and origin not in x["sources"]),None)
            if same is None:
                same=dict(title=j["title"],company=j["company"],sources={})
                jobs.append(same)
            same["sources"][origin]=deepcopy(j)
    return dict(skills=list(skills.values()),projects=list(projects.values()),jobs=jobs,
                education=li.get("education",[])+cv.get("education",[]),
                certifications=li.get("certifications",[]),clarifications=deepcopy(notes))

EXTRA_SKILLS7=[]   # Add specialist names outside the vocabulary.

def requirements7(profile,text):
    vocab=["Python","JavaScript","TypeScript","Java","C++","C#","C","SQL","PostgreSQL","MySQL","Docker",
           "React","Node.js","Django","Flask","FastAPI","REST API","pytest","Git","AWS","Linux",
           "Kubernetes","Redis","MongoDB","Pandas","PyTorch","Machine learning"]+EXTRA_SKILLS7
    known={key6(s["name"]):s["name"] for s in profile["skills"]}
    names={key6(s):s for s in vocab+list(known.values()) if s.strip()}
    matches=[]
    for k,s in names.items():
        if re.search(r"(?<![\w+#])"+re.escape(s)+r"s?(?![\w+#])",text,re.I):
            matches.append(s)
    return dict(terms=matches,listed=[s for s in matches if key6(s) in known],
                unlisted=[s for s in matches if key6(s) not in known])

def level7(p,choice):
    if choice!="auto":
        if choice not in {"foundation","implementation","trade-off"}:raise ValueError("Check LEVEL7")
        return choice
    titles=" ".join(j["title"] for j in p["jobs"])
    if re.search(r"\b(senior|lead|staff|principal)\b",titles,re.I):return "trade-off"
    if p["jobs"] and all(re.search(r"\b(intern|trainee|apprentice)\b",j["title"],re.I) for j in p["jobs"]):
        return "foundation"
    return "implementation"

def plan_topics7(p,fit,dates=True):
    groups={}
    def add(kind,name,context,sources,code=None):
        groups.setdefault(kind,[]).append(dict(kind=kind,name=name,context=context,sources=sources,code=code))
    if dates:
        for n in p["clarifications"]: add("clarification",n["company"],n,["CV","LinkedIn"])
    for job in p["jobs"]:
        details=[x for v in job["sources"].values() for x in v["details"]]
        add("experience",job["company"] or "your last role",[job["title"]]+details[:5],list(job["sources"]))
    for proj in p["projects"]:
        details=[x for vals in proj["claims"].values() for x in vals]
        add("project",proj["name"],details[:6],list(proj["claims"]))
        for x in proj["code"][:1]:
            add("code",x["fn"],[proj["name"],x["path"]],[x["origin"]],x)
    for skill in p["skills"]:
        add("skill",skill["name"],[skill["name"]],skill["sources"])
    for s in fit["unlisted"]:add("scenario",s,[s],["Job description"])
    for c in p["certifications"][:2]:add("learning",c,[c],["LinkedIn"])
    out=groups.pop("clarification",[])
    def rank(t):
        words=words5(t["name"]+" "+" ".join(t["context"]))
        return -sum(bool(words & words5(s)) or key6(t["name"])==key6(s) for s in fit["terms"])
    for group in groups.values():group.sort(key=rank)
    while any(groups.values()):
        for group in groups.values():
            if group:out.append(group.pop(0))
    for i,t in enumerate(out):t["id"]=i+1
    return out
