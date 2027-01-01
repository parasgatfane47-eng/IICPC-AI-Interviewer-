"""Check a small set of explicit statements without running any project code."""
import ast
import re


def facts(path, code):
    if path.endswith((".js",".ts")):
        # A positive check only for a literal single-line early return in a named function.
        name=None
        for line,raw in enumerate(code.split("\n"),1):
            m=re.match(r"^(?:export )?function (\w+)\s*\(",raw)
            if m:
                name=m[1]
            if raw.startswith("}"):
                name=None
            guard=re.fullmatch(r"\s*if\s*\(\s*(\w+)\s*(<=|>=|<|>)\s*(\w+)\s*\)\s*return\s+(\w+);?\s*",raw)
            if guard and name:
                yield name,path,line,"guard",guard[1],guard[3],(guard[2],guard[4])
        return
    if not path.endswith(".py") or len(code)>250000:
        return
    try:
        tree=ast.parse(code)
    except (SyntaxError,ValueError,RecursionError):
        return
    for f in ast.walk(tree):
        if not isinstance(f,ast.FunctionDef) or f.decorator_list:
            continue
        body=f.body[1:] if ast.get_docstring(f) is not None else f.body
        # Require an entire straight-line copy, update and return. A conditional
        # update, intervening mutation or custom mapping has different semantics.
        if len(body)==3:
            match body:
                case [ast.Assign(targets=[ast.Name(id=target)],
                                 value=ast.Call(func=ast.Name(id="dict"),args=[ast.Name(id=base)],keywords=[])),
                      ast.Expr(value=ast.Call(func=ast.Attribute(value=ast.Name(id=receiver),attr="update"),
                                              args=[ast.Name(id=other)],keywords=[])),
                      ast.Return(value=ast.Name(id=out))] if target==receiver==out:
                    params={arg.arg for arg in f.args.args+f.args.posonlyargs}
                    if {base,other}<=params and "dict" not in params and len({base,other,target})==3:
                        yield f.name,path,body[0].lineno,"merge",base,other,body[-1].end_lineno
        if len(body)==1 and isinstance(body[0],ast.Return):
            value=body[0].value
            if (isinstance(value,ast.Compare) and len(value.ops)==1 and
                    isinstance(value.left,ast.Name) and isinstance(value.comparators[0],ast.Name)
                    and isinstance(value.ops[0],(ast.Lt,ast.LtE,ast.Gt,ast.GtE,ast.Eq,ast.NotEq))):
                yield f.name,path,value.lineno,"compare",value.left.id,value.comparators[0].id,type(value.ops[0]).__name__
        for stmt in body:
            if not isinstance(stmt,(ast.Return,ast.Expr)):
                continue
            for node in ast.walk(stmt):
                if not isinstance(node,ast.Slice) or node.step or not isinstance(node.lower,ast.Name):
                    continue
                end=node.upper
                if (isinstance(end,ast.BinOp) and isinstance(end.op,ast.Add)
                        and isinstance(end.left,ast.Name) and end.left.id==node.lower.id
                        and isinstance(end.right,ast.Name) and node.lineno==node.end_lineno):
                    yield f.name,path,node.lineno,"slice",node.lower.id,end.right.id,""


def check(facts,repo,question,answer):
    text=re.sub(r"\s+"," ",answer.lower().replace("\x60","")).strip()
    text=re.sub(r"^(?:correction|i was wrong|i made a mistake)[,.:]\s*","",text)
    matches=[]
    for name,path,line,kind,x,y,op in facts:
        if not re.search(r"\b"+re.escape(name)+r"\b",question+" "+text,re.I) and not (
                kind=="merge" and re.search(r"\b(merge|duplicate key|override|priority|precedence)\b",question,re.I)):
            continue
        a,b=map(lambda s:r"\b"+re.escape(s.lower())+r"\b",(x,y))
        if not re.search(a,text) or not re.search(b,text):
            continue
        if re.search(r"\b(not|never|isn't|doesn't|incorrect|wrong|unless|sometimes)\b",text):
            continue
        if kind=="merge":
            def wins(first,second):
                return re.search(first+r"(?:[- ]level)?(?: values?| settings?)? (?:overrides?|wins? over|takes? priority over|takes? precedence over) "+second,text)
            if bool(wins(a,b))==bool(wins(b,a)) or re.search(r"[.;].+\w|\b(?:and|except|unless|but)\b",text):
                continue
            correct=bool(wins(b,a))
            reason=f"With built-in dict, the copy starts with {x}. Updating it with {y} gives {y} priority on shared keys."
        elif kind=="guard":
            sign,value=op
            terms={"<=":r"no (?:greater|higher) than|at most|less than or equal to|<=",
                   ">=":r"no (?:smaller|lower) than|at least|greater than or equal to|>=",
                   "<":r"less than|below|lower than|<",">":r"greater than|above|higher than|>"}
            if not re.search(a+r" (?:is )?(?:"+terms[sign]+r") "+b,text):
                continue
            if not re.search(r"\breturns? "+re.escape(value.lower())+r"(?=[.]?$| when | if )",text):
                continue
            correct=True
            reason=f"The guard returns {value} for {x} {sign} {y}."
        elif kind=="compare":
            rel=re.search(a+r" (?:is )?(equal(?:s| to)?|smaller than|less than|greater than|larger than|below|above|==|<|>) "+b,text)
            val=re.findall(r"\breturns? (true|false)\b",text)
            if not rel or len(val)!=1 or re.search(r"\b(and|or|except)\b",text):
                continue
            order=0 if rel[1].startswith(("equal","==")) else (-1 if rel[1] in ("smaller than","less than","below","<") else 1)
            expected=dict(Gt=order>0,GtE=order>=0,Lt=order<0,LtE=order<=0,Eq=order==0,NotEq=order!=0)[op]
            correct=(val[0]=="true")==expected
            sign=dict(Gt=">",GtE=">=",Lt="<",LtE="<=",Eq="==",NotEq="!=")[op]
            reason=f"For normally ordered numeric inputs, {x} {sign} {y} gives {expected} in that case."
        else:
            def roles(start,size):
                relation=r" (?:is |as |to (?:select |set )?|selects? |sets? |specifies |determines )?(?:the )?"
                return (re.search(start+relation+r"(?:start(?:ing)?|first|skip)",text)
                        and re.search(size+relation+r"(?:cap|limit|maximum|number|page size)",text))
            if roles(b,a) or re.search(r"\bignores? (?:both )?(?:"+a+" and "+b+"|"+b+" and "+a+")",text):
                correct=False
            elif roles(a,b) and not re.search(r"[.;].+\w",text):
                correct=True
            else:
                continue
            reason=f"The slice [{x}:{x} + {y}] starts at {x} and uses {y} for its length."
        status="verified" if correct else "contradicted"
        hit=dict(type="code",repo=repo,path=path,start_line=line,end_line=op if kind=="merge" else line)
        matches.append((status,reason,hit,[repo,path,line,kind,name]))
    if len(matches)==1:
        return matches[0]
