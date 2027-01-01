"""Report a correction only for the same statically identified fact and source."""
from collections import Counter


def calibrate(report, state):
    rows = state["rows"]
    conflicts = []
    counts = Counter()
    review = {}
    for row in rows:
        if row["kind"] != "code" or row["label"] in {"skipped", "declined"}:
            continue
        n = row["turn"]
        checks = row["checks"]
        if not checks and n not in report["no_claim_turns"]:
            review[n] = {"No verifiable claim"}
        for c in checks:
            status = c["status"]
            counts[status] += 1
            fact = c.get("fact")
            key = (row["id"], c.get("url"), fact)
            if status == "Possible conflict":
                conflicts.append(dict(turn=n, claim=c["text"], key=key, corrected_at=None))
            elif status == "Possible support" and fact:
                # A contradictory answer cannot serve as its own correction.
                if any(x.get("fact")==fact and x["status"]=="Possible conflict" for x in checks):
                    continue
                for issue in conflicts:
                    if issue["key"] == key and issue["turn"] < n and not issue["corrected_at"]:
                        issue.update(corrected_at=n, correction=c["text"])
            elif status != "Possible support":
                review.setdefault(n,set()).add(status)
    for issue in conflicts:
        _, issue["source"], issue["fact"] = issue.pop("key")
        if issue["corrected_at"] is None:
            review.setdefault(issue["turn"],set()).add("Possible conflict")
    report["conflicts"] = conflicts
    report["corrections"] = []
    for n in sorted({x["turn"] for x in conflicts}):
        group = [x for x in conflicts if x["turn"]==n]
        fixed = [x["corrected_at"] for x in group if x["corrected_at"]]
        status = "resolved" if len(fixed)==len(group) else "partially resolved" if fixed else "unresolved"
        report["corrections"].append(dict(turn=n,status=status,corrected_at=sorted(set(fixed)),
                                           resolved=len(fixed),total=len(group)))
    report["code_review"] = [dict(turn=n,reasons=sorted(review[n])) for n in sorted(review)]
    report["code_review_turns"] = sorted(review)
    flags = set(review) | {r["turn"] for r in rows if r["label"]=="unassessed"}
    report["review_turns"] = sorted(flags)
    for t in report["topics"]:
        t["flags"] = sorted(flags.intersection(t["turns"]))
    report["claim_counts_including_history"] = dict(counts)
    report["technical_status"] = ("Review required" if review else
        "Consistent after correction" if conflicts else
        "Consistent with sampled code" if counts["Possible support"] else "No supported code claims")
    report["turns_used"] = len(rows)
    report["turn_limit"] = state["limit"]
    report["planned_topics"] = len({t["id"] for t in state["plan"] if t["kind"]!="clarification"})
    report["first_try_clear"] = sum(
        next(r for r in rows if r["turn"]==t["turns"][0])["label"]=="clear"
        for t in report["topics"])
    report["clarity_percent"] = report["coverage_percent"]
    verdict = report["coverage_verdict"]
    if review:
        verdict = "Manual code review needed"
    elif flags:
        verdict = "Manual review needed"
    elif report["assessed_topics"] < 3 or report["clarity_percent"] is None:
        verdict = "Insufficient evidence"
    elif state.get("ended")=="candidate" and len(rows)<state["limit"]:
        verdict = "Incomplete interview"
    elif conflicts:
        verdict = "Corrected after follow-up"
    report["verdict"] = verdict
    report["basis"] = ("Clarity uses the latest assessed answer per topic. First attempts, later corrections "
                       "and unresolved claims are separate. Code evidence is provisional. "
                       "No hiring score, authorship or independent mastery is inferred.")
    return report
