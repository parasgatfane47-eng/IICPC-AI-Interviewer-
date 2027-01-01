"""Windows transport for the official harness's --cmd mode.

Only translate the first request's host paths. Docker stdout and stderr go
straight to the harness and all subsequent requests are sent verbatim.
"""
import json
from pathlib import Path
import subprocess
import sys


def translate(request):
    if request["method"] not in ("start", "rank"):
        raise ValueError("The first call must be start or rank")
    params = request["params"]
    job = params["job_description"]
    root = Path(job["path"]).resolve(strict=True).parent
    if root.name != "data":
        raise ValueError("Expected a prepared harness data folder")

    def update(item, key):
        if item.get(key) is not None:
            path = Path(item[key]).resolve(strict=True)
            item[key] = "/data/" + path.relative_to(root).as_posix()

    update(job, "path")
    if request["method"] == "start":
        for key in ("text_path", "pdf_path"):
            update(params["resume"], key)
        for repo in params["repos"]:
            update(repo, "path")
        for build in params["build_results"]:
            for key in ("build_log_path", "run_output_path"):
                update(build, key)
    return root


def main(image="submission"):
    raw = sys.stdin.buffer.readline()
    if not raw:
        return 0
    first = json.loads(raw)
    root = translate(first)
    command = ["docker", "run", "--rm", "-i", "--network", "none", "--pull", "never",
               "-v", f"{root}:/data:ro", image]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as container:
        container.stdin.write(json.dumps(first).encode("ascii") + b"\n")
        container.stdin.flush()
        for raw in sys.stdin.buffer:
            container.stdin.write(raw)
            container.stdin.flush()
        container.stdin.close()
        return container.wait()


if __name__ == "__main__":
    sys.exit(main())
