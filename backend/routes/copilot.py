"""A human can accept, edit, or replace each suggestion. Candidate speech is data."""
from copy import deepcopy
from fastapi import APIRouter, HTTPException
from pydantic import Field, UUID4
from backend.schemas.models import Start, Body, Answer
from backend.services.store import session, commit
from backend.services.interview_engine import next7, submit7, assessment7
from backend.routes.interview import view, create_interview
from ranking import rank_reports

router = APIRouter(tags=["Day 9"])


class Record(Answer):
    question: str = Field(min_length=1, max_length=800, pattern=r"^[^\r\n]+$")
    answer: str = Field(max_length=3000)
    context: str = Field(default="current", pattern="^(current|custom)$")


class Entry(Body):
    candidate: str = Field(min_length=1, max_length=150)
    report: dict


class Ranking(Body):
    job_description: str = Field(min_length=1,max_length=30000)
    reports: list[Entry] = Field(min_length=1,max_length=500)


def require_mode(s):
    if not s.get("copilot"):
        raise HTTPException(409, "Start with /copilot/start.")


def live_notes(s):
    a=assessment7(s)
    resolved={(x["turn"],x["claim"]):x["corrected_at"] for x in a["conflicts"] if x["corrected_at"]}
    notes=dict(verified=[],contradicted=[],unclear=[],corrected=[],concepts=[],alerts=[],clarity=[])
    for r in s["rows"]:
        base=dict(turn=r["turn"],question=r["question"],topic=r["topic"],label=r["label"])
        notes["clarity"].append(dict(base,text=r["label"],quote=r["answer"]))
        if r.get("intent")=="grading_request":
            notes["alerts"].append(dict(base,text="Possible grading request, no credit",quote=r["answer"]))
        elif r.get("technical"):
            notes["concepts"].append(dict(base,text=r["technical"],quote=r["tip"]))
        if not r["checks"] and r["kind"]=="code":
            notes["unclear"].append(dict(base,text="No source verification",quote=r["answer"]))
        for c in r["checks"]:
            fixed=resolved.get((r["turn"],c["text"]))
            group="corrected" if fixed else "contradicted" if c["status"]=="Possible conflict" else (
                "verified" if c["status"]=="Possible support" and c["route"]=="static SQL" else "unclear")
            notes[group].append(dict(base,text=c["status"],quote=c["text"],source=c.get("url"),
                                     reason=c.get("reason",c["route"]),corrected_at=fixed))
    for issue in a["concept_history"]:
        corrected=issue["corrected_at"]
        notes["corrected" if corrected else "contradicted"].append(dict(
            turn=issue["turn"],text=issue["fact"]+(f" corrected in Q{corrected}" if corrected else " needs review"),
            quote=issue.get("excerpt",""),corrected_at=corrected))
    return notes


def screen(key,s):
    require_mode(s)
    result=view(key,s)
    q=result["question"]
    if q:
        subject=q["subject"]
        reason={"code":"Trace the answer against the displayed source",
                "clarification":"Clarify different dates without scoring this reply",
                "scenario":"Probe a job requirement with a hypothetical",
                "skill":"Elicit a concrete use of the skill",
                "experience":"Ask for the candidate's own action and outcome",
                "project":"Probe a project decision and its consequences",
                "learning":"Connect learning to an applied example"}.get(q["kind"],"Explore the last answer")
        if q["depth"]:
            reason="Clarify a missing detail or check a disputed claim from the previous answer"
        q["reason"]=f"{reason} ({subject})."
    from ranking import requirements
    result["notes"]=live_notes(s)
    result["requirements"]=[k for k,w in requirements(s.get("job",""))]
    result["ratings"]=s.get("ratings",{})
    result["brief"]=[dict(subject=t["name"],kind=t["kind"],sources=t["sources"]) for t in s["plan"]]
    return result


@router.post("/copilot/start")
def start(body:Start):
    result=create_interview(body,True)
    return screen(result["session_id"],session(result["session_id"])["state"])


@router.get("/copilot/state")
def current(session_id:UUID4):
    record=session(session_id)
    with record["lock"]:
        return screen(session_id,record["state"])


@router.post("/copilot/record")
def record_answer(body:Record):
    record=session(body.session_id)
    with record["lock"]:
        s=deepcopy(record["state"])
        require_mode(s)
        if s["ended"] or s["revision"]!=body.revision:
            raise HTTPException(409,"Closed session or stale revision. Refresh /copilot/state.")
        p=s["pending"]
        suggestion=p["question"]
        if body.context=="custom":
            # Retire an overridden follow-up. Preserve unanswered main topics once.
            if p["depth"]>0:
                s["idx"]+=1
            ident=max(t["id"] for t in s["plan"])+1
            s["plan"].insert(s["idx"],dict(id=ident,kind="custom",name=f"Interviewer Q{len(s['rows'])+1}",
                context=[body.question],sources=["Human interviewer"],code=None))
            p.update(id=ident,depth=0)
        p.update(question=body.question,original=body.question,suggested=suggestion)
        submit7(s,body.answer)
        r=s["rows"][-1]
        next7(s)
        s["revision"]+=1
        commit(body.session_id,record,s)
        result=screen(body.session_id,s)
        follow=s["pending"]
        result["feedback"]=dict(assessment=r["tip"],label=r["label"],actual_question=r["question"],
            technical=r.get("technical","unverified"),concepts=r.get("concepts",[]),intent=r["intent"],
            evidence=r["checks"],follow_up=follow["question"] if follow and follow["id"]==r["id"] else None)
        return result


