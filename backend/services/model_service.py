"""Local inference. Only contact the loopback Ollama server."""
import json
from threading import BoundedSemaphore
from time import perf_counter

import httpx
from backend.config import MODE, MODEL

BASE = "http://127.0.0.1:11434/api"
CONTEXT = 4096
slot = BoundedSemaphore(1)


class ModelUnavailable(Exception):
    pass


def request_model(path, payload=None):
    try:
        if payload is None:
            response = httpx.get(BASE + path, timeout=5, trust_env=False)
        else:
            response = httpx.post(BASE + path, json=payload, timeout=180, trust_env=False)
        response.raise_for_status()
        result = response.json()
        if not isinstance(result, dict) or result.get("error"):
            raise ValueError
        return result
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404:
            raise ModelUnavailable(f"Model missing. Run ollama pull {MODEL}.") from exc
        raise ModelUnavailable(f"Ollama returned HTTP {exc.response.status_code}. Check its logs and available RAM.") from exc
    except httpx.TimeoutException as exc:
        raise ModelUnavailable("Ollama timed out. Check ollama ps and retry.") from exc
    except httpx.HTTPError as exc:
        raise ModelUnavailable("Cannot reach local Ollama. Start Ollama on port 11434.") from exc
    except ValueError as exc:
        raise ModelUnavailable("Invalid response from local Ollama.") from exc


def model_status():
    if MODE == "demo":
        return dict(mode=MODE, model=None, installed=False, loaded=False)
    installed = request_model("/tags").get("models", [])
    running = request_model("/ps").get("models", [])
    def find(rows):
        return next((r for r in rows if MODEL in (r.get("name"), r.get("model"))), {})
    item, active = find(installed), find(running)
    return dict(mode=MODE, model=MODEL, installed=bool(item), loaded=bool(active),
                digest=item.get("digest"), context=CONTEXT, device="cpu",
                vram_mib=round(active.get("size_vram", 0) / 1048576))


def cv_generate(instructions, data, limit=100):
    if MODE == "demo":
        if "category" in data:
            return ""
        if "claim" in data:
            return "UNKNOWN"
        if "text" in data:
            return "ANSWER"
        raise RuntimeError("Demo grades are handled separately.")
    payload = {
        "model": MODEL, "stream": False, "keep_alive": "10m",
        "messages": [
            {"role": "system", "content": instructions},
            {"role": "user", "content": json.dumps(data, ensure_ascii=False)},
        ],
        "options": {"num_gpu": 0, "temperature": 0, "seed": 42, "num_ctx": CONTEXT, "num_predict": limit},
    }
    if not slot.acquire(timeout=10):
        raise ModelUnavailable("Local model busy. Retry this turn in a moment.")
    try:
        result = request_model("/chat", payload)
    finally:
        slot.release()
    msg = result.get("message")
    content = msg.get("content") if isinstance(msg, dict) else None
    if result.get("done") is not True or not isinstance(content, str) or not content.strip():
        raise ModelUnavailable("Ollama returned an incomplete or empty answer. Retry this turn.")
    return content.strip()


def model_test():
    if MODE != "ollama":
        raise ModelUnavailable("Start FastAPI with INTERVIEW_MODE=ollama first.")
    started = perf_counter()
    reply = cv_generate("Return only the word READY.", {"task": "Check local inference."}, 12)
    return dict(model=MODEL, reply=reply, matched=reply.upper().strip(".") == "READY",
                seconds=round(perf_counter() - started, 2))


def demo_grade(answer):
    # A deliberately simple length heuristic for exercising the UI without a model.
    n=len(answer.split())
    if n<5:return "unclear","Give a concrete example.",[]
    if n<16:return "partial","Explain your action and the result.",[]
    return "clear","Demo length threshold met. Content was not verified.",[]
