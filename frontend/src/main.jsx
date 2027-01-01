import mark from "../mark.svg";
import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  SquarePen,
  NotebookPen,
  Trophy,
  History,
  Files,
  ChartNoAxesColumn,
  PanelLeft,
  ChevronRight,
  CircleHelp,
  Cpu,
  X,
  RefreshCw,
  LoaderCircle,
  TriangleAlert,
} from "lucide-react";
import "@fontsource-variable/inter/index.css";
import "@fontsource-variable/manrope/index.css";
import "./styles.css";
import Setup, { initial } from "./Setup";
import Session from "./Session";
import LiveNotes from "./LiveNotes";
import Competition from "./Competition";
import { Report, Library, Rankings } from "./Results";
import { api, historyItems, getState, getReport } from "./api";

const menu = {
  "New interview": SquarePen,
  Competition: Trophy,
  "Live notes": NotebookPen,
  History,
  Reports: Files,
  Rankings: ChartNoAxesColumn,
};
function App() {
  const [page, setPage] = useState(location.hash === "#competition" ? "Competition" : "New interview"),
    [form, setForm] = useState(initial);
  const [drawer, setDrawer] = useState(false),
    [dialog, modal] = useState("");
  const [list, setList] = useState(historyItems),
    [active, show] = useState(null);
  const [health, status] = useState(null),
    [busy, wait] = useState(""),
    [error, fail] = useState("");
  function go(name) {
    setPage(name);
    setDrawer(false);
    fail("");
    window.scrollTo(0, 0);
  }
  function save(rows) {
    setList(rows);
    try {
      localStorage.setItem("cadence.v1", JSON.stringify(rows));
    } catch {
      fail("Browser storage unavailable. Keep your session ID to resume.");
    }
  }
  function check() {
    api("/health")
      .then(async (h) => {
        if (h.mode === "demo") return status(h);
        const m = await api("/model/status");
        status({ ...h, ...m });
      })
      .catch(() => status({ offline: true }));
  }
  useEffect(() => {
    check();
    const t = setInterval(check, 45000);
    return () => clearInterval(t);
  }, []);
  async function task(text, fn) {
    if (busy) return;
    wait(text);
    fail("");
    try {
      await fn();
    } catch (e) {
      fail(e.message);
    } finally {
      wait("");
    }
  }
  async function update(item, s) {
    item = { ...item, done: s.completed };
    save([item, ...list.filter((i) => i.id !== item.id)]);
    if (s.completed) {
      go("Reports");
      const data = await getReport(item.id);
      show({ item, data });
      go("Report");
    } else {
      show({ item, s });
      if (page !== "Interview") go("Interview");
    }
  }
  const open = (item) =>
    task("Opening interview", async () => update(item, await getState(item)));
  function remove(item) {
    if (
      !window.confirm(
        "Delete this session and any saved checkpoint? This cannot be undone.",
      )
    )
      return;
    task("Removing session", async () => {
      try {
        await api("/interview/" + item.id, null, "DELETE");
      } catch (e) {
        if (!e.message.includes("Unknown")) throw e;
      }
      save(list.filter((x) => x.id !== item.id));
    });
  }
  const nav =
    page === "Interview"
      ? "New interview"
      : page === "Report"
        ? "Reports"
        : page;
  const service = !health
    ? "Checking model"
    : health.offline
      ? "Backend offline"
      : health.mode === "demo"
        ? "Demo mode"
        : health.installed
          ? "Model online"
          : "Model missing";
  return (
    <div className={"app " + (drawer ? "switched" : "")}>
      <aside className="sidebar">
        <button className="logo" onClick={() => go("New interview")}>
          <img src={mark} alt="" />
          Cadence
        </button>
        <div className="navtitle">Workspace</div>
        <nav>
          {Object.entries(menu).map(([name, Icon]) => (
            <button
              className={nav === name ? "selected" : ""}
              key={name}
              onClick={() => go(name)}
            >
              <Icon />
              {name}
            </button>
          ))}
        </nav>
        <div className="bottom">
          <button className="guide" onClick={() => modal("Quick guide")}>
            <CircleHelp />
            Quick guide
          </button>
          <button className="model" onClick={() => modal("Local model")}>
            <Cpu />
            <div>
              <strong>
                {health?.mode === "demo" ? "Practice demo" : "Practice Qwen"}
              </strong>
              <p>
                {health?.mode === "demo" ? "Templates" : "7B · Local model"}
              </p>
            </div>
            <ChevronRight size={14} />
          </button>
        </div>
      </aside>
      <div className="shade" onClick={() => setDrawer(false)} />
      <div className="workspace">
        <header>
          <button
            className="icon"
            onClick={() => setDrawer(!drawer)}
            aria-label="Toggle navigation"
          >
            <PanelLeft />
          </button>
          <span className="crumb">Workspace</span>
          <ChevronRight className="crumb" size={14} />
          <b>{page}</b>
          {page === "Competition" ? <span className="health">Local competition evaluator</span> : <button className="health" onClick={() => modal("Local model")}>
            <i className={health?.installed ? "online" : ""} />
            {service}
          </button>}
          <button
            className="avatar"
            aria-label="Local workspace"
            onClick={() => modal("Local workspace")}
          >
            PG
          </button>
        </header>
        <main>
          {page === "Competition" && <Competition task={task}/>}
          {page === "New interview" && (
            <Setup
              form={form}
              setForm={setForm}
              task={task}
              fail={fail}
              started={update}
            />
          )}
          {page === "Interview" && (
            <Session
              key={active.item.id}
              {...active}
              task={task}
              update={update}
              go={go}
            />
          )}
          {page === "Report" && <Report {...active} task={task} />}
          {["History", "Reports"].includes(page) && (
            <Library
              key={page}
              page={page}
              list={list}
              task={task}
              go={go}
              open={open}
              remove={remove}
            />
          )}
          {page === "Rankings" && <Rankings list={list} task={task} />}
          {page === "Live notes" && <LiveNotes task={task} />}
        </main>
      </div>
      {dialog && (
        <div className="overlay" onClick={() => modal("")}>
          <section
            className="panel"
            role="dialog"
            aria-modal="true"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="spread">
              <h2>{dialog}</h2>
              <button
                className="icon"
                aria-label="Close"
                onClick={() => modal("")}
              >
                <X />
              </button>
            </div>
            {dialog === "Quick guide" ? (
              <>
                <p>
                  1. Upload a resume or LinkedIn PDF or TXT export. You can try
                  the fictional profile instead.
                </p>
                <p>
                  2. Choose AI-only to answer questions yourself. In Copilot, a
                  human asks questions and enters the candidate’s answers.
                </p>
                <p>
                  3. Pause to reopen a session in History. Save locally before
                  starting if you want it to survive a backend restart.
                </p>
                <p>
                  4. Review the evidence before comparing completed sessions for
                  one job.
                </p>
              </>
            ) : dialog === "Local model" ? (
              <>
                <p>
                  {service} · {health?.model || "No model selected"}
                </p>
                <p>Competition has its own evaluator selector. Choose Local Qwen + rules for semantic review.</p>
                <p>
                  {health?.installed
                    ? health.loaded
                      ? "Loaded and ready"
                      : "Installed. The first question may take longer."
                    : "Check the local backend and Ollama."}
                </p>
                <button className="secondary" onClick={check}>
                  <RefreshCw />
                  Refresh
                </button>
              </>
            ) : (
              <>
                <p>
                  Personal workspace on this computer. Browser history stores
                  session IDs, labels and dates. Full saved interviews stay in
                  the backend folder in plain text.
                </p>
                <p>
                  Use History to delete a session. Download a report before
                  deleting it.
                </p>
              </>
            )}
          </section>
        </div>
      )}
      {busy && (
        <div className="overlay" role="status">
          <div className="panel loading">
            <LoaderCircle />
            {busy}…
          </div>
        </div>
      )}
      {error && (
        <div className="error" role="alert">
          <TriangleAlert />
          {error}
          <button className="icon" onClick={() => fail("")}>
            <X />
          </button>
        </div>
      )}
    </div>
  );
}
createRoot(document.getElementById("root")).render(<App />);
