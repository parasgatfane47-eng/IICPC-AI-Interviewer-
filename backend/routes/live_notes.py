"""Run the Jotter replay locally through the starter kit."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

router = APIRouter(prefix="/live-notes", tags=["Competition demo"])
BASE = Path(__file__).resolve().parents[1]
QUESTIONS = [
    "In Jotter API, what expression does get directly return?",
    None,
    "What design trade-off did you make in Jotter API?",
    "Which operation did you implement in Jotter API?",
]


class Replay(BaseModel):
    answers: list[str] = Field(min_length=4, max_length=4)


@router.post("/replay")
def replay(body: Replay):
    if any(not text.strip() or len(text) > 2000 for text in body.answers):
        raise HTTPException(422, "Provide four answers of 1 to 2,000 characters each.")
    configured = os.getenv("STARTER_KIT_DIR")
    kit = Path(configured).resolve() if configured else next(BASE.parent.parent.glob("Asys*/**/starter-kit"), None)
    if not kit or not (kit / "candidates/candidate_04").is_dir():
        raise HTTPException(503, "Set STARTER_KIT_DIR to the original starter-kit folder and restart FastAPI.")
    turns = [dict(question=q, answer=a.strip()) for q, a in zip(QUESTIONS, body.answers)]
    reports = BASE / "reports"
    reports.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=reports) as work:
        target = Path(work) / "run"
        script = Path(work) / "script.json"
        script.write_text(json.dumps(dict(notes_after_each_turn=True, turns=turns)), encoding="utf8")
        cmd = [sys.executable, "-X", "utf8", "-m", "harness", "run",
               "--cmd", f'"{Path(sys.executable).as_posix()}" -B -u "{(BASE.parent / "copilot.py").as_posix()}" --engine rules',
               "--candidate", "candidates/candidate_04", "--mode", "copilot",
               "--script", str(script), "--out", str(target)]
        try:
            process = subprocess.run(cmd, cwd=kit, capture_output=True, timeout=60)
        except subprocess.TimeoutExpired:
            raise HTTPException(504, "Replay timed out. Check Git and the starter kit.")
        if process.returncode:
            raise HTTPException(500, "Replay failed. Check that Git is installed and the starter kit includes Jotter API.")
        def load(name):
            return json.loads((target / name).read_text(encoding="utf8"))
        if not load("validation.json")["valid"]:
            raise HTTPException(500, "The official harness rejected the replay.")
        history = []
        for call in load("transcript.json")["calls"]:
            if call["method"] == "asked":
                question = call["params"]["question"]
            elif call["method"] == "record":
                history.append(dict(question=question, answer=call["params"]["candidate_answer"],
                                    feedback=call["result"]))
            elif call["method"] == "notes" and history:
                history[-1]["notes"] = call["result"]
        return dict(turns=history, report=load("report.json"))
