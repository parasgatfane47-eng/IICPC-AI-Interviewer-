"""Local single-worker state. Restart or delete to discard a session."""
from uuid import uuid4
from threading import RLock
from fastapi import HTTPException

profiles={}
sessions={}
guard=RLock()

def put(collection,record):
    with guard:
        if len(collection)>=100:
            raise HTTPException(429,"Local store full. Delete unused items or restart.")
        key=uuid4()
        collection[key]=record
        return key

def get(collection,key):
    with guard:
        if key not in collection:raise HTTPException(404,"Unknown ID or server restarted.")
        return collection[key]

# Local checkpoints store the full state, never Python objects or executable code.
import json
from pathlib import Path
from backend.config import MODE

ROOT = Path(__file__).resolve().parents[1] / ".sessions" / MODE


def save_state(key, state):
    if not state.get("persist"):
        return
    try:
        ROOT.mkdir(parents=True, exist_ok=True)
        target = ROOT / f"{key}.json"
        tmp = target.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
        tmp.replace(target)
    except OSError as error:
        raise HTTPException(503, "Checkpoint failed. Check disk space and retry.") from error


def session(key):
    with guard:
        if key not in sessions:
            path = ROOT / f"{key}.json"
            if path.exists():
                if len(sessions)>=100:
                    raise HTTPException(429,"Session store full.")
                try:
                    state = json.loads(path.read_text(encoding="utf-8"))
                    if not isinstance(state,dict) or not state.get("persist") or "revision" not in state:
                        raise ValueError()
                except (ValueError,OSError) as error:
                    raise HTTPException(503,"Cannot read saved session.") from error
                sessions[key] = dict(state=state,lock=RLock())
        return get(sessions,key)


def commit(key, record, state):
    with guard:
        if sessions.get(key) is not record:
            raise HTTPException(404,"Session deleted.")
        save_state(key,state)
        record["state"]=state


def delete_session(key):
    with guard:
        path = ROOT / f"{key}.json"
        if key not in sessions and not path.exists():
            raise HTTPException(404,"Unknown session.")
        path.unlink(missing_ok=True)
        sessions.pop(key,None)
