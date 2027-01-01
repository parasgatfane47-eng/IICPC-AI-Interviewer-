from fastapi import FastAPI
from pathlib import Path
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse,RedirectResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from backend.config import MODE, MODEL
from backend.routes import interview,profile,copilot,live_notes,competition
from backend.services.model_service import ModelUnavailable, model_status, model_test

app=FastAPI(title="AI Interviewer · Day 12.9",version="0.12.9",
    description="Local practice API. POST /interview/start with {} to begin. Demo mode uses templates and length-based feedback.")
app.add_middleware(CORSMiddleware,allow_origins=["http://localhost:5173","http://127.0.0.1:5173"],
                   allow_methods=["GET","POST","DELETE"],allow_headers=["Content-Type"])
app.include_router(profile.router)
app.include_router(copilot.router)
app.include_router(interview.router)
app.include_router(live_notes.router)
app.include_router(competition.router)

@app.get("/health")
def health():
    return {"version":app.version,"status":"ok","mode":MODE,"model":MODEL if MODE=="ollama" else None,"storage":"memory with optional local checkpoints"}

@app.exception_handler(RequestValidationError)
async def invalid_request(request,exc):
    return JSONResponse(status_code=422,content={"detail":[dict(loc=e["loc"],msg=e["msg"]) for e in exc.errors()]})

@app.exception_handler(ValueError)
async def invalid(request,exc):
    return JSONResponse(status_code=422,content={"detail":str(exc)})

@app.exception_handler(ModelUnavailable)
async def unavailable(request,exc):
    return JSONResponse(status_code=503,content={"detail":str(exc)})


@app.get("/model/status", tags=["Local AI"])
def status():
    """Check installed and loaded models without running inference."""
    return model_status()


@app.post("/model/test", tags=["Local AI"])
def test_inference():
    """Warm up Qwen with a fixed prompt. No candidate data is used."""
    return model_test()

# Keep the API routes ahead of the dashboard so downloads and docs still work.
dist = Path(__file__).resolve().parents[1] / "frontend" / "dist"
if (dist / "index.html").is_file():
    app.mount("/", StaticFiles(directory=dist, html=True), name="dashboard")
else:
    @app.get("/", include_in_schema=False)
    def root():
        return RedirectResponse("/docs")
