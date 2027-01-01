import React, { useState } from "react";
import { ArrowRight, Pause, Square, RotateCcw } from "lucide-react";
import { api, modeName } from "./api";

export function Notes({ notes }) {
  return (
    <div className="notes">
      {Object.entries(notes || {})
        .filter(([, v]) => v.length)
        .map(([key, rows]) => (
          <details key={key} open={key === "alerts" || key === "contradicted"}>
            <summary>
              {key} · {rows.length}
            </summary>
            {rows.map((n, i) => (
              <article key={i}>
                <strong>
                  Q{n.turn} · {n.text}
                </strong>
                <p>{n.quote}</p>
                <small>
                  {n.source} {n.reason}
                </small>
              </article>
            ))}
          </details>
        ))}
    </div>
  );
}

export default function Session({ item, s, task, go, update }) {
  const [answer, setAnswer] = useState("");
  const [custom, setCustom] = useState(false);
  const [question, setQuestion] = useState(s.question.question);
  const [end, setEnd] = useState(false);
  const q = s.question,
    co = item.co;
  function submit(text) {
    task(co ? "Assessing reply" : "Preparing feedback", async () => {
      const body = { session_id: item.id, revision: s.revision, answer: text };
      const next = co
        ? await api("/copilot/record", {
            ...body,
            question,
            context: custom ? "custom" : "current",
          })
        : await api("/interview/answer", body);
      setQuestion(next.question?.question || "");
      setCustom(false);
      setAnswer("");
      await update(item, next);
    });
  }
  const replyReady = answer.trim() && (!co || question.trim());
  return (
    <>
      <div className="heading">
        <div>
          <div className="eyebrow">
            {modeName(co)} · {s.model_mode}
          </div>
          <h1>{item.name}</h1>
        </div>
        <div className="actions">
          <button className="secondary" onClick={() => go("History")}>
            <Pause />
            Pause
          </button>
          <button className="secondary" onClick={() => setEnd(true)}>
            <Square />
            End
          </button>
        </div>
      </div>
      <div className="columns">
        <div className="stack">
          <section className="panel">
            <div className="spread">
              <span className="eyebrow">
                Question {s.answered + 1}
                {item.limit ? " / " + item.limit : ""}
              </span>
              <span className="tag">{q.depth ? "Follow-up" : q.kind}</span>
            </div>
            <progress value={s.answered + 1} max={item.limit || 10} />
            <h2>{q.subject}</h2>
            {q.code && !custom && (
              <>
                <small>
                  {q.code.path} · line {q.code.start}
                </small>
                <pre>
                  {q.code.code
                    .split("\n")
                    .map((v, i) => i + q.code.start + "  " + v)
                    .join("\n")}
                </pre>
              </>
            )}
            {co ? (
              <>
                <div className="actions">
                  <button
                    className={"segment " + (!custom ? "chosen" : "")}
                    onClick={() => {
                      setCustom(false);
                      setQuestion(q.question);
                    }}
                  >
                    Suggested question
                  </button>
                  <button
                    className={"segment " + (custom ? "chosen" : "")}
                    onClick={() => {
                      setCustom(true);
                      setQuestion("");
                    }}
                  >
                    New topic
                  </button>
                </div>
                <label>
                  {custom
                    ? "Independent question"
                    : "Question to ask · editable"}
                  <input
                    className="edit"
                    maxLength={800}
                    value={question}
                    onChange={(e) => setQuestion(e.target.value)}
                  />
                </label>
                <div className="prompt">
                  {question || "Type a question about a different topic."}
                </div>
                {!custom && <p>{q.reason}</p>}
              </>
            ) : (
              <div className="prompt">{q.question}</div>
            )}
            {s.message && s.message !== q.question && !s.confirm_exit && (
              <p>{s.message}</p>
            )}
            {!co && (
              <div className="actions">
                {["Clarify", "Simplify", "Skip"].map((x) => (
                  <button
                    className="segment"
                    key={x}
                    onClick={() => submit("/" + x.toLowerCase())}
                  >
                    {x}
                  </button>
                ))}
              </div>
            )}
            <label>
              {co ? "Candidate’s answer" : "Your answer"}
              <textarea
                rows="6"
                maxLength={3000}
                value={answer}
                onChange={(e) => setAnswer(e.target.value)}
                placeholder={
                  co
                    ? "Enter what the candidate said…"
                    : "Type your response here…"
                }
              />
            </label>
            <div className="spread">
              <small>{answer.length} / 3000</small>
              <button
                className="primary"
                disabled={!replyReady}
                onClick={() => submit(answer)}
              >
                {co ? "Record answer" : "Submit answer"}
                <ArrowRight />
              </button>
            </div>
          </section>
        </div>
        <div className="stack">
          {s.feedback && (
            <div className="panel">
              <h2>Last answer</h2>
              <b>
                {s.feedback.label} · {s.feedback.technical}
              </b>
              <p>{s.feedback.assessment}</p>
              {s.feedback.follow_up && (
                <p>Follow-up · {s.feedback.follow_up}</p>
              )}
            </div>
          )}
          <section className="panel">
            <h2>{co ? "Live notes" : "Session details"}</h2>
            <p>{s.answered} turns recorded</p>
            {co && <Notes notes={s.notes} />}
            <p>
              {item.save
                ? "Saved on this PC"
                : "In memory until the server stops"}
              . Pausing discards unsent text.
            </p>
            <small>Session ID · {item.id}</small>
            <button className="segment" onClick={() => go("History")}>
              <RotateCcw size={13} /> History
            </button>
          </section>
        </div>
      </div>
      {(end || s.confirm_exit) && (
        <div className="overlay">
          <div role="dialog" aria-modal="true" className="panel">
            <h2>End this interview?</h2>
            <p>
              Submitted answers will be included in the report. You cannot
              resume after ending.
            </p>
            <div className="actions">
              <button
                className="secondary"
                onClick={() => (s.confirm_exit ? submit("no") : setEnd(false))}
              >
                Continue
              </button>
              <button
                className="primary"
                onClick={() =>
                  task("Finishing interview", async () =>
                    update(
                      item,
                      await api("/interview/end", { session_id: item.id }),
                    ),
                  )
                }
              >
                End interview
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
