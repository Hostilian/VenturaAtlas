"""Read-only, explicitly scoped local Markdown indexing and multi-hop graph."""
import hashlib, json, os, re, subprocess, posixpath
from pathlib import Path
from urllib.parse import unquote
import brain

PREFIXES={
 "ventura":("ideas/","docs/","decisions/","validation-plans/"),
 "life-index":("cases/","docs/","ideas/","outreach/","evidence/"),
}
MAX_BYTES=128*1024
def ident(kind,value):return kind+":"+hashlib.sha256(value.encode("utf-8")).hexdigest()[:32]
def index_documents(c,repo=brain.REPO):
    repo=Path(repo).resolve()
    prefixes=PREFIXES[brain.PROFILE["id"]]
    result=subprocess.run(["git","-C",str(repo),"ls-files","-z","--",*prefixes],capture_output=True,check=True)
    names=sorted(set(result.stdout.decode("utf-8").split("\0"))-{""})
    docs={}; links=[]; skipped=0; groups={}
    for rel in names:
        if not rel.endswith(".md") or not rel.startswith(prefixes):continue
        p=repo/rel
        try:
            if p.is_symlink() or not p.resolve().is_relative_to(repo) or not p.is_file() or p.stat().st_size>MAX_BYTES:
                skipped+=1;continue
            raw=p.read_bytes()
            if len(raw)>MAX_BYTES:skipped+=1;continue
            body=raw.decode("utf-8-sig")
        except (OSError,UnicodeError):skipped+=1;continue
        title=next((x[2:].strip() for x in body.splitlines() if x.startswith("# ") and x[2:].strip()),p.stem)[:500]
        nid=ident("document",rel); group=rel.split("/",1)[0];gid=ident("collection",group)
        docs[rel]=(nid,title,body,hashlib.sha256(raw).hexdigest())
        groups[gid]=group
        links.append((nid,gid,"collection","document-index"))
    # Explicit Markdown relative links only. No external URL fetching.
    for rel,(nid,title,body,digest) in docs.items():
        for match in re.finditer(r"\]\(([^\s)]+)\)",body):
            target=unquote(match.group(1).split("#",1)[0])
            if not target or "://" in target or target.startswith(("/", "\\")):continue
            normalized=posixpath.normpath(posixpath.join(posixpath.dirname(rel),target))
            if normalized in docs and normalized!=rel:links.append((nid,docs[normalized][0],"document link","document-index"))
    if brain.PROFILE["id"]=="ventura":
        data=json.loads((repo/brain.PROFILE["source"]).read_text(encoding="utf-8-sig"))
        for r in data["ideas"]:
            rel="ideas/"+str(r.get("slug",""))+".md"; target="idea:"+str(r["id"])
            if rel in docs and brain.get(c,target):links.append((docs[rel][0],target,"source idea","document-index"))
    with c:
        c.execute("UPDATE nodes SET active=0 WHERE source LIKE 'document:%' OR source='document-index'")
        c.execute("DELETE FROM edges WHERE source='document-index'")
        for gid,group in groups.items():
            c.execute("""INSERT INTO nodes(id,kind,title,body,status,source,source_date,updated) VALUES(?, 'collection', ?, '', '', 'document-index','',?)
            ON CONFLICT(id) DO UPDATE SET title=excluded.title,updated=excluded.updated,active=1""",(gid,group,brain.now()))
        for rel,(nid,title,body,digest) in docs.items():
            c.execute("""INSERT INTO nodes(id,kind,title,body,status,source,source_date,updated) VALUES(?,'document',?,?,'indexed',?,'',?)
            ON CONFLICT(id) DO UPDATE SET title=excluded.title,body=excluded.body,status=excluded.status,updated=excluded.updated,active=1""",(nid,title,body,"document:"+rel+"#sha256="+digest,brain.now()))
        c.executemany("INSERT OR IGNORE INTO edges VALUES(?,?,?,?)",links)
    return {"documents":len(docs),"collections":len(groups),"links":len(set(links)),"skipped":skipped}
def neighborhood(c,center,depth=2,limit=60):
    depth=min(max(int(depth),1),3);limit=min(max(int(limit),1),120)
    if not brain.get(c,center):raise ValueError("Unknown node")
    ids={center};queue=[(center,0)];edges={}
    while queue and len(ids)<limit:
        node,dist=queue.pop(0)
        if dist>=depth:continue
        for e in brain.graph(c,node,min(limit,100))["edges"]:
            other=e["b"] if e["a"]==node else e["a"]
            if other not in ids:
                if len(ids)>=limit:continue
                ids.add(other);queue.append((other,dist+1))
            edges[(e["a"],e["b"],e["relation"],e["source"])]=e
    # Return short metadata, not full document bodies, to keep graph responsive.
    nodes=[]
    for nid in sorted(ids):
        n=brain.get(c,nid)
        nodes.append({k:n[k] for k in ("id","kind","title","status","source")})
    return {"center":center,"depth":depth,"nodes":nodes,"edges":list(edges.values()),"bounded":True}
