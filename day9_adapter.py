"""Offline entry point. Used by copilot.py."""
from starter_base import MinimalCopilot, git, regular_files, read_text
from services.integrity import content, repository_text
from services.review import review
from services.retrieval125 import index_file
from services.concepts import manipulation, inspect_answer
from ranking import rank, requirements, norm
import re
from services.rubric121 import depth, best, identity_matches, contribution, disclaims_work
from services.live123 import check_return, live_notes, simple_returns
from services import source_facts
from services.preparation import check_project, heuristics


def tokens(text):
    return set(re.findall(r"[a-z0-9_]{4,}",text.lower())) - set(
        "this that with from have what when will your they does must about would which into there their were function return project could explain using".split())


def area(text):
    for key,pattern in [
        ("git",r"\b(git|commit|version control)\b"),
        ("testing",r"\b(testing|tests?)\b"),
        ("design",r"\b(design|trade.off|alternative)\b"),
        ("http",r"\b(http|endpoint)\b"),
        ("storage",r"\b(storage|storing|persist|database|sql|files?)\b"),
        ("program",r"\b(programming|operation|function|input|implement|method|python|java|javascript|returns?|pagination)\b")]:
        if re.search(pattern,text,re.I):return key


class InterviewCopilot(MinimalCopilot):
    """Source checks take priority over the optional local semantic reviewer."""
    rank = staticmethod(rank)
    index_file = staticmethod(index_file)
    engine = 'rules'

    def start(self,resume,repos,job_description,build_results,mode):
        brief=super().start(resume,repos,job_description,build_results,mode)
        self.criteria=requirements(read_text(job_description["path"]))
        self.rows=[]
        self.follow=None
        self.history={}
        self.returns={}
        self.facts={}
        self.blocks={}
        self.authors={}
        self.paths={r["name"]:r["path"] for r in repos}
        cv=read_text(resume["text_path"])
        self.mode=mode
        projects=brief["projects"]
        builds={b["repo"]:b for b in build_results}
        for project in projects:
            repo=next(r for r in repos if r["name"]==project["repo"])
            history=git(repo["path"],"log","-200","--format=%H %ae %s","main").decode("utf8","replace")
            entries=[s.split(" ",2) for s in history.splitlines()
                     if s.count(" ")>=2 and repository_text(s)==s and not manipulation(s.split(" ",2)[2])]
            self.history[repo["name"]]=entries
            self.authors[repo["name"]]={sha for sha,email,_ in entries if identity_matches(cv,email)}
            line_count=0
            self.returns[repo["name"]]=[]
            self.facts[repo["name"]]=[]
            self.blocks[repo["name"]]=[]
            paths=sorted(regular_files(repo["path"]))
            for path in paths:
                if not path.lower().endswith((".js",".py",".ts",".java",".go",".rs",".cpp",".c",".hpp",".h",".tsx",".jsx",".sql",".rb",".cs",".kt",".php",".sh")):
                    continue
                if line_count>=10000:
                    break
                code=git(repo["path"],"cat-file","blob","main:"+path).decode("utf8","replace")
                if len(code)>300000:
                    continue
                self.facts[repo["name"]].extend(source_facts.facts(path,code))
                self.blocks[repo["name"]].extend(self.index_file(path,code))
                self.returns[repo["name"]].extend(simple_returns(path,code))
                line_count+=code.count("\n")+1
            build=builds.get(repo["name"],{})
            logs=[s for key in ("build_log_path","run_output_path") if build.get(key)
                  for s in read_text(build[key]).splitlines()]
            check_project(project,self.blocks[repo["name"]],paths,logs)
            terms=tokens(" ".join(c["claim"] for c in project["claims"] if not manipulation(c["claim"])))
            terms-=set("test name project build made built used using that from have with this their these your when into other they data more complete written file files each work tests code".split())
            if any("test" in path.lower() for path in paths):
                terms.add("testing")
            if project["source_files"]>1:
                terms.add("programming")
            hits=[k.split(":")[0] for k,w in self.criteria if tokens(k)&terms]
            project["relevance"]="Topics to check: "+", ".join(hits) if hits else "No direct requirement overlap identified."
            project["priority"]=sum(w for k,w in self.criteria if tokens(k)&terms)
        projects.sort(key=lambda p:(-p["priority"],p["name"]))
        self.order=projects
        brief["summary"]=f"{len(projects)} linked projects ordered by job overlap. Check the claimed work against the cited repository and build records."
        brief["engine"]=getattr(self,"engine","rules")
        return brief

    def suggest(self):
        n=len(self.rows)
        if n>=10:
            return dict(question=None,reason="Question limit or sufficient recent source examples.")
        if self.follow:
            return self.follow
        available=self.order
        if self.mode=="ai_only" and self.order:
            closed={r["repo"] for r in self.rows if r.get("confirmed")}
            available=[p for p in self.order if p["repo"] not in closed]
            if not available:
                return dict(question=None,reason="The candidate confirmed no contribution to each project.")
            covered = all({"program","design","git","testing"} <= {
                row["topic"] for row in self.rows if row["repo"]==project["repo"] and row["matched"]
            } for project in available)
            if covered:
                return dict(question=None,reason="Each project has implementation, design, revision and test evidence.")
        if not self.order:
            return dict(question="Which requirement can you demonstrate with a specific example?",reason="No linked project.",area="job_fit")
        n=sum(not r["probe"] for r in self.rows)
        n=sum(not r["probe"] and r["repo"] in {p["repo"] for p in available}
              for r in self.rows) if len(available)!=len(self.order) else n
        p=available[n%len(available)]
        area,question,reason=[
            ("ownership","Which change did you personally implement in {} and how did you check it?","Separate personal contribution from project scope."),
            ("understanding","Walk me through one input in {} and name the function that processes it.","Connect an explanation to a source identifier."),
            ("design_reasoning","What alternative did you reject in {} and what trade-off drove that choice?","Probe the reasoning behind a design decision."),
            ("ownership","Which Git change was yours in {}? Describe the edit and how you checked it.","Check revision and contribution."),
            ("job_fit","Which test in {} would fail if a key behavior changed, and why?","Check test coverage against the job."),
            ("design_reasoning","What would you change in {} if its input grew tenfold?","Probe adaptation to a new constraint.")
        ][min(n//len(available),5)]
        prompt=question.format(p["name"])
        evidence=[]
        if n<len(available) and p["build_status"]=="failure":
            prompt=f'The supplied build of {p["name"]} failed. What would you check first and how would you confirm a fix?'
            evidence=[dict(type="build",repo=p["repo"])]
            reason="Distinguish a build problem from an implementation problem."
        elif n < len(available) and p["claims"]:
            c=next((item for item in p["claims"] if item.get("missing_markers")),p["claims"][0])
            claim=c["claim"]
            if len(claim)<=220 and not manipulation(claim):
                prompt=f'Your CV says “{claim}” Which part did you implement in {p["name"]}, and how did you check it?'
                evidence=c["evidence"]
                if c.get("missing_markers"):
                    prompt=f'Your CV mentions {c["missing_markers"][0]} in {p["name"]}. Where is that implemented, and how did you check it?'
                    reason="No matching identifier in the sample. Clarify where to look."
        elif area=="ownership" and self.history[p["repo"]]:
            history=self.history[p["repo"]]
            sha=next((h for h,_,_ in history if h in self.authors[p["repo"]]),history[0][0])
            prompt=f'Looking at Git revision {sha[:10]} in {p["name"]}, what changed and what part, if any, did you work on?'
            evidence=[dict(type="commit",repo=p["repo"],commit=sha)]
        elif area=="understanding":
            facts=self.returns[p["repo"]]
            unique=[f for f in facts if not f[0].startswith("_") and
                    not re.search(r"(^|/)tests?/", f[1]) and sum(x[0]==f[0] for x in facts)==1]
            if unique:
                name,path,number,_=unique[0]
                prompt=f'In {p["name"]}, how does {name} in {path} handle one input, and what does it return?'
                reason="Compare the example with the implementation."
                evidence=[dict(type="code",repo=p["repo"],path=path,start_line=number,end_line=number)]
        return dict(question=prompt,area=area,reason=reason,project=p["name"],evidence=evidence)

    def asked(self,question):
        self.actual=question
        self.suggestion=self.suggest()
        self.follow=None
        return {}

    def record(self,candidate_answer):
        q=self.actual
        a=candidate_answer.strip()
        turn=len(self.rows)+1
        evidence=[dict(type="answer",turn=turn,quote=a)] if a else []
        project=next((p for p in sorted(self.order,key=lambda p:-len(p["name"]))
                      if any(" "+norm(label)+" " in " "+norm(q)+" " for label in (p["name"],p["repo"]))),None)
        if q==self.suggestion["question"] and self.suggestion.get("project"):
            project=next((p for p in self.order if p["name"]==self.suggestion.get("project")),None)
        if not project:
            mentions=[p for p in self.order if any(b["name"] and re.search(
                r"\b"+re.escape(b["name"])+r"\b",q) for b in self.blocks[p["repo"]])]
            if len(mentions)==1:
                project=mentions[0]
        blocked=manipulation(a)
        a=content(a)
        issues=[] if blocked else [f for f in inspect_answer(q,a) if f["status"]=="disputed"]
        hit=None
        probe=bool(self.suggestion.get("probe") and q==self.suggestion["question"])
        topic=self.rows[-1]["topic"] if probe else area(q.split("” Which part")[-1])
        if probe and self.suggestion.get("area")=="ownership" and not self.suggestion.get("confirm_scope"):
            topic="git"
        if project and not topic:
            topic="program"
        if project and q==self.suggestion["question"] and not probe:
            topic={"design_reasoning":"design","understanding":"program","job_fit":"testing"}.get(
                self.suggestion.get("area"),topic)
        status="unclear"
        fact=None
        comparison=None
        semantic=None
        denial=bool(project and not blocked and disclaims_work(candidate_answer,project["name"]))
        confirmed=bool(denial and probe and self.suggestion.get("confirm_scope")
                       and self.rows[-1].get("disclaimer")
                       and norm(candidate_answer)!=norm(self.rows[-1]["answer"]))
        if denial:
            code=next((e for c in project["claims"] for e in c["evidence"] if e["type"]=="code"),None)
            if code:
                evidence.append(code)
            assessment="Reported no contribution. The source identifies the project, not who wrote it."
        elif project and not blocked and not issues and topic!="git":
            repo=project["repo"]
            comparison=check_return(self.returns[repo],q,a,repo)
            if not comparison and topic in ("program","http"):
                comparison=source_facts.check(self.facts[repo],repo,q,a)
            if not comparison:
                from services.retrieval125 import counter_check
                comparison=counter_check(self.blocks[repo],repo,q,a,self.rows)
        if comparison:
            status,assessment,hit,fact=comparison
            evidence.append(hit)
            topic="program"
        elif project and not blocked and not issues and not denial and topic=="git":
            repo=project["repo"]
            for sha,_,subject in self.history[repo]:
                ids=re.findall(r"\b[a-f0-9]{7,40}\b",a.lower()) or re.findall(r"\b[a-f0-9]{7,40}\b",q.lower())
                if len(ids)==1 and sha.startswith(ids[0]) and tokens(subject)&tokens(a):
                    hit=dict(type="commit",repo=repo,commit=sha)
                    evidence.append(hit)
                    break
        elif project and not blocked and not issues and not denial:
            semantic=review(self.blocks[repo],repo,q,a,topic,model=self.engine!="rules")
            if semantic:
                hit=semantic["citation"]
                evidence.append(hit)
        matched=bool(hit and topic=="git")
        if denial:
            matched=False
        elif semantic:
            matched=bool(semantic["level"])
            assessment=semantic["reason"]
        elif comparison:
            matched=status=="verified"
        elif matched and topic=="git":
            status="verified"
            assessment=f"Commit {hit['commit'][:10]} exists and shares subject terms with the reply. Personal contribution needs separate evidence."
        else:
            assessment="No source match. Name the operation and describe one observable result."
        if blocked:
            assessment="Possible grading request. Withhold credit and review."
        elif issues:
            assessment=issues[0]["reason"]
        follow=None
        if (not matched or (semantic and semantic["probe"])) and turn<10 and not probe:
            label=project["name"] if project else "your example"
            follow=f"Which exact operation in {label} illustrates your answer, and what result would you expect?"
            if status=="contradicted":
                follow=f"In {label}, what expression does {fact[-1]} directly return at {hit['path']} line {hit['start_line']}?"
                if len(fact)==5 and fact[3] in ("slice","compare","merge"):
                    follow=f"In {label}, trace {fact[-1]} at {hit['path']} line {hit['start_line']} with one example. What result do you get?"
                if len(fact)==5 and fact[3]=="increment":
                    follow=f"In {label}, what does the exception handler in {fact[-1]} change at {hit['path']} line {hit['end_line']}?"
            elif topic=="git":
                follow=f"Which short commit hash in {label} identifies your change, and what did it change?"
            elif topic=="testing":
                follow=f"Which assertion in {label} would fail if the behavior changed?"
            elif topic=="design":
                follow=f"What downside did you accept in {label}, and what alternative did you consider?"
            if issues:
                follow=issues[0]["probe"]
            if semantic and semantic["probe"]:
                follow=f'In {label}, {semantic["probe"][0].lower()}{semantic["probe"][1:]}'
            self.follow=dict(question=follow,reason="Request an observable operation and result.",probe=True)
            if project:self.follow["project"]=project["name"]
        level=semantic["level"] if semantic else depth(a,matched)
        if comparison and status=="verified" and len(fact)==5 and fact[3] in ("compare","slice","guard","merge"):
            level=2
        if denial:
            self.follow=follow=None
            if not confirmed and not self.suggestion.get("confirm_scope") and turn<10:
                follow=(f'For {project["name"]}, did you mean just one task or the entire project? '
                        "What part, if any, did you personally contribute?")
                self.follow=dict(question=follow,project=project["name"],area="ownership",
                                 reason="Clarify scope before recording a denial.",probe=True,confirm_scope=True)
        elif (matched and topic=="program" and level and level>=2 and not probe and not follow
              and turn<10 and hit["type"]=="code" and not any(
                  r["repo"]==hit["repo"] and r["topic"]=="git" for r in self.rows)):
            sha=self.last_change(hit)
            follow=(f'In {project["name"]}, what changed in revision {sha[:10]} at '
                    f'{hit["path"]} line {hit["start_line"]}, and which part, if any, was yours?')
            self.follow=dict(question=follow,project=project["name"],area="ownership",probe=True,
                             reason="Connect this explanation to a specific revision.",
                             evidence=[hit,dict(type="commit",repo=hit["repo"],commit=sha)])
        self.rows.append(dict(question=q,topic=topic,repo=project["repo"] if project else None,
                              status=status,fact=fact,level=level,answer=candidate_answer.strip(),
                              review_label=semantic["label"] if semantic else None,
                              retrieval=semantic.get("retrieval") if semantic else None,
                              probe=probe,matched=matched,evidence=evidence,assessment=assessment,
                              disclaimer=denial,confirmed=confirmed))
        return dict(assessment=assessment,follow_up=follow,evidence=evidence,
                    check=semantic["label"] if semantic else status,level=level)

    def notes(self):
        return live_notes(self.rows)

    def last_change(self,code):
        line=code["start_line"]
        data=git(self.paths[code["repo"]],"blame","--porcelain","-L",f"{line},{line}",
                 "main","--",code["path"])
        return data.split()[0].decode("ascii")

    def report(self):
        active=[r for n,r in enumerate(self.rows) if not r["fact"] or not any(
                later["fact"]==r["fact"] for later in self.rows[n+1:])]
        projects=[]
        evidence=[]
        for p in self.order:
            repo=p["repo"]
            rows=[r for r in active if r["repo"]==repo]
            decision,ev,reason=contribution(rows,p,self.authors[repo],self.last_change)
            projects.append(dict(name=p["name"],repo=repo,verdict=decision,evidence=ev,reason=reason))
            if decision=="Author":
                evidence.extend(ev)
        decisions={p["verdict"] for p in projects}
        verdict=next(iter(decisions)) if len(decisions)==1 else "Inconclusive"
        fit=[]
        for k,w in self.criteria:
            key=area(k.split(":")[0])
            topic_rows=[r for r in active if key and r["topic"]==key]
            score=best(topic_rows)
            fit.append(dict(requirement=k,coverage="supported" if score["level"] else
                            ("insufficient" if topic_rows else "not covered"),**score))
        skills=dict(ownership=dict(level=2 if evidence else None,evidence=evidence),
                    understanding=best(r for r in active if r["topic"] in ("program","testing","storage","http")),
                    design_reasoning=best(r for r in active if r["topic"]=="design"))
        return dict(verdict=verdict,evidence=[e for p in projects for e in p["evidence"]] if verdict!="Inconclusive" else [],
            summary=f"{len(self.rows)} replies. {len(evidence)//4}/{len(projects)} projects have linked contribution evidence. "
                    "Null levels indicate missing or insufficient evidence. Git identity and model judgments require review. "
                    f"Job requirements without a question: {sum(x['coverage']=='not covered' for x in fit)}. "
                    f"Asked without sufficient evidence: {sum(x['coverage']=='insufficient' for x in fit)}.",
            projects=projects,skills=skills,job_fit=fit,
            engine=getattr(self,"engine","rules"),notes=self.notes(),
            heuristics=heuristics(self.order,self.rows,self.criteria))
