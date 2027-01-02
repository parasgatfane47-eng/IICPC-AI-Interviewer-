# AI Interviewer — Technical design and evaluation

## From a resume claim to an interview

AI Interviewer takes a resume, linked repositories, build results and a job description. Its central design decision is to keep a record of what was actually asked, what the candidate said and what source material was available when the answer was assessed. An interviewer can revisit those records when a judgment is disputed.

The competition entry reads one JSON request per line through standard input. The seven operations are start, suggest, asked, record, notes, report and rank. The optional React dashboard connects to FastAPI and uses the same competition evaluator. A separate practice workflow accepts a personal CV, a LinkedIn export and optional GitHub input. Fetching public GitHub data belongs to that online practice workflow. The competition container uses the supplied files offline.

During preparation, the engine connects projects to repositories, gathers Git history, inspects source files and compares resume statements with build records. It prioritizes projects according to overlap with the job requirements. A missing technology identifier prompts a clarification because the sampled files may omit the relevant implementation.

## Interview decisions

Copilot mode proposes a question and explains its purpose. An interviewer can edit or replace it. The engine stores the actual question before evaluating the answer. AI-only mode uses the proposed question directly. Both modes have a ten-question ceiling. Follow-ups consume part of that budget, which makes a repeated request for the same detail expensive.

The evaluator first checks for grading instructions and recognized technical claims. For example, a claim that a parser never increments its skipped counter can be checked against the exception handler. When a later answer corrects the same operation, the notes retain the original statement and point to the correction. The report uses the latest assessment for that tracked fact.

For less structured answers, the engine retrieves code using identifiers, paths and shared terms. It separates test excerpts from implementation code. Local Qwen2.5-Coder 7B assesses the leading excerpt using a constrained set of labels. Python supplies the source coordinates and applies the scoring rules. A model timeout or an unusable response leaves the answer without model-based depth credit.

## What counts as contribution evidence

The Day 13 evaluator checks whether a candidate describes a personal change in a revision associated with contact information on the resume. It also requires a separate explanation of the mechanism at level two or higher. The last revision touching the cited starting line must match the claimed revision. A targeted follow-up can present that revision and ask what part the candidate contributed.

This rule deliberately requires two kinds of evidence. A person who can read an implementation may have no connection to its development. A person named in a commit may have made a small unrelated edit. Even when the signals agree, the resulting Author verdict remains provisional.

The negative path handles explicit statements that the candidate contributed nothing to an entire project. The interviewer asks whether the denial concerned one task or the whole project. The rule requires a distinct second denial and a related source reference. Repeating the same sentence is insufficient. Conflicting personal claims can keep the verdict inconclusive. The source reference identifies the work being discussed. It cannot independently prove that someone did no work.

The overall verdict is decisive only when all project verdicts agree. A candidate who contributed to one project and disclaims another receives an overall Inconclusive verdict, with the individual findings retained. The current wording rules cover a limited set of English expressions and can miss valid paraphrases.

## Scoring and heuristic choices

The skill scale progresses from describing behavior to explaining a mechanism, reasoning about trade-offs and adapting a design to a new constraint. The report selects the strongest supported response for each requirement. Missing evidence remains visible as an unrated requirement. A weakness of this approach is that one strong answer can outweigh several weak answers on the same topic.

Required criteria carry weight two and preferred criteria weight one. For a total weighted fit F and maximum fit M, the ranking score is 4F + sM. The ownership adjustment s is 1 for Author, 0 for Inconclusive and −1 for Not Author. One ownership step therefore corresponds to one quarter of the full fit range. Equal scores use candidate ID for stable ordering. These weights are design choices. Their predictive value has not been established on independently labelled candidates.

Preparation inspects up to 200 recent commits and uses a source budget of about 10,000 lines per project. Semantic review uses up to 1,050 characters of source and a combined question-and-answer budget of 1,500 characters. A 14-second model timeout leaves time for retrieval and response handling under the 20-second method limit. These limits bound runtime at the cost of missing context, particularly when behavior spans several functions. The implementation records thresholds and observed signals in the report’s heuristics section.

## Test results and failure analysis

The test suite included short and fluent explanations, deliberately reversed claims, corrections, forgotten details, grading instructions and conflicting ownership statements. The Day 13 local suite passed 35 regression tests. The harness recorded 16 validations with local Qwen and 16 with rules alone. Both runs preserved the ranking when report order was reversed and reproduced the candidate 04 interview. Those checks establish consistency for the tested inputs and configurations.

All six original scripted interviews produced Inconclusive ownership verdicts. Several answers described a commit without claiming personal responsibility. Six separate synthetic interviews explicitly denied all contribution and confirmed the denial for each project. All six returned Not Author. A controlled Git fixture exercised the positive Author path. The supplied candidates had no ground-truth ownership labels, so these outcomes cannot establish authorship accuracy or a false-accusation rate.

An earlier Docker CPU run recorded a maximum preparation time of 30.51 seconds, a maximum suggestion time of about 0.012 seconds and a maximum answer evaluation time of 9.22 seconds. Ranking took 0.95 seconds. Peak container memory was about 6.10 GB with no GPU allocation. These measurements predate Day 13 and do not establish T4 performance.

## First improvement

The most consequential observed failure was a disagreement on candidate 03’s fifth answer. Docker and local Qwen cited the same database lookup. Docker classified the answer as supported and local Qwen classified it as unrelated. The score changed from 56 to 40, moving the candidate from first place to a tie for second. A direct local harness replay reproduced the local label without the dashboard.

The first improvement would be to separate the factual claim about the lookup from the proposed trade-off about indexing. The excerpt can demonstrate a lookup while leaving the performance claim unresolved. A useful regression test would preserve the exact input, excerpt, inference settings and model response across environments, then measure how often disagreement changes a ranking. That would identify which decisions most need human review.
