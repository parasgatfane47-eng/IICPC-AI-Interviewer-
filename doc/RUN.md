# Running the competition entry

Run these commands from the repository root. Keep the original starter kit outside the repository. The harness supplies the candidate and job files.

## Interactive dashboard

The optional React interface and FastAPI run on one local port. Competition calls the same InterviewCopilot and ranking code as the Docker entry point. Personal practice uses its own CV, LinkedIn export and GitHub workflow. Keep the original starter kit outside this checkout, with its harness, candidates and ranking folders intact.

On Windows use Python 3.11 or newer, Node.js 24, npm and Git. For model review, start Ollama 0.40.26 on localhost and run `ollama pull qwen2.5-coder:7b`. From the repository root in PowerShell, run

    powershell.exe -NoProfile -File .\dashboard.ps1 -Setup -Kit "C:\path\to\starter-kit"

Omit `-Setup` on later starts. Add `-Demo` for template-based personal practice. Open http://127.0.0.1:8091/#competition and choose a candidate, AI-only or Copilot, and an evaluator. Rules only works without Ollama. Local Qwen + rules verifies the pinned model. When an excerpt cannot be assessed the dashboard withholds credit. End two interviews for different candidates to compare reports. Use the same evaluator and similar questions for a meaningful comparison.

On Linux or macOS, from the repository root, run

    python3 -m venv .venv
    . .venv/bin/activate
    python -m pip install -r backend/requirements.txt
    npm --prefix frontend ci
    npm --prefix frontend run build
    export STARTER_KIT_DIR=/path/to/starter-kit
    INTERVIEW_MODE=ollama INTERVIEW_CPU=1 python -m uvicorn backend.main:app --host 127.0.0.1 --port 8091

Keep one worker and bind to loopback only. The local app has no sign-in. Sessions in backend/.sessions are plain text. Competition caches prepared repositories under backend/reports. Browser history and downloaded reports may contain private information. GitHub profile fetching contacts GitHub when used. The container runs independently of this dashboard.

## Container

Use Linux containers. The first build needs internet access and room for the base images and a 4.68 GB model. It checks the installed model digest and stops on version drift. Runtime interviews use a local model inside the container. Ranking uses the reports alone.

    docker build -t submission .
    python validate.py /path/to/starter-kit --engine docker --repro

On Windows, start Docker Desktop and wait for the engine. The following command checks the engine, builds the image and launches the harness.

    powershell.exe -NoProfile -File .\check-docker.ps1 -Kit "C:\path\to\starter-kit"

The supplied harness rejects Windows drive letters in its Docker mount path. On Windows, validate.py selects the harness's `--cmd` option and windows_docker.py maps the prepared data directory to `/data` read-only with networking disabled. It passes subsequent requests and replies through unchanged.

To run a single interview, switch to the original starter-kit directory after building the image. On Linux use

    python -m harness run --docker-image submission --candidate candidates/candidate_04 --mode ai_only

On Windows PowerShell, from the starter kit, set the path to the launcher and run

    $launcher = "C:/path/to/repository/windows_docker.py"
    python -m harness run --cmd "python -u '$launcher'" --candidate candidates/candidate_04 --mode ai_only

The Linux harness supports `--gpus all` on machines configured for an NVIDIA GPU. The Windows launcher tests the CPU path. No API keys, host Ollama installation or published ports are needed for the container.

## Local development

With Python 3.11 or later and Git, run the engine tests with `python -m unittest test_submission`. To include FastAPI, install backend/requirements.txt, set STARTER_KIT_DIR to the supplied kit and run the full suite from the repository root.

    python -m unittest -v

With Chrome installed and the dashboard running in practice demo mode, run these from frontend/. Use an empty test workspace. The final command also needs the pinned Ollama model.

    npm test
    npm run test:competition
    npm run test:qwen

To compare live API answers against prior Docker runs, use the same private scripts in both tests. From the root run `python -m backend.compare_runs /path/to/replays /path/to/docker-runs` with STARTER_KIT_DIR set and INTERVIEW_CPU=1. This compares feedback, reports and ranking, allowing the engine name to differ. Review differences before interpreting scores.

For the local model run, start Ollama 0.40.26 and install the model once. The validation tool uses psutil 7.2.2 for local measurements only.

    ollama pull qwen2.5-coder:7b
    python -m pip install psutil==7.2.2
    python validate.py /path/to/starter-kit --engine local --repro
    python semantic_check.py

The semantic check asks Qwen directly about five short code samples. It pairs a supported claim with a reversed claim for each sample. This isolates model behavior before the additional checks in the interview system.

Use `--scripts /path/to/replays` to supply a JSON script for each candidate, named like `candidate_01.json`. Without scripts, the copilot run uses the starter kit placeholders. The AI-only control separately checks that grading instructions and admissions of uncertainty earn no credit. The independent tests also exercise corrections and technical claims. Keep run folders private because they contain the interview inputs.

The entry point reads one JSON message per line. It accepts `--engine rules` for a quick protocol check without Qwen. In this mode, source matches without a direct rule do not receive depth credit.

## Reading the measurements

The root latency.json records CPU measurements from Docker Desktop on Windows with the model inside the Linux image. Preparation includes a new model process for each candidate. Peak memory includes all processes in the container and the file cache charged to its cgroup. Ollama reports the GPU allocation at report time. Startup and inference timings may differ on the evaluation machine.

Each validation run writes a new directory under runs/. For custom paths use validate.py with --out and a fresh directory. A successful run checks the protocol, evidence locations, time limits and ranking order under permutation. It cannot establish whether a model judgment is correct. Inspect the cited lines before relying on them.

The starter metadata reader and JSON protocol loop adapt the supplied starter kit's examples/docker/copilot.py.
