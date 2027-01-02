import React, { useEffect, useState } from "react";
import {
  ArrowRight,
  BookOpen,
  Bot,
  Check,
  Download,
  FileText,
  Play,
  Trash2,
  Users,
} from "lucide-react";
import { api, download } from "./api";
import "./competition.css";

const name = (id) => "Candidate " + id.split("_")[1];
const mode = (id) => (id === "copilot" ? "Copilot" : "AI-only");
const engine = (s) => (s.evaluator === "qwen" ? "Local Qwen" : "Rules");
const timestamp = (row) => new Date(row.updated).toLocaleString();
const categories = {
  verified: "Verified",
  supported: "Provisional support",
  review: "Possible conflicts",
  contradicted: "Open conflicts",
  resolved: "Resolved",
  unclear: "Unclear",
};
const titles = {
  ownership: "Ownership",
  understanding: "Understanding",
  design_reasoning: "Design reasoning",
};

function Evidence({ source }) {
  if (!source) return null;
  if (source.type === "commit")
    return (
      <div className="gitQuote">
        <strong>
          {source.repo} · {source.commit.slice(0, 10)}
        </strong>
        <p>{source.subject}</p>
      </div>
    );
  return (
    <div className="snippet">
      <div>
        {source.repo} / {source.path} · L{source.start_line}
        {source.end_line > source.start_line ? "–" + source.end_line : ""}
      </div>
      <pre>
        {source.lines.map((line, i) => {
          const n = source.first + i;
          return (
            <span
              key={n}
              className={
                n >= source.start_line && n <= source.end_line
                  ? "focusLine"
                  : ""
              }
            >
              <i>{n}</i>
              {line}
              {"\n"}
            </span>
          );
        })}
      </pre>
    </div>
  );
}

function Notes({ session }) {
  return (
    <section className="panel compNotes">
      <h2>
        <BookOpen /> Live notes
      </h2>
      {!session.turns.length && (
        <p>
          Each reply adds a note. Open it to inspect the answer and any source
          match.
        </p>
      )}
      {Object.entries(categories).map(([key, title]) => {
        const items = session.notes[key];
        if (!items || (!items.length && ["review", "supported"].includes(key)))
          return null;
        return (
          <div className={"noteList " + key} key={key}>
            <div className="spread">
              <strong>{title}</strong>
              <b>{items.length}</b>
            </div>
            {items.map((note) => {
              const quotes = note.evidence.filter((e) => e.type === "answer");
              return (
                <details key={note.text}>
                  <summary>{note.text}</summary>
                  {quotes.map((q) => (
                    <p key={q.turn}>
                      Q{q.turn} · {q.quote}
                    </p>
                  ))}
                  <Evidence
                    source={session.turns[quotes[0]?.turn - 1]?.source}
                  />
                </details>
              );
            })}
          </div>
        );
      })}
    </section>
  );
}

function Brief({ session }) {
  return (
    <section className="panel">
      <h2>
        <FileText /> Interview brief
      </h2>
      {session.brief.projects.map((project) => (
        <details key={project.repo}>
          <summary>
            {project.name} · Build {project.build_status}
          </summary>
          <p>{project.overview}</p>
          <p>{project.relevance}</p>
          {project.build_issue && <p>{project.build_issue}</p>}
          <ul>
            {project.claims.map((c, i) => (
              <li key={i}>
                {c.claim}
                <p>{c.review}</p>
                {c.evidence.filter(e => e.type === "code").map((e, index) => (
                  <small key={index}>{e.path} · lines {e.start_line}–{e.end_line}</small>
                ))}
              </li>
            ))}
          </ul>
        </details>
      ))}
      <details>
        <summary>Shared job description</summary>
        <p className="jobText">{session.job}</p>
      </details>
    </section>
  );
}

