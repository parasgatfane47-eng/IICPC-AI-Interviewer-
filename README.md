# AI Interviewer setup

Use the **dashboard** to try an interview in your browser. Use the **Docker harness** to evaluate the competition entry. You can run either independently.

## Get the code

Install Git and Python 3.11 or newer. For a fresh checkout, run

```sh
git clone https://github.com/parasgatfane47-eng/IICPC-AI-Interviewer-.git ai-interviewer
cd ai-interviewer
```

Run the remaining commands from the folder containing `Dockerfile` and `dashboard.ps1`.

## Try the dashboard on Windows

Install Node.js 24 with npm. In PowerShell, start a sample interview workspace without downloading a model.

```powershell
powershell.exe -NoProfile -File .\dashboard.ps1 -Setup -Demo
```

Open [the dashboard](http://127.0.0.1:8091/), choose **Use sample profile**, then **Start interview**. The first launch installs dependencies and builds React. On later starts, omit `-Setup`. To stop the server, press **Ctrl+C** in the terminal running it.

## Interview the competition candidates

Keep the supplied starter kit outside this repository. Replace the example path below with the directory containing `harness`, `candidates` and `ranking`.

For semantic evaluation, start Ollama 0.40.26. If you skipped the demo, include the -Setup flag on your first launch. Stop any running demo server, then run

```powershell
ollama pull qwen2.5-coder:7b
powershell.exe -NoProfile -File .\dashboard.ps1 -Kit "C:\path\to\starter-kit"
```

Open [Competition](http://127.0.0.1:8091/#competition), select a candidate, choose **AI-only** or **Copilot**, then select **Local Qwen + rules**. To try competition mode without Ollama, skip the model download, add `-Demo` to the launch command and select **Rules only**.

## Use the frontend

- **New interview** lets you practice with a sample profile or upload your CV and LinkedIn export. GitHub lookup is optional and requires internet access.
- **AI-only** asks the questions automatically. Enter your answers and review the feedback at the end.
- **Copilot** lets the interviewer accept, edit or replace a suggested question and record the candidate’s response. Expand live notes to inspect the evidence.
- **Sessions** in Competition lets you resume an interview or open a completed report. Use **Download report** to save a copy.
- **Ranking** in Competition compares completed interviews for different candidates against the same job description. Select at least two candidates and choose **Compare reports**.

Review the cited answers and source lines before relying on a verdict. Inconclusive means there was insufficient evidence to decide.

## Restart on Windows

From the repository folder, start Ollama and run the following command with your own starter-kit path.

~~~powershell
powershell.exe -NoProfile -File .\dashboard.ps1 -Kit "C:\path\to\starter-kit"
~~~

The dashboard and API share port 8091. Check [server health](http://127.0.0.1:8091/health) or open the [API documentation](http://127.0.0.1:8091/docs). If the port is busy, add the -Port 8092 option and open http://127.0.0.1:8092/ instead.

## Run the official checks on Windows

Start Docker Desktop with Linux containers. The first build downloads the model into the image. This route runs without Node.js or a host Ollama installation.

```powershell
powershell.exe -NoProfile -File .\check-docker.ps1 -Kit "C:\path\to\starter-kit"
```

See [the run guide](doc/RUN.md) for Linux and macOS setup, individual interviews, automated tests and performance measurements. Keep saved sessions and reports private because they can contain candidate answers.
