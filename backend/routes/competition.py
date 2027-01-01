"""Single-worker competition sessions. Only the server chooses repositories and citations."""
from copy import copy
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import RLock
from typing import Literal
from uuid import uuid4
import json
import os
import subprocess
import sys

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, UUID4

from ranking import rank_reports
from services import local_model
from services.local_model import MODEL, DIGEST
from backend.services.model_service import ModelUnavailable, slot
from starter_base import git


def check_model(warm=False):
    try:
        if warm:
            local_model.prepare(False)
        else:
            local_model.verify()
    except (RuntimeError, OSError, ValueError, KeyError, TypeError) as exc:
        raise ModelUnavailable(
            f"Competition requires Ollama {local_model.VERSION} and the pinned {MODEL} model. "
            "Check Ollama on localhost or choose Rules only for a new session."
        ) from exc


router = APIRouter(prefix="/competition", tags=["Competition"])
BASE = Path(__file__).resolve().parents[1]
ROOT = BASE / ".sessions" / "competition"
CANDIDATES = tuple(f"candidate_{n:02d}" for n in range(1, 7))
guard = RLock()


class Start(BaseModel):
    candidate: str
    mode: Literal["ai_only", "copilot"]
    evaluator: Literal["rules", "qwen"] = "rules"


class Action(BaseModel):
    revision: int = Field(ge=0)
    action: Literal["answer", "end"]
    question: str | None = Field(default=None, max_length=1500)
    answer: str = Field(default="", max_length=4000)


class Compare(BaseModel):
    sessions: list[UUID4] = Field(min_length=2, max_length=6)


@lru_cache(maxsize=1)
def kit_path():
    configured = os.getenv("STARTER_KIT_DIR")
    kit = Path(configured).resolve() if configured else next(BASE.parent.parent.glob("Asys*/**/starter-kit"), None)
    if not kit or not (kit / "ranking/job_description.md").is_file():
        raise HTTPException(503, "Set STARTER_KIT_DIR to the original starter-kit folder and restart FastAPI.")
    return kit


def read(path):
    return path.read_text(encoding="utf-8-sig")


def load(key):
    path = ROOT / f"{key}.json"
    if not path.is_file():
        raise HTTPException(404, "Interview unavailable. Refresh the competition list.")
    return json.loads(read(path))


def save(state):
    ROOT.mkdir(exist_ok=True, parents=True)
    path = ROOT / (state["id"] + ".json")
    temp = path.with_suffix(".tmp")
    state["updated"] = datetime.now(timezone.utc).isoformat()
    temp.write_text(json.dumps(state, ensure_ascii=False), encoding="utf8")
    temp.replace(path)
    return state


@lru_cache(maxsize=6)
def prepare(candidate):
    # The prepared data is shared read-only. Each interview gets its own rows and follow-up.
    if candidate not in CANDIDATES:
        raise HTTPException(422, "Choose a supplied candidate.")
    kit = kit_path()
    if str(kit) not in sys.path:
        sys.path.append(str(kit))
    from harness.candidate import load_candidate, prepare_run_folder, start_params
    from harness.errors import UsageError
    from day9_adapter import InterviewCopilot

    work = BASE / "reports"
    work.mkdir(exist_ok=True)
    directory = TemporaryDirectory(dir=work, prefix="competition_")
    try:
        profile = load_candidate(str(kit / "candidates" / candidate))
        data, _ = prepare_run_folder(profile, directory.name, str(kit / "ranking/job_description.md"))
        bot = InterviewCopilot()
        brief = bot.start(**start_params(profile, Path(data).as_posix(), "copilot"))
        return directory, bot, brief, read(Path(data) / "job_description.md")
    except (OSError, UsageError, subprocess.CalledProcessError) as error:
        directory.cleanup()
        raise HTTPException(503, "Could not prepare the candidate. Check Git and the original starter kit.") from error


def source_for(bot, evidence):
    for item in evidence:
        if item["type"] == "commit":
            subject = next((s for sha, _, s in bot.history[item["repo"]] if sha == item["commit"]), "")
            return dict(**item, subject=subject)
        if item["type"] == "code":
            raw = git(bot.paths[item["repo"]], "cat-file", "blob", "main:" + item["path"])
            lines = raw.decode("utf8", "replace").split("\n")
            first = max(1, item["start_line"] - 3)
            return dict(**item, first=first, lines=lines[first-1:item["end_line"]+3])
    return None


def refresh(state, bot):
    notes = bot.notes()
    notes["resolved"] = []
    still_open = []
    for note in notes["contradicted"]:
        quotes = [item for item in note["evidence"] if item["type"] == "answer"]
        if len(quotes) > 1:
            notes["resolved"].append(note)
        else:
            still_open.append(note)
    notes["contradicted"] = still_open
    notes["supported"] = []
    notes["review"] = []
    pending = []
    for note in notes["unclear"]:
        row = bot.rows[note["evidence"][0]["turn"]-1]
        if row["level"]:
            note["text"] += f" Provisional level {row['level']}."
            notes["supported"].append(note)
        elif row.get("review_label") == "conflict":
            notes["review"].append(note)
        else:
            pending.append(note)
    notes["unclear"] = pending
    state["notes"] = notes
    state["suggestion"] = bot.suggest()
    if not state["suggestion"]["question"]:
        state["ended"] = "limit" if len(bot.rows) == 10 else "coverage"
    if state["ended"]:
        state["suggestion"] = None
        state["report"] = bot.report()
    return save(state)


