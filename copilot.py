"""Offline interview runner. Protocol loop adapted from the supplied Docker example."""
import json
import sys
import traceback
import argparse
from pathlib import Path
from day9_adapter import InterviewCopilot
from services.local_model import MODEL, call, prepare

METHODS = ("start", "suggest", "asked", "record", "notes", "report", "rank")


def measure_container():
    """Send diagnostics to stderr only. Timings and memory must never change a report."""
    stats = {"python": sys.version.split()[0]}
    for path in ("/sys/fs/cgroup/memory.peak", "/sys/fs/cgroup/memory/memory.max_usage_in_bytes"):
        try:
            stats["peak_cgroup_bytes"] = int(Path(path).read_text())
            break
        except (ValueError, OSError):
            continue
    try:
        loaded = call("ps", timeout=1)["models"]
        active = next(m for m in loaded if m["name"] == MODEL)
        stats.update(vram_bytes=active["size_vram"], model_size_bytes=active["size"])
    except (StopIteration, OSError, KeyError, ValueError, TypeError):
        pass
    print("INTERVIEW_METRICS " + json.dumps(stats), file=sys.stderr, flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine", choices=["rules", "local", "embedded"], default="local")
    engine = parser.parse_args().engine
    copilot = InterviewCopilot()
    copilot.engine = engine
    ready = False
    for raw in sys.stdin.buffer:
        if not raw.strip():
            continue
        try:
            request = json.loads(raw.decode("utf-8"))
            if request["method"] not in METHODS:
                raise ValueError("unknown method %r" % (request["method"],))
            if request["method"] == "start" and engine != "rules" and not ready:
                prepare(engine == "embedded")
                ready = True
            result = getattr(copilot, request["method"])(**request["params"])
            if engine == "embedded" and request["method"] == "report":
                measure_container()
            reply = {"result": {} if result is None else result}
        except Exception as exc:
            traceback.print_exc(file=sys.stderr)
            reply = {"error": {"message": "%s: %s" % (type(exc).__name__, exc)}}
        # json.dumps writes ASCII only (other characters as \u escapes), so any text can be sent.
        sys.stdout.buffer.write(json.dumps(reply).encode("ascii") + b"\n")
        sys.stdout.buffer.flush()


if __name__ == "__main__":
    main()