function Question({ session, advance }) {
  const suggestion = session.suggestion;
  const human = session.mode === "copilot";
  const [question, setQuestion] = useState(suggestion.question);
  const [answer, setAnswer] = useState("");
  const [asking, setAsking] = useState(!human);
  function submit(e) {
    e.preventDefault();
    if (!asking) return setAsking(true);
    if (answer.trim() === "/end") return finish();
    advance({
      action: "answer",
      answer,
      question: human ? question.trim() : null,
    });
  }
  function finish() {
    if (
      answer.trim() &&
      answer.trim() !== "/end" &&
      !window.confirm("Finish without recording the current draft?")
    )
      return;
    advance({ action: "end" });
  }
  return (
    <form className="panel" onSubmit={submit}>
      <div className="spread">
        <span className="compTag">
          Question {session.turns.length + 1} of 10
        </span>
        <small>
          {suggestion.probe ? "Follow-up" : suggestion.project || "General"}
        </small>
      </div>
      <progress value={session.turns.length + 1} max="10" />
      {!asking ? (
        <>
          <label>
            Suggested question
            <textarea
              maxLength={1500}
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
            />
          </label>
          <p>{suggestion.reason}</p>
          <p>
            Edit or replace the suggestion. Include the project name to connect
            an answer to its repository.
          </p>
          <div className="actions">
            <button className="primary" disabled={!question.trim()}>
              Ask question <ArrowRight />
            </button>
            <button
              type="button"
              className="secondary"
              onClick={() => setQuestion(suggestion.question)}
            >
              Reset suggestion
            </button>
          </div>
        </>
      ) : (
        <>
          <h2 className="compQuestion">{question}</h2>
          {human && (
            <button
              type="button"
              className="textBtn"
              onClick={() => setAsking(false)}
            >
              Edit question
            </button>
          )}
          <label>
            Candidate answer
            <textarea
              rows={5}
              placeholder="Describe the operation and its result…"
              value={answer}
              maxLength={4000}
              onChange={(e) => setAnswer(e.target.value)}
            />
          </label>
          <div className="actions">
            <button className="primary" disabled={!answer.trim()}>
              Submit answer <ArrowRight />
            </button>
          </div>
        </>
      )}
      <button className="endLink" type="button" onClick={finish}>
        End interview
      </button>
    </form>
  );
}

function Assessment({ session }) {
  const report = session.report;
  function rating(title, entry) {
    const quotes = entry.evidence
      .filter((e) => e.type === "answer")
      .map((e) => "Q" + e.turn);
    return (
      <div className="spread compRating" key={title}>
        <span>
          {title} <small>{quotes.join(", ")}</small>
        </span>
        <b>{entry.level ? "Level " + entry.level : "Unrated"}</b>
      </div>
    );
  }
  return (
    <section className="panel">
      <span className="compTag">Provisional authorship verdict</span>
      <h2 className="verdictTitle">{report.verdict}</h2>
      <p>{report.summary}</p>
      {report.projects.map((p) => (
        <div className="compRating" key={p.repo}>
          <div className="spread"><span>{p.name}</span><b>{p.verdict}</b></div>
          {p.reason && <p>{p.reason}</p>}
          {p.evidence.map((e, i) => (
            <div key={i}><small>
              {e.type === "answer" ? "Q" + e.turn + " · " + e.quote :
                e.type === "code" ? e.path + " · lines " + e.start_line + "–" + e.end_line :
                e.type === "commit" ? "Revision " + e.commit.slice(0, 10) : e.type}
            </small></div>
          ))}
        </div>
      ))}
      <details>
        <summary>How the evaluator reached this result</summary>
        {report.heuristics.map((h, i) => (
          <div key={i}>
            <h4>{h.name} · {String(h.raw_value)}</h4>
            <p>{h.threshold}</p>
            <p>{h.verdict}</p>
            <small>{h.source}</small>
          </div>
        ))}
      </details>
      <h3>Skill levels</h3>
      {Object.entries(report.skills).map(([k, v]) => rating(titles[k], v))}
      <details>
        <summary>Job fit by requirement</summary>
        {report.job_fit.map((r) => rating(r.requirement, r))}
      </details>
      <p>
        Levels reflect descriptions, implementation, trade-offs and adaptation.
        Review the cited answers before relying on a rating.
      </p>
      <button
        className="secondary exportSession"
        onClick={() => download(session, session.candidate + "-" + session.id)}
      >
        <Download /> Download report
      </button>
    </section>
  );
}

function Transcript({ turns }) {
  if (!turns.length) return null;
  return (
    <section className="panel">
      <h2>Answer review</h2>
      {turns
        .map((t, i) => (
          <details key={i} open={i === turns.length - 1}>
            <summary>
              Q{i + 1} · {t.question}
            </summary>
            <blockquote>{t.answer}</blockquote>
            {t.feedback.engine && (
              <strong>
                {t.feedback.engine === "qwen"
                  ? "Qwen · " + t.feedback.label
                  : t.feedback.engine === "retrieval" ? "Source found · manual review" : "Rule check"}
                {t.feedback.level
                  ? " · Level " + t.feedback.level
                  : " · Unrated"}
              </strong>
            )}
            <p>{t.feedback.assessment}</p>
            <Evidence source={t.source} />
          </details>
        ))
        .reverse()}
    </section>
  );
}

