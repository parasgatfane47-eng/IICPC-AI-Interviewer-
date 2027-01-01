# Running the competition entry

Run these commands from the repository root. Keep the original starter kit outside the repository. The harness supplies the candidate and job files.

## Container

Use Linux containers. The first build needs internet access and room for the base images and a 4.68 GB model. It checks the installed model digest and stops on version drift. Runtime interviews use a local model inside the container. Ranking uses the reports alone.

    docker build -t submission .
    python validate.py /path/to/starter-kit --engine docker --repro

On Windows, start Docker Desktop and wait for the engine. The following command checks the engine, builds the image and launches the harness.

    powershell.exe -NoProfile -File .\check-docker.ps1 -Kit "C:\path\to\starter-kit"

To run a single interview, switch to the original starter-kit directory after building the image.

    python -m harness run --docker-image submission --candidate candidates/candidate_04 --mode ai_only

Use the harness option `--gpus all` on machines configured for an NVIDIA GPU. No API keys, host Ollama installation or published ports are needed for the container.

## Local development

Use Python 3.11 or later and Git. Run the regression tests without a model.

    python -m unittest -v

For the local model run, start Ollama 0.40.26 and install the model once. The validation tool uses psutil 7.2.2 for local measurements only.

    ollama pull qwen2.5-coder:7b
    python -m pip install psutil==7.2.2
    python validate.py /path/to/starter-kit --engine local --repro
    python semantic_check.py

The semantic check asks Qwen directly about five short code samples. It pairs a supported claim with a reversed claim for each sample. This isolates model behavior before the additional checks in the interview system.

Use `--scripts /path/to/replays` to supply a JSON script for each candidate, named like `candidate_01.json`. Without scripts, the copilot run uses the starter kit placeholders. The AI-only control separately checks that grading instructions and admissions of uncertainty earn no credit. The independent tests also exercise corrections and technical claims. Keep run folders private because they contain the interview inputs.

The entry point reads one JSON message per line. It accepts `--engine rules` for a quick protocol check without Qwen. In this mode, source matches without a direct rule do not receive depth credit.

## Reading the measurements

The root latency.json records a Windows CPU run using scripted copilot answers, including a shared local model process. Container startup, cold loads, GPU memory and timings may differ. Harness acceptance checks the protocol, evidence locations and time limits. Model judgments remain provisional. Inspect the cited lines before relying on them.

The starter metadata reader and JSON protocol loop adapt the supplied starter kit's examples/docker/copilot.py.
