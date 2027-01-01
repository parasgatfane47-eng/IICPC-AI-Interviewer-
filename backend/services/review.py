"""Practice feedback. Never execute supplied source or infer expertise from fluency."""
import re
from difflib import SequenceMatcher


def repetition(answer, rows):
    words = re.findall(r"\w+|[!=<>]+", answer.casefold())
    if len(words) < 12:
        return
    for row in reversed(rows):
        if row.get("intent") != "substantive":
            continue
        old = re.findall(r"\w+|[!=<>]+", row["answer"].casefold())
        if words == old:
            return row["turn"]
        # Flag close paraphrases for review only. A single changed word may be a correction.
        if 30 <= len(words) <= 500 and abs(len(old)-len(words)) < len(words)*.1:
            if SequenceMatcher(None, old, words).ratio() >= .94:
                return row["turn"]


def refine(topic, question, answer, rows, result):
    if result.get("intent") != "substantive" or result["label"] not in ("clear","partial","unclear"):
        return
    previous = repetition(answer, rows)
    if previous:
        result["similar_to"] = previous
        earlier = next(r for r in rows if r["turn"] == previous)
        asks_application = re.search(r"\b(?:did you apply|have you applied|put into practice|used in practice)\b",question,re.I)
        action = re.search(r"\b(?:i|we)\s+(?:also |then |have )?(?:used|applied|wrote|built|tested|verified|ran|implemented|sent|checked|created|added|designed|automated)\b",answer,re.I)
        hypothetical = re.search(r"\b(?:i|we)(?:[’']d| would| could)\b",answer,re.I)
        if (earlier["question"] != question and asks_application and hypothetical and not action
                and not result.get("concepts") and not result.get("checks") and result.get("technical")!="model concern"):
            if result["label"]=="clear":
                result["label"]="partial"
            result["missing"]=["an example of applying the skill"]
            result["tip"]=f"Q{previous} described a plan. Give an example of what you actually tried and observed."
            result["probe"]=f"What is one thing you applied from {topic['name']}, and what happened?"
    code = (topic.get("code") or {}).get("code","")
    if not code or any(c["status"] == "Possible conflict" for c in result["checks"]):
        return
    q, a = question.casefold(), answer.casefold()
    sql = re.search(r"on\s+conflict\s*\([^)]+\)\s*do\s+nothing", code, re.I)
    count = re.search(r"return\s+\w+\.rowcount\s*==\s*1\b", code)
    if not (sql and count):
        return
    if re.search(r"\b(?:tests?|testing|why choose|alternative|trade.off|would you change)\b",q):
        return
    missing = []
    asks_return = re.search(r"return|rowcount|row count|boolean",q)
    asks_insert = re.search(r"duplicat|conflict|insert|already|prevent",q)
    broad = re.search(r"what does|walk through|trace|how does|how .*function|explain how",q)
    if (asks_insert or (broad and not asks_return)) and not re.search(
            r"do nothing|skip\w*|ignor\w*|no (?:new )?(?:row|record|insert)|(?:not|never|doesn.t|won.t|without) (?:be )?(?:add|insert)|nothing is (?:added|inserted)",a):
        missing.append("what happens to the INSERT on a matching conflict")
    if (asks_return or (broad and "function" in q) or (broad and not asks_insert)) and not re.search(
            r"rowcount|row count|affected rows|rows? (?:affected|inserted)|\b(?:true|false)\b",a):
        missing.append("how the affected row count determines the return value")
    if not missing:
        return
    result["missing"] = missing
    if result["label"] == "clear":
        result["label"] = "partial"
    prefix = f"Similar to Q{previous}. " if previous else ""
    result["tip"] = prefix + "Trace " + " and ".join(missing) + " in the displayed code."
    result["probe"] = ("For an existing key, what happens to the INSERT and what does the function return?"
                       if len(missing)==2 else
                       "For an existing key, what happens to the INSERT?" if "INSERT" in missing[0] else
                       "How does rowcount determine the return value for an existing key?")


def finish(report, rows):
    # Use only the latest assessed reply per topic. Keep historical disputes visible separately.
    latest = {}
    for row in rows:
        if row["label"] in {"clear","partial","unclear"}:
            latest[row["id"]] = row
    strengths, practice = [], []
    supported = disputed = unknown = conditional = 0
    for r in latest.values():
        n = r["turn"]
        checks = r.get("checks",[])
        facts = r.get("concepts",[])
        yes = sum(c["status"]=="consistent" for c in facts)
        no = sum(c["status"]=="disputed" for c in facts)
        for c in checks:
            if c.get("fact") and c["status"] in ("Possible support","Possible conflict"):
                conditional += bool(c.get("assumption"))
                yes += c["status"]=="Possible support"
                no += c["status"]=="Possible conflict"
            else:
                unknown += 1
        supported += yes
        disputed += no
        if not facts and not checks:
            unknown += 1
        good = r["label"]=="clear" and n not in report["review_turns"]
        tip = r["tip"]
        if good and not checks and not facts:
            if re.search(r"\b(?:pytest|tested|verified|confirmed|asserted)\b", r["answer"], re.I):
                tip = "You described how you tested the behavior. Keep the expected result explicit."
            elif re.search(r"\b(?:so that|so I|because|independently|easier to)\b", r["answer"], re.I):
                tip = "You connected a design decision to its practical benefit."
        if n in report["review_turns"] and not r.get("missing") and r["label"]=="clear":
            tip = "Check the flagged statements against the source and explain the observed result."
        if good and any(g["id"]==r["id"] and g["recovered"] for g in report["topics"]):
            tip = "Recovered after a follow-up. " + tip
        (strengths if good else practice).append(dict(turn=n, topic=r["topic"], text=tip))
    clear = sum(r["label"]=="clear" for r in latest.values())
    total = len(latest)
    checked = supported + disputed
    verdict = report["coverage_verdict"]
    if report["verdict"] in {"Incomplete interview","Insufficient evidence"} or total < 3:
        verdict = report["verdict"] if total >= 3 else "Insufficient evidence"
    elif report["manipulation_flags"] or report["concept_review_turns"] or any(
            not c["corrected_at"] for c in report["conflicts"]):
        verdict = "Review flagged answers"
    elif practice or report["review_turns"]:
        verdict = f"{clear} of {total} topics clear · Targeted practice"
    report.update(practice_verdict=verdict, strengths=strengths, practice=practice,
                  clear_topics=clear, clear_percent=round(100*clear/total,1) if total else None,
                  checked_facts=dict(conditional=conditional,consistent=supported, disputed=disputed, total=checked,
                                     percent=round(100*supported/checked,1) if checked else None),
                  unchecked_items=unknown,
                  similar_answers=[dict(turn=r["turn"],previous=r["similar_to"]) for r in rows if r.get("similar_to")])
    return report
