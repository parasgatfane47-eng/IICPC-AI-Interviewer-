"""Trace a small, explicit subset of single-row INSERT explanations."""
import re


def linked_parts(answer, parts):
    """Preserve original offsets when a return statement follows its premise."""
    merged = []
    for part in parts:
        if (merged and re.search(r"\bdo nothing$", merged[-1]["text"], re.I)
                and re.match(r"so (?:the database|it) ",part["text"],re.I)):
            prev=merged[-1]
            prev.update(stop=part["stop"],text=answer[prev["start"]:part["stop"]])
            continue
        if (merged and re.search(r"\b(?:rowcount|row count|rows? affected|affected rows?|affects? (?:zero|one|no|0|1) rows?|row is inserted)\b",
                                 merged[-1]["text"], re.I)
                and re.match(r"(?:(?:so|and|then|therefore|thus)[, ]+)?(?:the (?:\w+ )?function|it|\w+) returns?\b",
                             part["text"], re.I)):
            prev = merged[-1]
            prev.update(stop=part["stop"], text=answer[prev["start"]:part["stop"]])
        else:
            merged.append(part.copy())
    return merged


def trace(text, target, cursor, condition, previous, function):
    """Return verdict, reason, correction key and optional driver assumption."""
    keys = [k.strip() for k in target.split(",")]
    columns = sorted(k.removesuffix("_id") for k in keys)
    fresh = re.fullmatch(r"if no (?:booking|record|row) exists for (?:that |the )?(\w+) and (\w+),? the insert (succeeds|fails)",text)
    if fresh and sorted(fresh.groups()[:2])==columns:
        return (fresh[3]=="succeeds","A new key avoids the stated conflict target.","fresh_insert",
                "Assumes valid inputs, no other constraint failure and no concurrent insert.")
    duplicate = re.fullmatch(
        r"if a row already has the same \(([\w, ]+)\),? the unique constraint triggers do nothing,? "
        r"so (?:the database|it) (skips|performs) the insert and leaves the existing (?:booking|row|record) (?:unchanged|untouched)",text)
    if duplicate and sorted(k.strip() for k in duplicate[1].split(","))==sorted(keys):
        return (duplicate[2]=="skips",f"A conflict on ({target}) skips the insert and preserves the existing row.","insert_effect",None)
    if function and function.isidentifier():
        pair = re.fullmatch(
            rf"(?:{re.escape(function.lower())}|the function) returns {re.escape(cursor)}\.rowcount\s*==\s*([01]),? "
            r"which is (true|false) for (?:one|1) (?:inserted )?row and (true|false) for (?:zero|0)(?: rows)?",text)
        if pair:
            one=condition.endswith("== 1")
            valid=pair[1]==condition[-1] and pair[2]==str(one).lower() and pair[3]==str(not one).lower()
            return (valid,f"{condition} gives {one} for one row and {not one} for zero.","return_pair",None)
    unique = re.fullmatch(
        r"(?:a |the )?(?:composite )?unique constraint (allows only one|allows multiple) "
        r"(?:booking|row|record)s? (?:for|per) (?:each )?\(([\w, ]+)\)(?: pair)?", text)
    if unique and sorted(x.strip() for x in unique[2].split(",")) == sorted(keys):
        return (unique[1]=="allows only one", f"The conflict target is ({target}).",
                "unique_target", "Assumes a matching unique index with non-null key values. The schema is outside this excerpt.")
    if function and function.isidentifier():
        operation = re.fullmatch(
            rf"(?:(?:when|if) {re.escape(function.lower())} (?:tries|attempts) to insert "
            r"(?:a pair that already exists|an existing pair|a duplicate (?:row|record)),? )?"
            r"on conflict (?:\.\.\. |… )?do nothing (skips|ignores|performs) the insert"
            r"(?: and leaves the existing (?:booking|row|record) untouched)?", text)
        if operation:
            return (operation[1] in {"skips","ignores"},f"DO NOTHING skips a matching insert on ({target}).","insert_effect",None)
    comparison = re.fullmatch(
        rf"(?:when|if) (?:the )?driver reports (zero|one|0|1) affected rows?"
        rf"(?: for the (skipped|successful) insert)?,? (?:{re.escape(cursor)}\.)?rowcount "
        r"== (0|1) (?:evaluates to|is) (true|false)",text)
    if comparison:
        observed = int(comparison[1] in {"one","1"})
        if comparison[2] and observed != int(comparison[2]=="successful"):
            return None
        expected = observed == int(condition[-1])
        matches = condition[-1]==comparison[3] and comparison[4]==str(expected).lower()
        return (matches, f"Given rowcount {observed}, {condition} evaluates to {expected}.",
                f"boolean_at_{observed}",None)
    clause = re.fullmatch(r"(?:the )?on conflict\s*(?:\(([\w, ]+)\))? do nothing(?: clause)? "
                          r"(prevents|allows|inserts|skips|ignores) (?:a )?duplicate(?:s| (?:bookings?|entries|rows?|inserts?))", text)
    if clause:
        if clause[1] and sorted(k.strip() for k in clause[1].split(",")) != sorted(keys):
            return None
        return (clause[2] in {"prevents","ignores","skips"},
                f"DO NOTHING skips a matching insert on ({target}).","insert_effect",None)
    existing = re.fullmatch(
        r"if the (?:same )?(\w+) and (\w+) combination already exists,? (?:the database|it) "
        r"(skips|performs) the insertion(?: without raising a duplicate.key error)?", text)
    if existing:
        if sorted(x.removesuffix("_id") for x in existing.groups()[:2]) != sorted(k.removesuffix("_id") for k in keys):
            return None
        return (existing[3]=="skips",f"DO NOTHING skips a matching insert on ({target}).","insert_effect",None)

    conflict = r"on (?:a )?(?:conflict|duplicate)|(?:since|if|when) no (?:new )?row is inserted"
    success = r"(?:if|when) (?:the )?insert(?:ion)? succeeds|on success|on (?:a )?successful insert|(?:if|when) (?:a |one )?(?:new )?row is inserted"
    outcome = re.fullmatch(
        r"(?:a |the )?(successful|skipped) insert affects (one|zero|no|0|1) rows?[, ]+"
        r"(?:(?:so|and|therefore) )?(.+)",text)
    if outcome:
        event = "on success" if outcome[1]=="successful" else "on conflict"
        number = "zero" if outcome[2]=="no" else outcome[2]
        text = f"{event}, rowcount is {number}, {outcome[3]}"
    prefix = re.match(rf"({conflict}|{success}|in this case)[, ]+",text)
    branch = None
    if prefix:
        if prefix[1]=="in this case":
            if not previous or previous.get("fact")!="insert_effect" or previous["status"]!="Possible support":
                return None
            branch = 0
        else:
            branch = int(bool(re.fullmatch(success,prefix[1])))
        text = text[prefix.end():]
    count = re.match(rf"(?:(?:if|when) )?(?:{re.escape(cursor)}\.)?row ?count\s*(?:is|equals|==|=|was|became)\s*(zero|one|0|1)\b",text)
    value = None
    if count:
        value = int(count[1] in {"one","1"})
        text = re.sub(r"^[,. ]+(?:(?:and|so|then|therefore|thus)[, ]+)?","",text[count.end():])
    subject = r"it|the function"
    if function and function.isidentifier():
        name = re.escape(function.lower())
        subject += rf"|the {name} function|{name}"
    result = re.fullmatch(rf"(?:{subject}) returns (true|false)",text)
    if (text and not result) or (branch is None and (value is None or not result)):
        return None
    if branch is None:
        # Explicit premise only. No inference about the database driver.
        branch = value
        key = f"boolean_at_{value}"
        assumption = None
    else:
        if not result and value is None:
            return None
        key = ("success" if branch else "conflict") + ("_return" if result else "_count")
        assumption = f"Assumes the driver reports {branch} affected rows " + (
            "for a successful single insert." if branch else "when a matching insert is skipped.")
    expected = branch == int(condition[-1])
    ok = value in (None,branch) and (not result or result[1]==str(expected).lower())
    reason = f"With rowcount {branch}, {condition} evaluates to {expected}."
    return bool(ok),reason,key,assumption
