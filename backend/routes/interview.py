from copy import deepcopy
from threading import Lock
from fastapi import APIRouter,HTTPException
from pydantic import UUID4
from backend.config import MODE
from backend.services.store import get,put,sessions,profiles,guard,session,commit,delete_session
from backend.services.interview_engine import new7,next7,submit7,assessment7
from backend.services.profiles import plan_topics7,level7
from backend.schemas.models import Start,Session,Answer
from .profile import demo_profile

router=APIRouter(prefix="/interview",tags=["Interviews"])

def view(key,state,message=""):
    pending=state["pending"]
    prompt=None
    if pending:
        topic=state["plan"][state["idx"]]
        prompt={**pending,"kind":topic["kind"],"subject":topic["name"],
                "sources":topic["sources"],"code":topic["code"]}
    return dict(session_id=key,revision=state["revision"],model_mode=MODE,
                question=prompt,completed=bool(state["ended"]),ended_by=state["ended"],
                answered=len(state["rows"]),confirm_exit=state["confirm"],message=message)

@router.post("/start")
def start(body:Start):
    """Send {} to use the fictional candidate."""
    return create_interview(body,False)

def create_interview(body,copilot):
    record=get(profiles,body.profile_id) if body.profile_id else demo_profile()
    p=record["merged"]
    plan=plan_topics7(p,record["fit"],body.clarify_dates)
    if not any(t["kind"]!="clarification" for t in plan):
        raise HTTPException(422,"No topics. Check Skills, Projects or Experience headings.")
    state=new7(plan,body.limit,level7(p,body.level),record["demo"],record["fit"])
    state["job"]=record["jd"]
    state["copilot"]=copilot
    state["revision"]=0
    next7(state)
    state["persist"]=body.persist
    record=dict(state=state,lock=Lock())
    with guard:
        key=put(sessions,record)
        try:
            commit(key,record,state)
        except Exception:
            sessions.pop(key,None)
            raise
    return view(key,state)

@router.get("/question")
def question(session_id:UUID4):
    record=session(session_id)
    with record["lock"]:
        state=record["state"]
    return view(session_id,state,"End interview? Enter yes or no." if state["confirm"] else "")

@router.post("/answer")
def answer(body:Answer):
    record=session(body.session_id)
    with record["lock"]:
        s=deepcopy(record["state"])
        if s.get("copilot"):raise HTTPException(409,"Use /copilot/record.")
        if s["ended"] or body.revision!=s["revision"]:
            raise HTTPException(409,"Closed session or stale revision. Refresh /interview/question.")
        # Commit only when both grading and next-question generation succeed.
        message=submit7(s,body.answer)
        next7(s)
        s["revision"]+=1
        commit(body.session_id,record,s)
        return view(body.session_id,s,message)

@router.post("/end")
def end(body:Session):
    record=session(body.session_id)
    with record["lock"]:
        s=record["state"]
        if not s["ended"]:
            s=dict(s,ended="candidate",pending=None,confirm=False,revision=s["revision"]+1)
            commit(body.session_id,record,s)
        return view(body.session_id,s)

@router.get("/report")
def report(session_id:UUID4):
    s=session(session_id)["state"]
    a=assessment7(s)
    return dict(session_id=session_id,evaluator_version="0.11.3",model_mode=MODE,candidate_mode=s["mode"],ended_by=s["ended"],
                provisional=not bool(s["ended"]),assessment=a,fit=s["fit"],controls=s["controls"],
                replies=s["rows"],sources=s["plan"],
                note="Demo uses answer length only." if MODE=="demo" else "Practice feedback. Code checks are provisional. Review the cited source and assumptions.")

@router.delete("/{session_id}")
def remove(session_id:UUID4):
    delete_session(session_id)
    return {"deleted":True}
