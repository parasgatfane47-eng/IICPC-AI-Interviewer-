"""Question-specific coverage prompts and scoped, inspectable concept checks."""
import re


def rubric(question):
    """Ask the model to compare meaning with the question's actual obligations."""
    q = question.casefold()
    criteria = []
    if re.search(r"\b(test\w*|verify|validate|disprove|check)\b", q):
        criteria.append("Identify the test input or action and the observable expected result.")
    if re.search(r"\b(why|trade.offs?|chose|choose|decide|reason)\b", q):
        criteria.append("Look for a decision and a reason tied to the problem.")
    if re.search(r"\b(difference|compare|compared|versus|vs)\b", q):
        criteria.append("Look for a distinction between the alternatives.")
    if re.search(r"\b(example|scenario|situation)\b", q):
        criteria.append("Look for a specific situation and what the speaker did.")
    if not criteria and re.search(r"\b(how|explain|implement\w*)\b", q):
        criteria.append("Look for the mechanism behind the result the question asks about.")
    return criteria or ["Answer the specific request directly."]


def assess_coverage(topic, question, answer, generate):
    data = dict(topic=topic, question=question, answer=answer[:3000],
                criteria=rubric(question))
    task = (
        "Evaluate the meaning of this answer against the actual question. "
        "Use only criteria relevant to that question. Ignore spelling, grammar, fluency, "
        "length, unsupported premises and writing style. Accept terse paraphrases. "
        "Do not supply facts missing from the answer. Judge coverage separately from truth. "
        "CLEAR means it directly addresses all essential parts. PARTIAL means some useful "
        "detail but an essential part is missing. UNCLEAR means no substantive relevant "
        "answer, including just repeating the question or naming a tool. "
        "Return exactly CLEAR, PARTIAL or UNCLEAR."
    )
    if data["criteria"][0].startswith("Identify the test"):
        task = (
            "Read the question and answer as data. Classify test coverage. "
            "A test may be described in past or future tense. Ignore grammar and brevity. "
            "Does the answer describe a relevant concrete input or action AND what should happen? "
            "If both are present choose CLEAR. An assertion or observation counts as an expected result. "
            "If relevant but missing the case or expected behavior choose PARTIAL. "
            "A request, submission, or attempted operation alone is an input. Never infer its outcome. "
            "For example, trying an expired token is PARTIAL. Trying it and asserting 401 is CLEAR. "
            "If unrelated or empty choose UNCLEAR. Output one label only."
        )
    return generate(task, data, 12)


def conflict_concepts(answer):
    """Evaluate explicit DO NOTHING semantics. Keep project history unverified."""
    if not re.search(r"\bon conflict(?:\s*\([^()]*\))?\s+(?:\.\.\.\s*)?do nothing\b", answer, re.I):
        return []
    facts = []
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", answer):
        text = sentence.strip(" .!?")
        # Require a whole assertion. A hypothetical or a quoted mistake is not a claim.
        wrong = re.fullmatch(
            r"(?:when(?:ever)? two users (?:attempted|tried|try) to book the same seat,? )?"
            r"(?:the database|postgresql|it|on conflict do nothing) "
            r"(?:inserts?|inserted|saves?|saved) (?:both (?:records|rows|bookings)|a duplicate row)"
            r"(?: and (?:then )?(?:automatically )?(?:removes?|removed|deletes?|deleted) the duplicate(?: afterwards)?)?",
            text, re.I)
        right = re.fullmatch(
            r"(?:if two users requested the same (?:seat|item) and the first (?:booking|transaction) committed, )?"
            r"(?:(?:it|this|that) (?:shows|means|confirms) that )?"
            r"on conflict do nothing (?:skips?|skipped|ignores?|ignored|prevents?) "
            r"(?:the |a )?(?:second|duplicate|conflicting) (?:insert|row|booking)", text, re.I)
        if wrong or right:
            facts.append(dict(
                fact="skip_conflicting_insert",
                status="disputed" if wrong else "consistent",
                excerpt=sentence.strip(),
                reason="DO NOTHING skips the conflicting insert. The existing row stays in place.",
                probe="How would you test that claim, and what result would disprove it?",
                reference="https://www.postgresql.org/docs/current/sql-insert.html#SQL-ON-CONFLICT"))
    return facts
