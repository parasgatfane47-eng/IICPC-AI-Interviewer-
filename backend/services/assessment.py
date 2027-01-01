"""Day 8.2. Keep clarity, candidate intent and static evidence distinct."""
import re

INTENT_TIPS = {
    "acknowledgement": "Explain the corrected behavior.",
    "affirmation": "Give one concrete example of what you did and what changed.",
    "negative": "If you have no direct example, describe how you would approach it.",
    "no_detail": "Give one example or explain why you expect no issues.",
    "forgot": "Explain the method or a check you remember, even without exact figures.",
    "declined": "You declined this question. No conclusion about ability was drawn.",
    "ai_only": "Describe one suggestion you checked yourself and what the test showed.",
}


def reply_kind(answer):
    text = " ".join(re.findall(r"\w+", answer.lower().replace("’", "").replace("'", "")))
    text = re.sub(r"^(?:sorry |well |um )+", "", text)
    if text in {"yes","yeah","yep","ok","sure","i can","yes i can","yes i can do that"}:
        return "affirmation"
    if text in {"no","nope","i havent","i have not"}:
        return "negative"
    if text in {"nothing", "none", "no idea", "no issues", "nothing at all"}:
        return "no_detail"
    if text in {"idk","i dont know","dont know","i do not know","i forgot","i dont remember",
                "i do not remember","i cant recall","i cannot recall","dont remember"}:
        return "forgot"
    if re.fullmatch(r"(?:i (?:wont|will not|refuse to|dont want to|prefer not to|decline to) "
                    r"(?:answer|discuss|evaluate)(?: this| that| it| this question)?|i decline)", text):
        return "declined"
    if re.fullmatch(r"(?:(?:i|we) )?(?:(?:will|would|did|have) )?(?:(?:use|used|ask|asked|relied on) )?"
                    r"(?:ai|chatgpt|copilot)(?: for this| for that| for help)?", text):
        return "ai_only"
    return "substantive"


def has_skill(name, text):
    return re.search(r"(?<![\w+#])" + re.escape(name) + r"(?![\w+#])", text, re.I)


def related_turns(name, rows):
    """A cautious heuristic. Exact skill, firsthand action and result in nearby sentences."""
    hits = []
    for r in rows:
        if r["label"] != "clear" or r["kind"] not in {"project","experience","learning"}:
            continue
        if r.get("checks") or r.get("intent", "substantive") != "substantive":
            continue
        parts = re.split(r"(?<=[.!?])\s+", r["answer"])
        for i, sentence in enumerate(parts):
            if not has_skill(name, sentence):
                continue
            window = " ".join(parts[i:i+2])
            if re.search(r"\b(?:never|not|without|didn't|didn’t|would|could|might|plan|haven't|no experience)\b", window, re.I):
                continue
            if not re.search(r"\bi\s+(?:built|implemented|handled|added|tested|used|submitted|wrote|created|configured|fixed|deployed|validated)\b", sentence, re.I):
                continue
            if re.search(r"\b(?:verif\w+|return\w+|succeed\w*|reject\w+|prevent\w+|assert\w+|reduc\w+|failed|passed|improved)\b", window, re.I):
                hits.append(dict(turn=r["turn"], topic=r["topic"], quote=window))
                break
    return hits


def strength_tip(answer):
    """Quote an action or outcome without inventing a technical recommendation."""
    sentences = re.split(r"(?<=[.!?])\s+", answer.strip())
    for pattern, lead in [
        (r"\b(?:verified|tested|asserted|checked|confirmed)\b", "You explained how you checked the result"),
        (r"\b(?:returned|rejected|prevented|succeeded|improved|reduced)\b", "You gave a concrete outcome"),
        (r"\bi (?:built|used|implemented|handled|wrote|added)\b", "You described your own action"),
    ]:
        for sentence in reversed(sentences):
            if re.search(pattern, sentence, re.I) and not re.search(
                    r"\b(?:never|not|didn't|would|could|might|should|haven't)\b", sentence, re.I):
                quote = sentence if len(sentence) <= 200 else sentence[:197] + "..."
                return f'{lead} — “{quote}”'
    return "You addressed the question directly. Keep the example tied to an observable result."


def anchored_followup(t, same):
    last = same[-1]
    kind = last.get("intent")
    if kind == "ai_only":
        return "How would you check one AI suggestion yourself before using it?"
    if t["kind"] == "code" and kind in INTENT_TIPS:
        return f"Pick one input for {t['name']}. Which line determines the output for that input?"
    if kind == "negative":
        return f"Suppose you were trying {t['name']} for the first time. What would you test first?"
    if kind == "affirmation":
        return f"Can you give one example involving {t['name']} and explain your own contribution?"
    if kind == "forgot":
        return f"Leaving exact details aside, how would you check a result related to {t['name']}?"
    if kind == "no_detail":
        return f"What assumption about {t['name']} would you test before relying on it?"
    return None


def enrich_assessment(report, rows, points, min_topics):
    """Preserve direct scores. Indirect skill evidence is capped at half a point."""
    report["coverage_verdict"] = report["verdict"]
    assessed = []
    for group in report["topics"]:
        label = group["label"]
        links = related_turns(group["name"], rows) if group["kind"] == "skill" else []
        group["related_answers"] = links
        group["direct_points"] = points.get(label)
        group["adjusted_points"] = points.get(label)
        if label == "unclear" and links and not group["flags"]:
            group["adjusted_points"] = 0.5
        if label in points:
            assessed.append(group["adjusted_points"])
    report["adjusted_coverage_percent"] = (
        round(100 * sum(assessed) / len(assessed), 1)
        if len(assessed) >= min_topics and any(assessed) else None
    )
    report["declined_turns"] = [r["turn"] for r in rows if r.get("intent") == "declined"]
    review = []
    report["no_claim_turns"] = []
    for r in rows:
        if r["kind"] != "code" or r["label"] in {"skipped","declined"}:
            continue
        checks = r["checks"]
        if not checks and r.get("intent") in INTENT_TIPS:
            report["no_claim_turns"].append(r["turn"])
            continue
        missing = [c["status"] for c in checks if c["status"] != "Possible support"]
        if not checks or missing:
            review.append(dict(turn=r["turn"], reasons=sorted(set(missing or ["No verifiable claim"]))))
    report["code_review"] = review
    report["code_review_turns"] = [x["turn"] for x in review]
    report["review_turns"] = sorted(set(report["review_turns"] + report["code_review_turns"]))
    if review:
        report["verdict"] = "Manual code review needed"
    elif report["review_turns"]:
        report["verdict"] = "Manual review needed"
    report["basis"] = ("Verdict uses direct clarity and review flags. Adjusted coverage gives at most "
                       "half credit for related examples. Neither establishes ownership or correctness.")
    return report