function Board({ sessions, open, task }) {
  const groups = {};
  for (const s of sessions) {
    if (s.ended && s.count) (groups[s.candidate] ??= []).push(s);
  }
  const [chosen, choose] = useState(() =>
    Object.fromEntries(
      Object.entries(groups).map(([id, list]) => [id, list[0].id]),
    ),
  );
  const [result, show] = useState(null);
  const selected = Object.values(chosen).filter(Boolean);
  function compare() {
    task("Comparing completed reports", async () =>
      show(await api("/competition/rank", { sessions: selected })),
    );
  }
  return (
    <div className="columns">
      <section className="panel">
        <h2>Candidate ranking</h2>
        <p>
          Compare completed interviews for the same Software Engineering Intern
          role. Select one report per candidate.
        </p>
        {Object.entries(groups)
          .sort()
          .map(([id, list]) => (
            <label key={id}>
              {name(id)}
              <select
                value={chosen[id]}
                onChange={(e) => {
                  choose({ ...chosen, [id]: e.target.value });
                  show(null);
                }}
              >
                <option value="">Exclude</option>
                {list.map((s) => (
                  <option value={s.id} key={s.id}>
                    {timestamp(s)} · {mode(s.mode)} · {engine(s)} · {s.count}{" "}
                    replies
                  </option>
                ))}
              </select>
            </label>
          ))}
        {selected.length < 2 && (
          <p>
            Finish interviews with at least two different candidates to compare
            them.
          </p>
        )}
        <div className="actions">
          <button
            className="primary"
            disabled={selected.length < 2}
            onClick={compare}
          >
            Compare reports
          </button>
        </div>
      </section>
      <section className="panel">
        <h2>Results</h2>
        <p>
          Required criteria carry double weight. Scores include an authorship
          adjustment. Equal scores share a rank. Review close scores against the cited answers.
          Local model judgments can vary between this app and Docker.
        </p>
        {new Set(sessions.filter((s) => selected.includes(s.id)).map(engine))
          .size > 1 && (
          <p>
            These reports use different evaluators. Choose matching evaluators
            for a consistent comparison.
          </p>
        )}
        {result?.ranking.map((r) => (
          <div className="boardRow" key={r.candidate}>
            <div className="spread">
              <button
                className="textBtn"
                onClick={() => open(chosen[r.candidate])}
              >
                #{result.ranking.findIndex((row) => row.score === r.score) + 1}{" "}
                · {name(r.candidate)}
              </button>
              <strong>{r.score} pts</strong>
            </div>
            <p>{r.reason}</p>
          </div>
        ))}
        {result && (
          <button
            className="secondary exportSession"
            onClick={() =>
              download({ reports: chosen, ...result }, "competition-ranking")
            }
          >
            <Download /> Download ranking
          </button>
        )}
      </section>
    </div>
  );
}