@router.post("/ranking")
def ranking(body:Ranking):
    """Compare finalized reports for one shared job. No file paths accepted."""
    return rank_reports(body.job_description,[r.model_dump() for r in body.reports])

def source_name(code):
    url=code.get("url","")
    if url.startswith("https://github.com/"):
        return url.split("/blob/")[0].removeprefix("https://github.com/")
    return code.get("repo") or code["origin"]


def export_report(s):
    """Conservative job-fit export. Never use clarity, profile claims or length for rank."""
    from ranking import requirements,norm
    if not s["ended"]:
        raise HTTPException(409,"End the interview before exporting a ranking report.")
    topics={t["id"]:t for t in s["plan"]}
    review=assessment7(s)["review_turns"]
    fit=[]
    for req,_ in requirements(s.get("job","")):
        if req in s.get("ratings",{}):
            fit.append(s["ratings"][req])
            continue
        evidence=[]
        key=norm(req.split(":")[0])
        for r in s["rows"]:
            if r["turn"] in review or r["label"] not in {"partial","clear"}:
                continue
            code=topics[r["id"]].get("code")
            if not code or not key:
                continue
            for claim in r["checks"]:
                if claim["status"]!="Possible support" or claim["route"]!="static SQL":
                    continue
                both=norm(claim["text"]+" "+claim["quote"])
                if not ((" "+key+" ") in (" "+both+" ") or
                        (key in {"sql","experience with storing data"} and "insert" in both)):
                    continue
                evidence=[dict(type="answer",turn=r["turn"],quote=claim["text"]),
                          dict(type="code",repo=source_name(code),path=code["path"],
                               start_line=claim["line"],end_line=claim["last"])]
                break
            if evidence:
                break
        fit.append(dict(requirement=req,level=1 if evidence else None,evidence=evidence))
    return dict(verdict="Inconclusive",evidence=[],job_fit=fit,
                summary="Ratings are provisional or marked interviewer-reviewed. Ownership and other skills require review.",
                projects=[dict(name=t["name"],repo=None,verdict="Inconclusive",evidence=[])
                          for t in s["plan"] if t["kind"]=="project"],
                skills={k:dict(level=None,evidence=[]) for k in ("ownership","understanding","design_reasoning")},
                heuristics=[dict(name="Local provisional level",raw_value="static source and matching requirement",
                              threshold="description only",verdict="level 1 or unknown",source="Day 9 conservative rule")])


@router.get("/ranking/report")
def export(session_id:UUID4):
    s=session(session_id)["state"]
    return dict(job_description=s.get("job",""),report=export_report(s),fixture=s["mode"]=="Demo")


class LocalGroup(Body):
    sessions:dict[str,UUID4]=Field(min_length=2,max_length=100)


@router.post("/ranking/sessions")
def rank_sessions(body:LocalGroup):
    if len(set(body.sessions.values()))!=len(body.sessions):
        raise ValueError("Use different sessions.")
    reports=[]
    jobs=set()
    modes=set()
    for candidate,key in body.sessions.items():
        data=export(key)
        jobs.add(data["job_description"].strip())
        modes.add(data["fixture"])
        reports.append(dict(candidate=candidate,report=data["report"]))
    if len(jobs)!=1 or len(modes)!=1:
        raise ValueError("Compare one shared job and do not mix fictional and personal sessions.")
    return dict(**rank_reports(jobs.pop(),reports),fixture=modes.pop())

class Rating(Body):
    session_id:UUID4
    revision:int=Field(ge=0)
    requirement:str=Field(min_length=1,max_length=1000)
    level:int|None=Field(default=None,strict=True,ge=1,le=4)
    turn:int=Field(ge=1,le=10)
    topic_id:int=Field(ge=1)
    quote:str=Field(min_length=1,max_length=1000)
    start_line:int=Field(ge=1)
    end_line:int=Field(ge=1)
    rationale:str=Field(min_length=1,max_length=600)


@router.post("/copilot/rate")
def rate(body:Rating):
    """Interviewer assessment. Link an actual answer to a displayed source excerpt."""
    from ranking import requirements
    rec=session(body.session_id)
    with rec["lock"]:
        s=deepcopy(rec["state"])
        require_mode(s)
        if s["revision"]!=body.revision:
            raise HTTPException(409,"Refresh the session first.")
        if not s["ended"]:
            raise ValueError("Finish the interview before rating.")
        if body.requirement not in [r for r,w in requirements(s["job"])]:
            raise ValueError("Choose an exact job requirement.")
        r=next((r for r in s["rows"] if r["turn"]==body.turn),None)
        if not r or body.quote not in r["answer"] or r["intent"]!="substantive" or r["kind"]=="clarification":
            raise ValueError("Choose a literal quote from a substantive answer.")
        code=next((t["code"] for t in s["plan"] if t["id"]==body.topic_id),None)
        if not code or not code["start"]<=body.start_line<=body.end_line<=code["end"]:
            raise ValueError("Use a source range inside the selected excerpt.")
        if body.turn in assessment7(s)["review_turns"]:
            raise ValueError("The selected answer has unresolved evidence.")
        reviews=s.setdefault("ratings",{})
        reviews[body.requirement]=dict(requirement=body.requirement,level=body.level,
            rationale=body.rationale,reviewer="interviewer",
            evidence=[dict(type="answer",turn=body.turn,quote=body.quote),
                      dict(type="code",repo=source_name(code),path=code["path"],
                           start_line=body.start_line,end_line=body.end_line)])
        s["revision"]+=1
        commit(body.session_id,rec,s)
        return dict(revision=s["revision"],rating=reviews[body.requirement])
