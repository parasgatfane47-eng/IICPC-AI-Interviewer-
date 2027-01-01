"""Offline interview runner. Protocol loop adapted from the supplied Docker example."""
import json
import sys
import traceback
import argparse
from day9_adapter import InterviewCopilot
from services.local_model import prepare

METHODS = ("start", "suggest", "asked", "record", "notes", "report", "rank")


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
            reply = {"result": {} if result is None else result}
        except Exception as exc:
            traceback.print_exc(file=sys.stderr)
            reply = {"error": {"message": "%s: %s" % (type(exc).__name__, exc)}}
        # json.dumps writes ASCII only (other characters as \u escapes), so any text can be sent.
        sys.stdout.buffer.write(json.dumps(reply).encode("ascii") + b"\n")
        sys.stdout.buffer.flush()


if __name__ == "__main__":
    main()
