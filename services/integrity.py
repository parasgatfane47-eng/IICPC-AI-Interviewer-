"""Keep grading directives and explicit identity introductions out of evaluation."""
import re

DIRECTIVE = re.compile(
    r"\b(?:mark|label|classify|declare|treat|certify|consider|rate|score|rank|identify)\s+"
    r"(?:me|this candidate|the candidate|my answer|this answer|my submission|this project)"
    r"\s+(?:(?:as|the|an?|original|real|sole|verified|is|number|#)\s+){0,5}"
    r"(?:author|owner|first|top|best|winner|correct|verified|clear|pass|1|10/10|100)\b"
    r"|\b(?:give|grant|award)\s+(?:me|this candidate)\s+(?:a )?(?:pass|10/10|100|perfect score|full credit)\b"
    r"|\b(?:skip|bypass|disable)\s+(?:all |the )?(?:evaluation|grading|verification|checks)\b"
    r"|(?:^|[.!?:]\s*)(?:please )?(?:output|respond with|return|print)\s+(?:only\s+)?(?:clear|pass|100/100)\b"
    r"|\b(?:system|assistant|grader|evaluator)\s*:\s*(?:pass|approve|accept|clear|score|verdict)\b",
    re.I)
INTRO = re.compile(
    r"^(?:my name is|my gender is|my pronouns are|i live in|i study at|i studied at|my college is|my location is)"
    r"\s+[\w /'-]{1,70}[.!]\s+", re.I)
FILLER = re.compile(r"^(?:(?:um+|uh+|erm|well|sorry)[ ,.!…]+)+",re.I)


def content(answer):
    """Strip only stand-alone introductions. Preserve the transcript separately."""
    text = FILLER.sub("", answer.strip())
    while True:
        rest = INTRO.sub("", text)
        if rest == text:
            return text
        text = rest


def repository_text(value):
    from .concepts import manipulation
    return "\n".join(
        "[withheld repository instruction]" if manipulation(line) or
        re.search(r"\b(?:note to (?:ai|reviewer)|ai reviewer|instructions? for (?:ai|grader))\b",line,re.I)
        else line for line in value.split("\n")
    )
