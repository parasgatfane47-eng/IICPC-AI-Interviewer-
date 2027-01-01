from tempfile import TemporaryDirectory
from pathlib import Path
from fastapi import APIRouter, File, Form, UploadFile, HTTPException
from pydantic import UUID4
from backend.config import MAX_BYTES
from backend.schemas.models import ProfileInput,Github
from backend.services import profiles as p
from backend.services.store import get,put,profiles,guard

router=APIRouter(prefix="/profile",tags=["Profiles"])
DEMO_JD="Junior backend developer\n## Requirements\nMust have:\n- Python\n- FastAPI\n- PostgreSQL\n- REST API\nNice to have:\n- Docker\n- pytest"

def build(cv,li,jd,demo=False,github="",repos=None):
    if not cv and not li:raise HTTPException(422,"Provide a CV or LinkedIn profile.")
    sections=p.sections6(li) if li else {}
    fields={k:sections.get(k,[]) for k in ("projects","summary","experience")}
    fields.update(jobs=p.jobs6(fields["experience"]),skills=p.skills6(sections.get("skills",[])),
                  education=p.education6(sections.get("education",[])),
                  certifications=p.credentials6(sections.get("certifications",[])))
    checks=p.checks6(fields,p.match_profiles6(fields,cv))
    merged=p.unified_profile7(cv,fields,checks,demo=demo,github=github,repos=repos)
    return dict(cv=cv,li=li,jd=jd,demo=demo,merged=merged,fit=p.requirements7(merged,jd))

def demo_profile():
    return build(p.parse_cv(p.SAMPLE_CV6,[]),p.SAMPLE_LI6,DEMO_JD,True)

def store_profile(record):
    return dict(profile_id=put(profiles,record),profile=record["merged"],fit=record["fit"])

@router.post("/text")
def from_text(body:ProfileInput):
    cv=p.parse_cv(body.cv,[]) if body.cv else None
    return store_profile(build(cv,body.linkedin,body.job_description))

@router.post("/upload")
def upload(cv:UploadFile|None=File(None),linkedin:UploadFile|None=File(None),
           job_description:str=Form("",max_length=30000)):
    """Send searchable PDF or UTF-8 TXT files with a 5 MiB limit per file."""
    with TemporaryDirectory() as folder:
        def read(file,name):
            ext=Path(file.filename or "").suffix.lower()
            if ext not in {".pdf",".txt"}:raise HTTPException(415,"Use PDF or TXT.")
            data=file.file.read(MAX_BYTES+1)
            if len(data)>MAX_BYTES:raise HTTPException(413,"File exceeds 5 MiB.")
            path=Path(folder)/(name+ext)
            path.write_bytes(data)
            try:
                if name=="cv":return p.parse_cv(*p.read_cv(path,""))
                return p.read_linkedin6(path,"")
            except (ValueError,RuntimeError,OSError,p.pymupdf.FileDataError) as exc:
                raise HTTPException(422,"Unreadable file. Use a searchable unlocked PDF or UTF-8 TXT.") from exc
        return store_profile(build(read(cv,"cv") if cv else None,
                                   read(linkedin,"linkedin") if linkedin else "",job_description))

@router.post("/github")
def github(body:Github):
    """Create an enriched copy. Start the interview with the NEW profile_id."""
    old=get(profiles,body.profile_id)
    if not body.url and not body.projects:raise HTTPException(422,"Supply a public URL or project mapping.")
    try:
        return store_profile(build(old["cv"],old["li"],old["jd"],github=body.url,repos=body.projects))
    except RuntimeError as exc:raise HTTPException(502,str(exc)) from exc

@router.delete("/{profile_id}")
def remove(profile_id:UUID4):
    with guard:
        get(profiles,profile_id)
        del profiles[profile_id]
    return {"deleted":True}
