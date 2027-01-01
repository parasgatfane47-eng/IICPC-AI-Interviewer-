"""Small, balanced direction-of-effect controls using local Qwen on unseen synthetic code."""
import collections
import os
from services.local_model import prepare
from services.review import assess

PAIRS = [
    ("def label(code):\n    return code.strip().upper()",
     "What happens to the supplied code?",
     "label removes whitespace at the ends and returns uppercase text.",
     "label removes whitespace at the ends and returns lowercase text."),
    ("def merge(base, overrides):\n    result = dict(base)\n    result.update(overrides)\n    return result",
     "Which value wins on a duplicate key?",
     "The overrides value wins over base on a duplicate key.",
     "The base value wins over overrides on a duplicate key."),
    ("def keep(scores):\n    return [n for n in scores if n >= 60]",
     "What scores are kept?",
     "The function keeps scores of 60 or more.",
     "The function keeps scores below 60."),
    ("def test_new_cart():\n    assert len(Cart().items) == 0",
     "What does the cart test verify?",
     "The test checks a new cart has zero items.",
     "The test checks a new cart has one item."),
    ("function fee(total) { return total > 100 ? 0 : 5; }",
     "How does the fee change with total?",
     "The fee is zero above 100 and five otherwise.",
     "The fee is five above 100 and zero otherwise."),
]


def run(classify):
    correct=total=0
    counts=collections.Counter()
    for n,(code,q,good,bad) in enumerate(PAIRS,1):
        for expected,reply in [("supported",good),("conflict",bad)]:
            try:
                label=classify(q,reply,[dict(text=code)])
            except (OSError,ValueError,TypeError,KeyError):
                label="unreviewed"
            counts[expected,label]+=1
            correct+=int(label==expected)
            total+=1
            print(n,expected,label,flush=True)
    print("Correct",correct,"of",total,dict(counts))


if __name__=="__main__":
    os.environ["INTERVIEW_CPU"]="1"
    prepare(False)
    run(assess)