export default function Competition({ task }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [tab, setTab] = useState("Start");
  const [candidate, choose] = useState("candidate_01");
  const [type, setType] = useState("ai_only");
  const [evaluator, setEvaluator] = useState("rules");
  const [session, setSession] = useState(null);
  async function refresh() {
    try {
      setError("");
      setData(await api("/competition"));
    } catch (e) {
      setError(e.message);
    }
  }
  useEffect(() => {
    refresh();
  }, []);
  function show(s) {
    setSession(s);
    window.scrollTo(0, 0);
  }
  function open(id) {
    task("Opening interview", async () =>
      show(await api("/competition/session/" + id)),
    );
  }
  function begin() {
    task(evaluator === "qwen" ? "Loading Qwen and preparing repositories" : "Preparing repositories", async () =>
      show(
        await api("/competition/start", { candidate, mode: type, evaluator }),
      ),
    );
  }
  function advance(input) {
    task(
      input.action === "end"
        ? "Preparing report"
        : session.evaluator === "qwen"
          ? "Checking sources with local Qwen"
          : "Checking the answer",
      async () => {
        show(
          await api("/competition/session/" + session.id, {
            ...input,
            revision: session.revision,
          }),
        );
      },
    );
  }
  function back(next) {
    setSession(null);
    setTab(next);
    setData(null);
    refresh();
    window.scrollTo(0, 0);
  }
  function remove(id) {
    if (window.confirm("Delete this competition interview and its report?"))
      task("Removing interview", async () => {
        await api("/competition/session/" + id, null, "DELETE");
        await refresh();
      });
  }
  if (error)
    return (
      <div className="panel">
        <p>{error}</p>

        <button className="secondary" onClick={refresh}>
          Retry
        </button>
      </div>
    );
  if (!data) return <p>Loading competition profiles…</p>;
  if (session)
    return (
      <div className="competition">
        <div className="heading">
          <div>
            <h1>{name(session.candidate)}</h1>
            <p>
              {mode(session.mode)} · {engine(session)} · {session.turns.length}{" "}
              replies · {session.ended ? "Final report" : "Saved locally"}
            </p>
          </div>
          <div className="actions">
            <button className="secondary" onClick={() => back("Sessions")}>
              {session.ended ? "All sessions" : "Pause & return"}
            </button>
            {session.ended && (
              <button className="primary" onClick={() => back("Ranking")}>
                Ranking
              </button>
            )}
          </div>
        </div>
        <div className="columns">
          <div className="stack">
            {session.report ? (
              <Assessment session={session} />
            ) : (
              <Question
                key={session.revision}
                session={session}
                advance={advance}
              />
            )}
            <Transcript turns={session.turns} />
          </div>
          <div className="stack">
            <Notes session={session} />
            <Brief session={session} />
          </div>
        </div>
      </div>
    );
  return (
    <div className="competition">
      <div className="heading">
        <div>
          <h1>Competition</h1>
          <p>Software Engineering Intern · Competition engine</p>
        </div>
        <div className="compTabs">
          {["Start", "Sessions", "Ranking"].map((k) => (
            <button key={k} aria-pressed={tab === k} onClick={() => setTab(k)}>
              {k}
            </button>
          ))}
        </div>
      </div>
      {tab === "Start" && (
        <div className="columns">
          <section className="panel">
            <h2>Choose a candidate</h2>
            <div className="pair">
              {data.profiles.map((p) => (
                <button
                  key={p.id}
                  className="compCard"
                  aria-pressed={candidate === p.id}
                  onClick={() => choose(p.id)}
                >
                  <span className="spread">
                    <strong>{name(p.id)}</strong>
                    {candidate === p.id && <Check size={17} />}
                  </span>
                  <span>{p.projects.join(" · ")}</span>
                </button>
              ))}
            </div>
          </section>
          <section className="panel">
            <h2>Interview mode</h2>
            {[
              [Bot, "ai_only", "The evaluator asks questions and follow-ups."],
              [
                Users,
                "copilot",
                "Review, edit or replace each suggested question.",
              ],
            ].map(([Icon, id, desc]) => (
              <button
                key={id}
                className="compCard choice"
                aria-pressed={type === id}
                onClick={() => setType(id)}
              >
                <strong>
                  <Icon size={18} /> {mode(id)}
                </strong>
                <span>{desc}</span>
              </button>
            ))}
            {data.qwen ? (
              <>
                <label>
                  Answer evaluator
                  <select
                    value={evaluator}
                    onChange={(e) => setEvaluator(e.target.value)}
                  >
                    <option value="rules">Rules only</option>
                    <option value="qwen">Local Qwen + rules (competition)</option>
                  </select>
                </label>
                <p>
                  {evaluator === "qwen"
                    ? data.qwen +
                      " via Ollama. Exact code and Git checks run first. Starting the session loads the model on this computer."
                    : "Fast checks using code, Git history and language patterns."}
                </p>
              </>
            ) : null}
            <button className="primary beginCompetition" onClick={begin}>
              <Play size={16} /> Start interview
            </button>
            <p>
              Up to 10 questions. Submitted replies and reports are saved on
              this computer.
            </p>
          </section>
        </div>
      )}
      {tab === "Sessions" && (
        <section className="panel">
          <h2>Competition sessions</h2>
          {!data.sessions.length && <p>Start an interview to save it here.</p>}
          {data.sessions.map((s) => (
            <div key={s.id} className="spread savedRow">
              <div>
                <strong>
                  {name(s.candidate)} · {mode(s.mode)} · {engine(s)}
                </strong>
                <p>
                  {timestamp(s)} · {s.count} replies ·{" "}
                  {s.ended ? "Completed" : "In progress"}
                </p>
              </div>
              <div className="actions">
                <button className="secondary" onClick={() => open(s.id)}>
                  {s.ended ? "View report" : "Resume"}
                </button>
                <button
                  className="icon"
                  aria-label={"Delete " + name(s.candidate)}
                  onClick={() => remove(s.id)}
                >
                  <Trash2 />
                </button>
              </div>
            </div>
          ))}
        </section>
      )}
      {tab === "Ranking" && (
        <Board sessions={data.sessions} task={task} open={open} />
      )}
    </div>
  );
}
