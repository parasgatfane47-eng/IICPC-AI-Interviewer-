import React from "react";

export function Insights({ a }) {
  if (!a.checked_facts)
    return (
      <p>
        Legacy report. Restart the backend and start a new session for the
        latest assessment.
      </p>
    );
  const f = a.checked_facts;
  return (
    <>
      <p>
        Coverage gives half credit for partial answers. Clear topics count only
        the latest assessed reply per topic.
      </p>
      <h3>Technical evidence</h3>
      <p>
        {f.total ? (
          <>
            <strong>
              {f.consistent}/{f.total} checked claims consistent ({f.percent}%)
            </strong>{" "}
            · {f.disputed} disputed
            {f.conditional
              ? " · " + f.conditional + " rely on stated assumptions"
              : ""}
          </>
        ) : (
          "No claims matched a deterministic check."
        )}
      </p>
      <p>
        Checks use reference rules and supported code patterns on the latest
        replies. Other statements remain unverified. This is a practice review,
        not a hiring score.
      </p>
      {a.similar_answers.map((x) => (
        <p key={x.turn}>
          Q{x.turn} closely resembles Q{x.previous}. Check whether the answer
          addresses the new question.
        </p>
      ))}
      {[
        ["Strengths", a.strengths],
        ["Practice priorities", a.practice],
      ].map(([title, items]) => (
        <div key={title} className="insight">
          <h3>{title}</h3>
          {items.length ? (
            items.map((x) => (
              <p key={x.turn}>
                <b>
                  Q{x.turn} · {x.topic}
                </b>{" "}
                — {x.text}
              </p>
            ))
          ) : (
            <p>None recorded.</p>
          )}
        </div>
      ))}
    </>
  );
}

export function Evidence({ row }) {
  const snippets = new Map();
  const checks = row.checks || [];
  return (
    <>
      <b>
        Technical review ·{" "}
        {row.technical ||
          (checks.length ? "Source comparison" : "No reference check")}
      </b>
      {row.concepts?.map((fact, i) => (
        <div className="claim" key={i}>
          <b>{fact.status}</b> · {fact.excerpt}
          <div>{fact.reason}</div>
          {fact.reference && <small>{fact.reference}</small>}
        </div>
      ))}
      {checks.map((c, i) => {
        const quote = c.retrieval?.quote || c.quote;
        const key = JSON.stringify([c.url || c.retrieval?.url, quote]);
        if (quote && !snippets.has(key))
          snippets.set(key, {
            quote,
            number: snippets.size + 1,
            url: c.url || c.retrieval?.url,
          });
        return (
          <div className="claim" key={i}>
            <b>{c.status}</b> · {c.text}
            <div>
              {c.reason || c.route} {c.assumption}
              {quote && " · Excerpt " + snippets.get(key).number}
            </div>
          </div>
        );
      })}
      {[...snippets.values()].map((x) => (
        <div className="source" key={x.number}>
          <b>Excerpt {x.number}</b> · {x.url || "Sampled code"}
          <pre>{x.quote}</pre>
        </div>
      ))}
    </>
  );
}
