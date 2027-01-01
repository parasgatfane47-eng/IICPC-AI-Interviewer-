"""Replay the same copilot scripts via FastAPI and compare with official Docker reports."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient
from backend.main import app
from backend.routes import competition


def read(file):
    return json.loads(file.read_text(encoding="utf-8-sig"))


def compare(client, scripts, runs):
    def post(path, **fields):
        response = client.post("/competition/" + path, json=fields)
        response.raise_for_status()
        return response.json()

    ids = []
    differences = []
    for candidate in competition.CANDIDATES:
        script = read(scripts / (candidate + ".json"))
        state = post("start", candidate=candidate, mode="copilot", evaluator="qwen")
        ids.append(state["id"])
        route = "session/" + state["id"]
        for turn in script["turns"]:
            state = post(route, revision=state["revision"], action="answer",
                         question=turn.get("question"), answer=turn["answer"])
        if not state["ended"]:
            state = post(route, revision=state["revision"], action="end")
        report = state["report"]
        expected = read(runs / candidate / "report.json")
        if report.pop("engine") != "local" or expected.pop("engine") != "embedded":
            raise ValueError("Expected local Qwen and embedded Docker runs")
        changed = sorted(k for k in report.keys() | expected.keys() if report.get(k) != expected.get(k))
        print(candidate, len(state["turns"]), "turns", changed or "matched", flush=True)
        records = [c["result"] for c in read(runs / candidate / "transcript.json")["calls"]
                   if c["method"] == "record"]
        if len(records) != len(state["turns"]):
            raise ValueError("Different number of answers in the two runs")
        for i, (reference, actual) in enumerate(zip(records, state["turns"]), 1):
            feedback = actual["feedback"]
            fields = [k for k in reference if reference[k] != feedback.get(k)]
            if fields:
                print("Q", i, reference["check"], "->", feedback["check"], fields, flush=True)
                if candidate not in differences:
                    differences.append(candidate)
        if (changed or report != expected) and candidate not in differences:
            differences.append(candidate)

    api_result = post("rank", sessions=ids)
    docker_result = read(runs / "ranking" / "ranking.json")
    if api_result != docker_result:
        for name, result in [("Docker", docker_result), ("Dashboard", api_result)]:
            print(name, [(r["candidate"], r["score"]) for r in result["ranking"]])
        differences.append("ranking")
    if differences:
        raise SystemExit("Review differences in " + ", ".join(differences))
    print("All reports and ranking matched, excluding the engine name.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("scripts", type=Path)
    parser.add_argument("runs", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as work, patch.object(competition, "ROOT", Path(work)), TestClient(app) as api:
        compare(api, args.scripts, args.runs)
