import re, json
from copy import deepcopy
from collections import Counter
import ast, base64
from urllib.parse import urlsplit, quote
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from tree_sitter import Language, Parser
import tree_sitter_javascript, tree_sitter_java
MAX_FILES = 6

def github5(link):
    u = urlsplit(link.strip())
    if u.scheme != "https" or u.netloc.lower() not in {"github.com","www.github.com"}:
        raise ValueError("Use https://github.com/owner or https://github.com/owner/repo")
    parts = u.path.strip("/").split("/")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}",parts[0]) or len(parts)>2:
        raise ValueError("Use the profile or repository root, without /tree or /blob.")
    if len(parts)==2:
        parts[1] = parts[1].removesuffix(".git")
        if parts[1] in {".",".."} or not re.fullmatch(r"[\w.-]{1,100}",parts[1],re.ASCII):
            raise ValueError("Invalid repository name")
    return "/".join(parts)

def api5(path):
    req = Request("https://api.github.com/"+path, headers={
        "User-Agent":"CV-Interview-Practice", "Accept":"application/vnd.github+json"})
    try:
        with urlopen(req,timeout=25) as response:
            body = response.read(9_000_001)
            if len(body)>9_000_000:
                raise ValueError("Response too large. Try a smaller repository.")
            return json.loads(body)
    except HTTPError as ex:
        msg = {404:"Check the public owner/repository and default branch.",
               403:"Access denied or quota reached. Check rate limit reset.",
               429:"Rate limit reached. Retry later.",409:"Repository may be empty."}
        raise RuntimeError(f"GitHub HTTP {ex.code}. "+msg.get(ex.code,"Try again later.")) from ex
    except (URLError,TimeoutError) as ex:
        raise RuntimeError("Check Internet access and retry the failed cell.") from ex

def discover5(targets):
    repos = {}
    for target in targets:
        if "/" in target:
            items = [api5("repos/"+target)]
        else:
            items = api5(f"users/{target}/repos?type=owner&sort=updated&per_page=100")
        for r in items:
            if r.get("private") or ("/" not in target and (r.get("fork") or r.get("archived"))):
                continue
            full = github5("https://github.com/"+r["full_name"])
            repos[full.lower()] = full
    return sorted(repos.values())

def norm5(value):
    return re.sub("[^a-z0-9]", "", value.lower())

def match5(cv,repos,overrides):
    result = {}
    names = [p["name"] for p in cv["projects"]]
    if len(names)!=len(set(names)) or set(overrides)-set(names):
        raise ValueError("Review project names in your repository mapping.")
    for name in names:
        if name in overrides:
            candidates = [r for r in repos if r.lower()==overrides[name].lower()]
        else:
            candidates = [r for r in repos if norm5(name) and norm5(r.split("/")[-1])==norm5(name)]
        if len(candidates)==1:
            result[name]=candidates[0]
    return result

def words5(text):
    terms = re.findall(r"[a-z0-9]+", re.sub(r"([a-z])([A-Z])",r"\1 \2",text).lower())
    return {w.rstrip("s") for w in terms if len(w)>2 and w not in
            "and the for from that this with using used built implemented developed added class function".split()}

def fetch5(repo,claims):
    root = "repos/"+repo
    sha = api5(root+"/commits?per_page=1")[0]["sha"]
    tree = api5(root+"/git/trees/"+sha+"?recursive=1")
    wanted = words5(" ".join(claims))
    def eligible(f):
        path = f["path"].lower()
        return (f["type"]=="blob" and f.get("mode") in {"100644","100755"}
            and 0 < f.get("size",0) <= 160000
            and path.endswith((".py",".js",".jsx",".java",".mjs"))
            and not path.endswith(".min.js")
            and not set(path.split("/")) & {"vendor","node_modules","dist","build",".venv","venv","generated","site-packages"})
    def rank(f):
        p=f["path"]
        return ("test" in p.lower(),-len(words5(p)&wanted),len(p),p)
    files = sorted(filter(eligible,tree["tree"]),key=rank)
    result = {}
    for f in files[:MAX_FILES]:
        obj = api5(root+"/git/blobs/"+f["sha"])
        if obj.get("encoding")!="base64":
            continue
        try:
            result[f["path"]] = base64.b64decode(obj["content"]).decode("utf-8-sig")
        except UnicodeDecodeError:
            continue
    return dict(repo=repo,sha=sha,files=result)

def functions5(path,code):
    if path.lower().endswith(".py"):
        try:
            tree = ast.parse(code)
        except (SyntaxError, ValueError, RecursionError):
            return
        for n in ast.walk(tree):
            if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)):
                yield n.name,n.lineno,n.end_lineno
    else:
        lang = tree_sitter_java if path.lower().endswith(".java") else tree_sitter_javascript
        stack = [Parser(Language(lang.language())).parse(code.encode()).root_node]
        while stack:
            n = stack.pop()
            stack.extend(n.named_children)
            if n.type in {"method_declaration","function_declaration","method_definition","arrow_function","function_expression"}:
                key = n.child_by_field_name("name")
                if not key and n.parent:
                    key = n.parent.child_by_field_name("name")
                if key and not n.has_error:
                    yield key.text.decode(),n.start_point.row+1,n.end_point.row+1

def index5(source):
    snippets=[]
    for path,text in source["files"].items():
        lines=text.split("\n")
        for fn,start,end in functions5(path,text):
            if end<=start or end-start>500 or len(fn)>100:
                continue
            last=min(end,start+34)
            chunk=lines[start-1:last]
            while chunk and len("\n".join(chunk))>2400:
                chunk.pop()
            if len(chunk)<2:
                continue
            last=start+len(chunk)-1
            url=f"https://github.com/{source['repo']}/blob/{source['sha']}/{quote(path)}#L{start}-L{last}"
            snippets.append(dict(fn=fn,path=path,start=start,end=last,url=url,code="\n".join(chunk)))
    return snippets

def link5(claims,items):
    linked=[]
    for claim in claims:
        keys=words5(claim)
        def score(item):
            return (3*len(keys&words5(item["fn"])) + len(keys&words5(item["code"])))
        ranked=sorted(items,key=score,reverse=True)
        if ranked and score(ranked[0])>0:
            item=ranked[0]
            linked.append(dict(item,claim=claim,terms=sorted(keys&words5(item["fn"]+" "+item["code"]))))
    return linked
