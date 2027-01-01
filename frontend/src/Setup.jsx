import React, { useRef, useState } from "react";
import {
  Bot,
  Users,
  FlaskConical,
  ArrowRight,
  SlidersHorizontal,
  FileText,
  Upload,
  X,
  Check,
  Link2,
  LockKeyhole,
  ChevronDown,
  Minus,
  Plus,
} from "lucide-react";
import Art from "./Art";
import { api } from "./api";

export const initial = {
  co: false,
  linkedin: null,
  cv: null,
  sample: false,
  name: "",
  jd: "",
  github: "",
  limit: 10,
  level: "auto",
  dates: true,
  save: false,
};

function UploadBox({ kind, file, onChange }) {
  const input = useRef(null);
  const [drag, setDrag] = useState(false);
  const title = kind === "cv" ? "Resume / CV" : "LinkedIn export";
  return (
    <div
      className={"drop " + (drag ? "drag " : "") + (file ? "added" : "")}
      onDragOver={(e) => {
        e.preventDefault();
        setDrag(true);
      }}
      onDragLeave={() => setDrag(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDrag(false);
        onChange(e.dataTransfer.files[0]);
      }}
    >
      <input
        type="file"
        hidden
        ref={input}
        accept=".pdf,.txt"
        aria-label={title}
        onChange={(e) => {
          onChange(e.target.files[0]);
          e.target.value = "";
        }}
      />
      <button
        type="button"
        className="dropbtn"
        onClick={() => input.current.click()}
      >
        {file ? (
          <Check />
        ) : kind === "cv" ? (
          <FileText />
        ) : (
          <b className="in">in</b>
        )}
        <strong>{title}</strong>
        <span>{file ? file.name : "PDF or TXT · 5 MB max"}</span>
        {!file && (
          <em>
            <Upload size={14} />
            Upload file
          </em>
        )}
      </button>
      {file && (
        <button
          type="button"
          className="remove icon"
          aria-label={"Remove " + title}
          onClick={() => onChange(null)}
        >
          <X size={17} />
        </button>
      )}
    </div>
  );
}
function Toggle({ label, value, change }) {
  return (
    <button
      type="button"
      className="toggle"
      role="switch"
      aria-checked={value}
      onClick={() => change(!value)}
    >
      {label}
      <i />
    </button>
  );
}
export default function Setup({ form: f, setForm, task, fail, started }) {
  const set = (key, v) => setForm((old) => ({ ...old, [key]: v }));
  function choose(kind, file) {
    if (
      file &&
      (!/\.(pdf|txt)$/i.test(file.name) || file.size > 5242880 || !file.size)
    )
      return fail("Choose a nonempty PDF or TXT file up to 5 MB.");
    set(kind, file || null);
    fail("");
  }
  function start(e) {
    e.preventDefault();
    task("Preparing interview", async () => {
      let profile_id;
      const temporary = new Set();
      try {
        if (!f.sample) {
          if (!f.cv && !f.linkedin)
            throw Error(
              "Upload a resume or LinkedIn export, or choose Use sample profile.",
            );
          const body = new FormData();
          for (const k of ["cv", "linkedin"]) if (f[k]) body.append(k, f[k]);
          body.append("job_description", f.jd);
          profile_id = (await api("/profile/upload", body)).profile_id;
          temporary.add(profile_id);
          if (f.github.trim())
            profile_id = (
              await api("/profile/github", { profile_id, url: f.github.trim() })
            ).profile_id;
        }
        if (profile_id) temporary.add(profile_id);
        const s = await api(f.co ? "/copilot/start" : "/interview/start", {
          profile_id,
          level: f.level,
          limit: f.limit,
          persist: f.save,
          clarify_dates: f.dates,
        });
        started(
          {
            id: s.session_id,
            name: f.sample
              ? "Anika Rao · Sample"
              : f.name.trim() ||
                (f.cv || f.linkedin).name.replace(/\.[^.]+$/, ""),
            co: f.co,
            limit: f.limit,
            time: Date.now(),
            save: f.save,
          },
          s,
        );
      } finally {
        for (const id of temporary)
          api("/profile/" + id, null, "DELETE").catch(() =>
            console.warn("Profile cleanup failed"),
          );
      }
    });
  }
  return (
    <form onSubmit={start}>
      <div className="heading">
        <div>
          <h1>New interview</h1>
          <p>Set up a technical interview tailored to your candidate.</p>
        </div>
        <button
          type="button"
          className="secondary"
          onClick={() => {
            set("sample", !f.sample);
            fail("");
          }}
        >
          <FlaskConical />
          {f.sample ? "Use my own profile" : "Use sample profile"}
        </button>
      </div>
      <div className="columns">
        <div className="stack">
          <section>
            <h2>Interview mode</h2>
            <div className="pair">
              {[false, true].map((co) => {
                const Icon = co ? Users : Bot;
                return (
                  <button
                    key={String(co)}
                    type="button"
                    aria-pressed={f.co === co}
                    className={"mode " + (f.co === co ? "active" : "")}
                    onClick={() => set("co", co)}
                  >
                    <span className="badge">
                      <Icon size={23} />
                    </span>
                    <div>
                      <strong>{co ? "Copilot" : "AI-only"}</strong>
                      <p>
                        {co ? "You lead, AI assists" : "AI leads the interview"}
                      </p>
                    </div>
                    <i />
                  </button>
                );
              })}
            </div>
          </section>
          <section className="panel">
            <h2>Candidate profile</h2>
            {f.sample ? (
              <div className="sample">
                <strong>Anika Rao · Fictional candidate</strong>
                <p>Software engineering intern at Sample Grove Labs</p>
                <p>SeatFlow and StudyLens · Python, FastAPI, PostgreSQL</p>
                <p>
                  Includes a sample job description and illustrative code. Your
                  own files will stay out of this interview.
                </p>
              </div>
            ) : (
              <>
                <label>
                  Candidate name <small>Optional</small>
                  <input
                    placeholder="Enter a name"
                    maxLength={100}
                    value={f.name}
                    onChange={(e) => set("name", e.target.value)}
                  />
                </label>
                <div className="pair uploads">
                  {["cv", "linkedin"].map((k) => (
                    <UploadBox
                      kind={k}
                      key={k}
                      file={f[k]}
                      onChange={(file) => choose(k, file)}
                    />
                  ))}
                </div>
                <label>
                  GitHub profile or repository <small>Optional</small>
                  <div className="inputIcon">
                    <Link2 />
                    <input
                      type="url"
                      placeholder="https://github.com/username"
                      value={f.github}
                      onChange={(e) => set("github", e.target.value)}
                    />
                  </div>
                </label>
                <label>
                  Job description <small>Optional</small>
                  <textarea
                    placeholder="Paste the role, responsibilities and required skills…"
                    rows="4"
                    value={f.jd}
                    maxLength={30000}
                    onChange={(e) => set("jd", e.target.value)}
                  />
                </label>
              </>
            )}
          </section>
        </div>
        <aside className="settings panel">
          <Art />
          <div className="inside">
            <h2>
              <SlidersHorizontal />
              Session settings
            </h2>
            <div className="limit">
              Questions{" "}
              <div>
                <button
                  disabled={f.limit === 1}
                  type="button"
                  aria-label="Fewer questions"
                  onClick={() => set("limit", f.limit - 1)}
                >
                  <Minus />
                </button>
                <b>{f.limit}</b>
                <button
                  type="button"
                  disabled={f.limit === 10}
                  aria-label="More questions"
                  onClick={() => set("limit", f.limit + 1)}
                >
                  <Plus />
                </button>
              </div>
            </div>
            <label>
              Difficulty
              <div className="select">
                <select
                  value={f.level}
                  onChange={(e) => set("level", e.target.value)}
                >
                  <option value="auto">Auto · Based on profile</option>
                  <option value="foundation">Foundation</option>
                  <option value="implementation">Implementation</option>
                  <option value="trade-off">Trade-offs</option>
                </select>
                <ChevronDown />
              </div>
            </label>
            <hr />
            <Toggle
              label="Clarify date differences"
              value={f.dates}
              change={(v) => set("dates", v)}
            />
            <Toggle
              label="Save session locally"
              value={f.save}
              change={(v) => set("save", v)}
            />
            {f.save && (
              <p className="hint">
                Answers and excerpts are saved as plain text on this PC.
              </p>
            )}
            <button className="primary full" type="submit">
              Start interview <ArrowRight />
            </button>
            <div className="privacy">
              <LockKeyhole size={14} />
              Local inference ·{" "}
              {f.github && !f.sample
                ? "GitHub uses internet"
                : "Private session"}
            </div>
          </div>
        </aside>
      </div>
    </form>
  );
}
