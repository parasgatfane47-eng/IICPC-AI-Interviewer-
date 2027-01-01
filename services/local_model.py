"""A pinned, loopback-only model. Only the explicit Docker build step may pull."""
import atexit
import json
import os
import subprocess
import sys
import time
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler

MODEL = "qwen2.5-coder:7b"
DIGEST = "dae161e27b0e90dd1856c8bb3209201fd6736d8eb66298e75ed87571486f4364"
VERSION = "0.40.26"
URL = "http://127.0.0.1:11434/api/"


class LocalOnly(HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("Unexpected redirect from local model")


def call(endpoint, payload=None, timeout=3):
    data = None if payload is None else json.dumps(payload).encode()
    req = Request(URL + endpoint, data, {"Content-Type": "application/json"})
    with build_opener(ProxyHandler({}), LocalOnly()).open(req, timeout=timeout) as response:
        return json.load(response)


def stop(proc):
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


def launch():
    proc = subprocess.Popen(["ollama", "serve"], stdin=subprocess.DEVNULL,
                            stdout=sys.stderr, stderr=sys.stderr)
    atexit.register(stop, proc)
    for _ in range(120):
        if proc.poll() is not None:
            break
        try:
            call("version", timeout=1)
            return proc
        except OSError:
            time.sleep(.25)
    raise RuntimeError("Embedded Ollama did not start")


def verify():
    if call("version").get("version") != VERSION:
        raise RuntimeError("Expected Ollama " + VERSION)
    if not any(m.get("name") == MODEL and m.get("digest") == DIGEST
               for m in call("tags").get("models", [])):
        raise RuntimeError("Pinned Qwen model missing or changed")


def options():
    params = dict(temperature=0, seed=42, num_ctx=2048, num_predict=44)
    if os.getenv("INTERVIEW_CPU") == "1":
        params["num_gpu"] = 0
    return params


def prepare(embedded):
    if embedded:
        launch()
    verify()
    result = call("chat", dict(model=MODEL, messages=[dict(role="user",content="Reply OK.")], stream=False,
                               keep_alive="30m", options={**options(),"num_predict":2}), timeout=180)
    if not result.get("done"):
        raise RuntimeError("Qwen preloading failed")


if __name__ == "__main__" and sys.argv[1:] == ["bake"]:
    # Use a temporary HOME so that the build daemon's private key is never shipped.
    import tempfile
    with tempfile.TemporaryDirectory() as home:
        os.environ["HOME"] = home
        process = launch()
        try:
            subprocess.run(["ollama", "pull", MODEL], check=True)
            verify()
        finally:
            stop(process)