@router.get("")
def dashboard():
    kit = kit_path()
    profiles = []
    for cid in CANDIDATES:
        meta = json.loads(read(kit / "candidates" / cid / "candidate.json"))
        profiles.append(dict(id=cid, projects=[r["name"] for r in meta["repos"]]))
    with guard:
        items = []
        for path in ROOT.glob("*.json"):
            state = load(path.stem)
            items.append(dict(id=state["id"], candidate=state["candidate"], mode=state["mode"], evaluator=state.get("evaluator","rules"),
                              updated=state["updated"], ended=state["ended"], count=len(state["turns"])))
    return dict(profiles=profiles, qwen=MODEL, sessions=sorted(items, key=lambda item:item["updated"], reverse=True))


@router.post("/start")
def start(body: Start):
    if body.candidate not in CANDIDATES:
        raise HTTPException(422, "Choose a supplied candidate.")
    digest = None
    if body.evaluator == "qwen":
        with slot:
            check_model(warm=True)
        digest = DIGEST
    with guard:
        _, template, brief, jd = prepare(body.candidate)
        bot = copy(template)
        bot.mode = body.mode
        bot.engine = "local" if digest else "rules"
        brief = dict(brief, engine=bot.engine)
        state = dict(id=str(uuid4()), mode=body.mode, candidate=body.candidate, revision=0,
                     evaluator=body.evaluator, model=MODEL if digest else None, model_digest=digest,
                     brief=brief, job=jd, turns=[], ended=None, report=None)
        return refresh(state, bot)


@router.get("/session/{key}")
def session(key: UUID4):
    with guard:
        return load(key)


@router.delete("/session/{key}")
def remove(key: UUID4):
    with guard:
        (ROOT / f"{key}.json").unlink(missing_ok=True)
    return {"deleted": True}


@router.post("/session/{key}")
def advance(key: UUID4, body: Action):
    with guard:
        state = load(key)
        if state["ended"] or body.revision != state["revision"]:
            raise HTTPException(409, "Session changed. Reopen it from Competition.")
        _, template, brief, jd = prepare(state["candidate"])
        engine = "local" if state["evaluator"] == "qwen" else "rules"
        if jd != state["job"] or dict(brief, engine=engine) != state["brief"]:
            raise HTTPException(409, "The starter kit has changed. Start a new interview.")
        bot = copy(template)
        bot.mode = state["mode"]
        bot.engine = engine
        bot.rows = [turn["evaluation"] for turn in state["turns"]]
        bot.follow = state["suggestion"] if state["suggestion"].get("probe") else None
    if body.action == "end":
        state["ended"] = "manual"
    else:
        suggestion = state["suggestion"]
        question = suggestion["question"] if body.question is None else body.question.strip()
        if bot.mode == "ai_only" and question != suggestion["question"]:
            raise HTTPException(422, "Questions can be edited in copilot mode only.")
        answer = body.answer.strip()
        if not question or not answer:
            raise HTTPException(422, "Enter a question and an answer.")
        bot.asked(question)
        if bot.engine == "local":
            if state["model_digest"] != DIGEST or state["model"] != MODEL:
                raise HTTPException(409, "Competition model changed. Start a new session.")
            with slot:
                check_model()
                feedback = bot.record(answer)
        else:
            feedback = bot.record(answer)
        row = bot.rows[-1]
        label = row["review_label"]
        origin = "retrieval" if label == "unreviewed" else ("qwen" if label else "rules")
        feedback.update(label=label, engine=origin)
        state["turns"].append(dict(question=question, answer=answer, suggestion=suggestion,
                                   feedback=feedback, evaluation=row, source=source_for(bot, feedback["evidence"])))
    with guard:
        if load(key)["revision"] != body.revision:
            raise HTTPException(409, "Session changed. Reopen it from Competition.")
        state["revision"] += 1
        return refresh(state, bot)


@router.post("/rank")
def compare(body: Compare):
    with guard:
        states = [load(key) for key in body.sessions]
    if any(not s["report"] or not s["turns"] for s in states):
        raise HTTPException(422, "Select completed interviews with at least one answer.")
    if len({s["candidate"] for s in states}) != len(states):
        raise HTTPException(422, "Select one session per candidate.")
    if len({s["job"] for s in states}) != 1:
        raise HTTPException(422, "The interviews must use the same job description.")
    rows = [dict(candidate=s["candidate"], report=s["report"]) for s in states]
    return rank_reports(states[0]["job"], rows)
