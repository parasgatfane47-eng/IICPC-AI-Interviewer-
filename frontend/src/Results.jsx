import { Insights, Evidence } from "./Insights";
import React, { useState } from "react";
import {
  Download,
  Printer,
  ArrowRight,
  Trash2,
  History as Clock,
  ChartNoAxesColumn,
} from "lucide-react";
import { api, download, modeName } from "./api";

function Rating({ item, report, task }) {
  const [state, setState] = useState(null);
  const [saved, setSaved] = useState("");
  const sources = report.sources.filter((t) => t.code);
  function rate(e) {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(e.currentTarget));
    for (const k of ["level", "turn", "start_line", "end_line", "topic_id"])
      data[k] = Number(data[k]);
    task("Saving rating", async () => {
      const res = await api("/copilot/rate", {
        ...data,
        session_id: item.id,
        revision: state.revision,
      });
      setState({
        ...state,
        revision: res.revision,
        ratings: { ...state.ratings, [data.requirement]: res.rating },
      });
      setSaved("Saved · " + data.requirement);
    });
  }
  if (!sources.length)
    return <p>Job ratings require linked source excerpts.</p>;
  if (!state)
    return (
      <button
        className="secondary"
        onClick={() =>
          task("Loading ratings", async () =>
            setState(await api("/copilot/state?session_id=" + item.id)),
          )
        }
      >
        Review job requirements
      </button>
    );
  if (!state.requirements.length) return <p>No job requirements available.</p>;
  return (
    <form onSubmit={rate} className="panel">
      <h2>Evidence review</h2>
      {sources.map((t) => (
        <details key={t.id}>
          <summary>
            Source {t.id} · {t.code.path}
          </summary>
          <pre>
            {t.code.code
              .split("\n")
              .map((x, i) => i + t.code.start + "  " + x)
              .join("\n")}
          </pre>
        </details>
      ))}
      <label>
        Requirement
        <select name="requirement">
          {state.requirements.map((r) => (
            <option key={r} value={r}>
              {r} · {state.ratings[r]?.level || "Unrated"}
            </option>
          ))}
        </select>
      </label>
      <label>
        Level
        <select name="level">
          {["What", "How", "Why", "Adapt"].map((x, i) => (
            <option key={x} value={i + 1}>
              {i + 1} · {x}
            </option>
          ))}
        </select>
      </label>
      <div className="pair">
        <label>
          Answer
          <select name="turn">
            {report.replies.map((r) => (
              <option key={r.turn} value={r.turn}>
                Q{r.turn} · {r.topic}
              </option>
            ))}
          </select>
        </label>
        <label>
          Source
          <select name="topic_id">
            {sources.map((t) => (
              <option key={t.id} value={t.id}>
                {t.id} · {t.code.path}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div className="pair">
        {["start_line", "end_line"].map((k) => (
          <label key={k}>
            {k === "start_line" ? "First" : "Last"} line
            <input type="number" min="1" name={k} required />
          </label>
        ))}
      </div>
      <label>
        Exact answer quote
        <input name="quote" required maxLength={1000} />
      </label>
      <label>
        Rationale
        <textarea name="rationale" required maxLength={600} />
      </label>
      <button className="primary">Save rating</button> {saved}
    </form>
  );
}

export function Report({ item, data, task }) {
  const a = data.assessment;
  return (
    <>
      <div className="heading">
        <div>
          <div className="eyebrow">{modeName(item.co)} · Interview report</div>
          <h1>{item.name}</h1>
        </div>
        <div className="actions">
          <button
            className="secondary"
            onClick={() => {
              const closed = [
                ...document.querySelectorAll("details:not([open])"),
              ];
              closed.forEach((d) => (d.open = true));
              window.addEventListener(
                "afterprint",
                () => closed.forEach((d) => (d.open = false)),
                { once: true },
              );
              window.print();
            }}
          >
            <Printer />
            Print / PDF
          </button>
          <button className="secondary" onClick={() => download(data, item.id)}>
            <Download />
            JSON
          </button>
        </div>
      </div>
      <div className="stack review">
        <section className="panel">
          <h2>{a.practice_verdict || a.verdict}</h2>
          <div className="metrics">
            {[
              [a.turns_used + "/" + a.turn_limit, "Turns used"],
              [a.assessed_topics, "Topics assessed"],
              [a.first_try_clear, "Clear first try"],
              [
                a.clear_percent == null ? "—" : a.clear_percent + "%",
                "Clear topics",
              ],
              [
                a.clarity_percent == null ? "—" : a.clarity_percent + "%",
                "Weighted coverage",
              ],
            ].map(([v, k]) => (
              <div key={k}>
                <strong>{v}</strong>
                <p>{k}</p>
              </div>
            ))}
          </div>
          <Insights a={a} />
          <p>Code · {a.technical_status}</p>
          {!!a.review_turns.length && (
            <b>Review turns {a.review_turns.join(", ")}</b>
          )}
          {!!a.manipulation_flags?.length && (
            <p className="warn">
              Possible grading requests · Q{a.manipulation_flags.join(", Q")}
            </p>
          )}
          {a.concept_history?.map((x, i) => (
            <p key={i}>
              Q{x.turn} · {x.fact.replaceAll("_", " ")} ·{" "}
              {x.corrected_at
                ? "Corrected in Q" + x.corrected_at
                : "Needs review"}{" "}
              — {x.reason} {x.corroborated_at && ("Supported in Q" + x.corroborated_at + " · " + x.source)}
            </p>
          ))}
          {a.corrections?.map((x) => (
            <p key={x.turn}>
              Q{x.turn} · {x.status} · {x.resolved}/{x.total} code conflicts
              resolved
            </p>
          ))}
        </section>
        <section className="panel">
          <h2>Conversation</h2>
          {!data.replies.length && <p>No answers recorded.</p>}
          {data.replies.map((r) => (
            <details
              key={r.turn}
              className={r.checks.length ? "turn" : "turn compact"}
            >
              <summary>
                Q{r.turn} · {r.topic} <span className="tag">{r.label}</span>
              </summary>
              <strong>{r.question}</strong>
              <p className="quote">{r.answer || "No answer"}</p>
              <p>{r.tip}</p>
              <Evidence row={r} />
            </details>
          ))}
        </section>
        {item.co && (
          <div className="noPrint">
            <Rating item={item} report={data} task={task} />
          </div>
        )}
      </div>
    </>
  );
}

export function Library({ page, list, open, go, remove, task }) {
  const [id, setId] = useState(""),
    [co, setCo] = useState(false);
  const history = page === "History";
  const rows = list.filter((x) => history || x.done);
  return (
    <>
      <div className="heading">
        <div>
          <h1>{page}</h1>
          <p>
            {history
              ? "Resume interviews or open completed sessions."
              : "Review answers, corrections and technical evidence."}
          </p>
        </div>
        <button className="primary" onClick={() => go("New interview")}>
          New interview <ArrowRight />
        </button>
      </div>
      <section className="panel">
        {!rows.length && (
          <div className="empty">
            <Clock />
            <h2>No {history ? "sessions" : "reports"} yet</h2>
            <p>Interviews started in this browser will appear here.</p>
          </div>
        )}
        {rows.map((x) => (
          <div className="row" key={x.id}>
            <div>
              <strong>{x.name}</strong>
              <p>
                {modeName(x.co)} · {new Date(x.time).toLocaleString()} ·{" "}
                {x.save ? "Saved" : "In memory"}
              </p>
              <small>{x.id}</small>
            </div>
            <div className="actions">
              <button className="secondary" onClick={() => open(x)}>
                {x.done ? "View report" : "Resume"}
                <ArrowRight />
              </button>
              {history && (
                <button
                  className="icon"
                  aria-label={"Delete " + x.name}
                  onClick={() => remove(x)}
                >
                  <Trash2 />
                </button>
              )}
            </div>
          </div>
        ))}
      </section>
      {history && (
        <form
          className="panel import"
          onSubmit={(e) => {
            e.preventDefault();
            open({
              id: id.trim(),
              name: "Imported " + id.slice(0, 8),
              time: Date.now(),
              co,
              save: true,
            });
          }}
        >
          <h2>Open by session ID</h2>
          <p>Use a saved ID from the same local backend and model mode.</p>
          <label>
            Session ID
            <input
              required
              pattern="[a-fA-F0-9\-]{36}"
              value={id}
              onChange={(e) => setId(e.target.value)}
            />
          </label>
          <div className="actions">
            <select
              aria-label="Interview mode"
              value={String(co)}
              onChange={(e) => setCo(e.target.value === "true")}
            >
              <option value="false">AI-only</option>
              <option value="true">Copilot</option>
            </select>
            <button className="secondary">Open session</button>
          </div>
        </form>
      )}
    </>
  );
}

export function Rankings({ list, task }) {
  const [ids, select] = useState([]),
    [result, show] = useState(null);
  const rows = list.filter((x) => x.done);
  function rank() {
    task("Comparing reports", async () =>
      show(
        await api("/ranking/sessions", {
          sessions: Object.fromEntries(
            ids.map((id) => [
              list.find((x) => x.id === id).name + " · " + id.slice(0, 8),
              id,
            ]),
          ),
        }),
      ),
    );
  }
  return (
    <div className="stack">
      <div>
        <h1>Rankings</h1>
        <p>
          Select completed interviews for the same job. Compare fictional and
          personal profiles separately.
        </p>
      </div>
      <div className="panel">
        {rows.length < 2 && (
          <div className="empty">
            <ChartNoAxesColumn />
            <p>Complete at least two interviews to compare candidates.</p>
          </div>
        )}
        {rows.map((r) => (
          <label className="row" key={r.id}>
            <span>
              {r.name} · {r.id.slice(0, 8)}
              <p>
                {modeName(r.co)} · {new Date(r.time).toLocaleString()}
              </p>
            </span>
            <input
              type="checkbox"
              checked={ids.includes(r.id)}
              onChange={(e) => {
                show(null);
                select(
                  e.target.checked
                    ? [...ids, r.id]
                    : ids.filter((i) => i !== r.id),
                );
              }}
            />
          </label>
        ))}
        <button className="primary" disabled={ids.length < 2} onClick={rank}>
          Compare candidates ({ids.length})
        </button>
      </div>
      {result && (
        <section className="panel">
          <h2>{result.fixture ? "Sample ranking" : "Evidence ranking"}</h2>
          <p>
            Missing evidence can lead to ties. Check the report citations before
            relying on the order.
          </p>
          {result.ranking.map((r, i) => (
            <details key={r.candidate} open>
              <summary>
                {i + 1}. {r.candidate}
              </summary>
              <p>{r.reason}</p>
              {r.details.map((d, j) => (
                <p key={j}>
                  {d.requirement} · Level {d.level ?? "unknown"} · Weight{" "}
                  {d.weight}
                </p>
              ))}
            </details>
          ))}
          <button
            className="secondary"
            onClick={() => download(result, "ranking")}
          >
            Download JSON
          </button>
        </section>
      )}
    </div>
  );
}
