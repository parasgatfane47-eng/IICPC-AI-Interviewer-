import os
MODE=os.getenv("INTERVIEW_MODE","demo").lower()
if MODE not in {"demo","ollama"}:
    raise RuntimeError("INTERVIEW_MODE must be demo or ollama")
MODEL=os.getenv("INTERVIEW_MODEL","qwen2.5-coder:7b")
MAX_BYTES=5*1024*1024
