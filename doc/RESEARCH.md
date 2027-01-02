# AI Interviewer — What can a project interview establish?

## The problem with a correct answer

Even a perfect answer leaves the question of personal contribution open.

Does the repository exhibit the claimed behavior? Can the candidate explain it? What connects the candidate to the change? A useful project interview should preserve the distinction when it asks questions, records evidence and assigns a verdict.

## How existing approaches compare

A structured interview gives candidates the same set of questions and applies consistent scoring standards. The U.S. Office of Personnel Management describes how this supports comparison across candidates. [OPM guidance on structured interviews](https://www.opm.gov/frequently-asked-questions/assessment-policy-faq/what-is-a-structured-interview/)

That consistency is attractive for comparing people applying for one job. However, asking every applicant about the same database feature would disadvantage someone whose strongest project was a command-line parser. A practical compromise is to hold the competency and scoring criteria constant while varying the technical example. A parser and a booking service can both support a question about handling invalid input. The remaining difficulty is ensuring that the two questions are equally demanding.

Live coding offers a different kind of evidence. CoderPad documents a shared environment where both participants can edit and execute code. An interviewer can observe a candidate making a prediction, running a test and revising the implementation. [CoderPad live interview guide](https://coderpad.io/resources/docs/interview/quick-start-guides/interviewers/live-interview-pads/)

This helps establish what someone can do during the session. A claim about an earlier project requires another step, such as tracing a specific change in that project. The competition’s text interface also limits what can be observed directly. A candidate describing a successful test is making a claim. A supplied test log can corroborate a result, although it cannot identify who wrote the test.

HireVue distinguishes AI-assisted interview summaries from its scored assessments. Its explanation of Interview Insights describes a tool that organizes evidence for human interpretation. [HireVue explainability statement](https://learn.hirevue.com/hubfs/Finalized%20Content/One%20Pagers/HV_2026_Explainability%20Statement.pdf)

That distinction is useful for a technical copilot. Showing an interviewer a candidate’s exact words and a relevant code excerpt allows the interviewer to challenge the model’s interpretation. The product descriptions above establish documented capabilities. They provide no comparative accuracy measurements for this project’s task.

## Understanding a codebase

The most informative retrieval experiment involved two adjacent lines in the Requests library. The first initializes a mapping from session settings. The second updates it with request settings. Later lines remove keys whose final values are `None`. [Requests source at the tested revision](https://github.com/psf/requests/blob/76dfda3dbbe33933fa68700320ad889a3b97aa6a/src/requests/sessions.py#L96-L103)

A test answer correctly described the merge and removal of keys but reversed the priority of the two inputs. Both the true and false descriptions contained nearly identical vocabulary. Keyword overlap could locate the relevant lines, yet deciding which description was correct required following the order of operations.

In the recorded Day 5.3 experiment, retrieval passed 12 of 12 checks, including cases where the system should abstain. On the ten cases with retrieved code, the model classified four correctly. These small development tests exposed a specific failure mode. Strong retrieval can coexist with weak interpretation. The resulting design uses explicit checks for recognized operations and reserves model review for cases requiring more flexible interpretation.

Git history adds evidence about when code changed. Git documents that blame associates a line with the revision that last modified it. It also explains the limitations of tracking deleted or replaced code. [Git blame documentation](https://git-scm.com/docs/git-blame)

The last editor might have reformatted an existing implementation. A contributor might also have worked through a shared account or a squashed revision. This limits the conclusions that can be drawn from both identity matches and missing matches.

## Selecting follow-ups and evaluating answers

The early notebook compared three prompts using ten model-graded cases with Qwen2.5-Coder 1.5B. A combined label, explanation and follow-up format produced two correct classifications. Three outputs could not be parsed. A single-label prompt produced four correct classifications and no invalid outputs, but used only two of the four expected labels. A sequence of yes-or-no checks produced two correct classifications. The first check rejected eight responses as irrelevant, preventing later checks from examining them.

The distinction matters during an interview. “The seed is ignored” directly addresses a question about reproducibility. It deserves a different follow-up from an unrelated reply about cricket. For the first answer, ask the candidate to trace initialization with two seeds. For the second, restate the technical question. A relevance check that rejects both loses the opportunity to investigate the mistaken claim.

These results support testing parsing, retrieval, interpretation and follow-up selection separately. They do not isolate the effect of model size because the later 7B system also changed its prompts, retrieval and rules. The next useful comparison would hold the questions, excerpts and labels fixed and vary only the model. An independently labelled set of unseen projects would also help measure whether the observed improvements transfer beyond the examples used during development.
