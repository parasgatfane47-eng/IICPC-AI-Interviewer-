"""Base implementation from the supplied starter kit, examples/docker/copilot.py."""
import re
import subprocess

PLAN = (
    ("ownership", "Ask which parts the candidate wrote and compare with the commit history."),
    ("understanding", "Ask what each project does and how it works."),
    ("design_reasoning", "Ask why the project is built the way it is."),
    ("job_fit", "Ask how each project relates to the requirements of the job."),
)

BULLET = re.compile(r"[-*\u2022][ \t]+(\S.*)")
HEADING = re.compile(r"(#+)[ \t]+(\S.*)")
# A project title ends at the first dash or bar that stands alone: "Name - what it is | dates".
TITLE_END = re.compile(r"\s+[-|\u2013\u2014]+(?:\s+|$)")


def read_text(path):
    """Read a file the way the harness does: UTF-8, with invalid bytes replaced."""
    with open(path, "rb") as handle:
        return handle.read().decode("utf-8", "replace")


def has_text(value):
    return re.search(r"\S", value) is not None


def git(repo_path, *args):
    """Run git in a repository and return its standard output as bytes."""
    done = subprocess.run(
        ["git", "-c", "safe.directory=*", "-C", repo_path] + list(args),
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    if done.returncode != 0:
        raise RuntimeError("git %s failed: %s" % (args[0], done.stderr.decode("utf-8", "replace").strip()))
    return done.stdout


def regular_files(repo_path):
    """Paths of the regular files committed on main, in the order git lists them."""
    paths = []
    for entry in git(repo_path, "ls-tree", "-r", "-z", "main").split(b"\0"):
        meta, _tab, name = entry.partition(b"\t")
        if meta.split(b" ")[0] in (b"100644", b"100755"):
            try:
                paths.append(name.decode("utf-8"))
            except UnicodeDecodeError:
                pass  # such a path cannot be written in JSON, so it is never cited
    return paths


def line_count(repo_path, path):
    """Number of lines of a file on main. Lines end at the byte \\n only, as in the harness."""
    lines = git(repo_path, "cat-file", "blob", "main:" + path).split(b"\n")
    if lines[-1] == b"":
        lines.pop()
    return len(lines)


def first_lines(repo_path, paths):
    """Code evidence for the first lines of the README, or of another file when there is no README."""
    readmes = [path for path in paths if "/" not in path and path.lower().startswith("readme")]
    for path in readmes + paths:
        count = line_count(repo_path, path)
        if count > 0:
            return {"path": path, "start_line": 1, "end_line": min(count, 3)}
    return None


def bullet_text(line):
    """The text of a bulleted line, or None when the line is not a bullet."""
    match = BULLET.fullmatch(line.strip())
    return match.group(1) if match else None


def bullet_items(lines):
    """The bulleted items among some lines, each as one line of text.

    A long bullet may be wrapped. An indented line of text directly below a
    bullet, which is not a bullet itself, belongs to that bullet and is joined
    to it with one space. The harness ignores differences in spaces and line
    breaks when it looks for a quote, so the joined line is still a valid quote.
    """
    items = []
    wrapped = False
    for line in lines:
        if bullet_text(line) is not None:
            items.append(line.strip())
            wrapped = True
        elif wrapped and line[:1] in (" ", "\t") and has_text(line):
            items[-1] += " " + line.strip()
        else:
            wrapped = False
    return items


def requirement_lines(job_lines):
    """The bulleted items of the "Requirements" section of a job description.

    The section runs from a heading that starts with "Requirements" to the next
    heading of the same or a higher level. Bullets in other sections (company
    facts, what the company offers) are not requirements. A job description
    without such a heading gives all its bulleted items.
    """
    section = []
    level = None
    has_section = False
    for line in job_lines:
        heading = HEADING.fullmatch(line.strip())
        if heading is not None:
            if level is not None and len(heading.group(1)) <= level:
                level = None
            if level is None and heading.group(2).lower().startswith("requirements"):
                level = len(heading.group(1))
                has_section = True
            section.append("")
        elif level is not None:
            section.append(line)
    return bullet_items(section if has_section else job_lines)


def find_in_resume(resume_lines, repo):
    """Project name and claim bullets for a repository, found through its link in the resume.

    The name is the start of the line that holds the link, or of the line above
    it when the link stands alone. The claims are the bullets that follow.
    """
    link = re.compile(re.escape(repo["url"]) + r"(?![\w-])")
    for index, line in enumerate(resume_lines):
        match = link.search(line)
        if match is None:
            continue
        title = line[:match.start()].strip()
        if not title and index > 0:
            title = resume_lines[index - 1].strip()
        name = TITLE_END.split(title)[0].strip(" \t:(")
        below = []
        for following in resume_lines[index + 1:]:
            wrapped = below and following[:1] in (" ", "\t") and has_text(following)
            if bullet_text(following) is None and not wrapped:
                break
            below.append(following)
        return name or repo["name"], bullet_items(below)
    return repo["name"], []


def first_words(answer, count=8):
    """A quote from an answer: its first words, split as the harness splits quotes."""
    words = [word for word in re.split(r"[ \t\r\n]+", answer) if word]
    quote = " ".join(words[:count])
    return len(words), (quote if has_text(quote) else None)


class MinimalCopilot(object):
    """Collect primary metadata. The subclass evaluates claims and plans the interview."""

    def start(self, resume, repos, job_description, build_results, mode):
        # mode is "copilot" (an interviewer asks the questions) or "ai_only" (no interviewer).
        self.mode = mode
        resume_lines = read_text(resume["text_path"]).split("\n")
        job_lines = read_text(job_description["path"]).split("\n")
        builds = dict((result["repo"], result) for result in build_results)
        self.requirements = requirement_lines(job_lines)
        self.projects = []
        self.turns = []
        self.question = ""
        brief_projects = []
        for repo in repos:
            name, claims = find_in_resume(resume_lines, repo)
            while any(name == project["name"] for project in self.projects):
                name = "%s (%s)" % (name, repo["name"])
            paths = regular_files(repo["path"])
            head = git(repo["path"], "rev-parse", "main").decode("ascii").strip()
            commits = int(git(repo["path"], "rev-list", "--count", "main").decode("ascii"))
            commit_evidence = {"type": "commit", "repo": repo["name"], "commit": head}
            evidence = [commit_evidence]
            statements = [{
                "text": "The branch main has %d commit(s). The latest one is %s." % (commits, head[:10]),
                "evidence": [commit_evidence],
            }]
            code = first_lines(repo["path"], paths)
            if code is not None:
                code_evidence = dict({"type": "code", "repo": repo["name"]}, **code)
                evidence.append(code_evidence)
                statements.append({
                    "text": "The repository has %d file(s) on main. The cited lines are the start of %s."
                    % (len(paths), code["path"]),
                    "evidence": [code_evidence, commit_evidence],
                })
            build = builds.get(repo["name"])
            if build is not None:
                build_evidence = {"type": "build", "repo": repo["name"]}
                log_lines = [line.strip() for line in read_text(build["build_log_path"]).split("\n")]
                log_lines = [line for line in log_lines if has_text(line)]
                if log_lines:
                    build_evidence["quote"] = log_lines[0][:120]
                statements.append({
                    "text": "The build command `%s` ended with exit code %d, so the build status is %s."
                    % (build["build_command"], build["build_exit_code"], build["status"]),
                    "evidence": [build_evidence],
                })
            self.projects.append({
                "name": name, "repo": repo["name"], "commits": commits, "evidence": evidence,
            })
            brief_projects.append({
                "name": name,
                "repo": repo["name"],
                "overview": "Repository %s with %d file(s) and %d commit(s) on main."
                % (repo["name"], len(paths), commits),
                "relevance": "Not judged. This example does not compare the project with the job description.",
                "build_status": build["status"] if build is not None else "unknown",
                "claims": [
                    {"claim": bullet_text(line), "status": "unverifiable",
                     "evidence": [{"type": "resume", "quote": line}]}
                    for line in claims
                ],
                "statements": statements,
            })
        return {
            "summary": "Repository metadata collected.",
            "projects": brief_projects,
            "plan": [{"area": area, "focus": focus} for area, focus in PLAN],
        }
