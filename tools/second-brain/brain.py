"""Local-first knowledge store. No network, no canonical source writes."""
import sqlite3, json, os, hashlib, uuid, datetime as dt, re
from pathlib import Path
APP=Path(__file__).resolve().parent
REPO=APP.parents[1]
PROFILE=json.loads((APP/"profile.json").read_text(encoding="utf-8"))
def now(): return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
def home():
    return Path(os.environ.get("LOCALAPPDATA",Path.home()/".local/share"))/"LocalSecondBrain"/PROFILE["id"]
def dbpath(): return home()/"brain.sqlite3"
def connect(path=None):
    path=Path(path or dbpath()); path.parent.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(path,timeout=10); c.row_factory=sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON");c.execute("PRAGMA journal_mode=WAL")
    c.executescript("""
    CREATE TABLE IF NOT EXISTS nodes(id TEXT PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT '', source TEXT NOT NULL, source_date TEXT NOT NULL DEFAULT '', updated TEXT NOT NULL, due TEXT, reminded INTEGER NOT NULL DEFAULT 0, active INTEGER NOT NULL DEFAULT 1);
    CREATE TABLE IF NOT EXISTS edges(a TEXT REFERENCES nodes(id), b TEXT REFERENCES nodes(id), relation TEXT NOT NULL, source TEXT NOT NULL, PRIMARY KEY(a,b,relation,source));
    CREATE INDEX IF NOT EXISTS nodes_kind ON nodes(kind,active);
    CREATE TABLE IF NOT EXISTS peers(id TEXT PRIMARY KEY, name TEXT NOT NULL, token_hash TEXT NOT NULL UNIQUE, created TEXT NOT NULL, revoked INTEGER NOT NULL DEFAULT 0);
    CREATE TABLE IF NOT EXISTS grants(peer TEXT REFERENCES peers(id),node TEXT REFERENCES nodes(id), PRIMARY KEY(peer,node));
    """)
    return c
def rows(c,sql,args=()): return [dict(r) for r in c.execute(sql,args)]
def count(c): return dict(c.execute("SELECT kind, count(*) FROM nodes WHERE active=1 GROUP BY kind").fetchall())
def search(c,q="",kind="",limit=100):
    q=str(q)[:300]; limit=max(1,min(int(limit),500))
    return rows(c,"SELECT * FROM nodes WHERE active=1 AND (?='' OR kind=?) AND (instr(lower(title),lower(?))>0 OR instr(lower(body),lower(?))>0) ORDER BY CASE WHEN source='local' THEN 0 ELSE 1 END,title COLLATE NOCASE LIMIT ?",(kind,kind,q,q,limit))
def get(c,id): return next(iter(rows(c,"SELECT * FROM nodes WHERE id=? AND active=1",(id,))),None)
def graph(c,id,limit=60):
    n=get(c,id)
    if not n: raise ValueError("Unknown node")
    es=rows(c,"SELECT e.a,e.b,e.relation,e.source FROM edges e JOIN nodes a ON a.id=e.a JOIN nodes b ON b.id=e.b WHERE (e.a=? OR e.b=?) AND a.active=1 AND b.active=1 ORDER BY e.relation,e.a,e.b LIMIT ?",(id,id,min(max(int(limit),1),100)))
    ids={id}|{e["a"] for e in es}|{e["b"] for e in es}
    return {"center":id,"nodes":[get(c,i) for i in sorted(ids)],"edges":es}
def text(v,n=20000):
    if not isinstance(v,str): raise ValueError("Expected text")
    if len(v)>n: raise ValueError("Text too long")
    return v
def due_date(v):
    if not v:return None
    d=dt.datetime.fromisoformat(v)
    if d.tzinfo is None: raise ValueError("Deadline requires timezone offset, e.g. 2026-12-10T09:00:00+00:00")
    return d.astimezone(dt.timezone.utc).isoformat(timespec="seconds")
def save(c,title,body="",kind="note",due=None,id=None,status="open"):
    title=text(title,300).strip();body=text(body)
    if not title or kind not in ("note","task") or status not in ("open","done"): raise ValueError("Invalid local note/task")
    due=due_date(due) if kind=="task" else None
    id=id or "local:"+uuid.uuid4().hex
    old=get(c,id)
    if old and old["source"]!="local": raise ValueError("Imported records are read-only")
    if not id.startswith("local:"): raise ValueError("Only local records can be edited")
    with c:
        c.execute("""INSERT INTO nodes(id,kind,title,body,status,source,updated,due) VALUES(?,?,?,?,?,'local',?,?)
        ON CONFLICT(id) DO UPDATE SET kind=excluded.kind,title=excluded.title,body=excluded.body,status=excluded.status,updated=excluded.updated,due=excluded.due,reminded=CASE WHEN nodes.due IS excluded.due AND nodes.status=excluded.status THEN nodes.reminded ELSE 0 END,active=1""",(id,kind,title,body,status,now(),due))
    return get(c,id)
def link(c,a,b,relation="related"):
    if a==b or not get(c,a) or not get(c,b): raise ValueError("Select two distinct existing nodes")
    relation=text(relation,80).strip()
    if not relation:raise ValueError("Relation required")
    with c:c.execute("INSERT OR IGNORE INTO edges VALUES(?,?,?,'local')",(a,b,relation))
def snapshot(c,repo=REPO):
    """Import selected fields only. Historical life tasks are not live reminders."""
    src=PROFILE["source"]; path=Path(repo)/src
    raw=path.read_bytes(); obj=json.loads(raw.decode("utf-8-sig"))
    kind=PROFILE["source_kind"]; records=obj["ideas" if kind=="idea" else "tasks"]
    if not isinstance(records,list):raise ValueError("Unexpected snapshot schema")
    digest=hashlib.sha256(raw).hexdigest(); source_date=str(obj.get("as_of_date","not supplied"))
    parsed={}; cats={}; relations=[]
    for r in records:
        rid=str(r["id"]); title=text(r["name" if kind=="idea" else "title"],500)
        nid=kind+":"+rid
        if nid in parsed:raise ValueError("Duplicate source ID")
        category=str(r.get("category") or "Uncategorized")[:150]
        cid="category:"+hashlib.sha256(category.encode()).hexdigest()[:20]
        cats[cid]=category
        body=str(r.get("oneSentenceConcept" if kind=="idea" else "next_action") or "")[:20000]
        status=str(r.get("status","unknown"))[:150]
        if kind=="task_snapshot" and r.get("due"):body+="\nHistorical due field: "+str(r["due"])[:300]+" (not verified)"
        parsed[nid]=(nid,kind,title,body,status,src,source_date,now())
        relations.append((nid,cid,"category",src))
        if kind=="idea":
            for related in r.get("relatedIdeaIds") or []:relations.append((nid,"idea:"+str(related),"related source idea",src))
    for cid,cat in cats.items():parsed[cid]=(cid,"category",cat,"Imported grouping","",src,source_date,now())
    with c:
        c.execute("UPDATE nodes SET active=0 WHERE source=?",(src,))
        c.execute("DELETE FROM edges WHERE source=?",(src,))
        c.executemany("""INSERT INTO nodes(id,kind,title,body,status,source,source_date,updated) VALUES(?,?,?,?,?,?,?,?)
        ON CONFLICT(id) DO UPDATE SET title=excluded.title,body=excluded.body,status=excluded.status,source_date=excluded.source_date,updated=excluded.updated,active=1""",parsed.values())
        c.executemany("INSERT OR IGNORE INTO edges VALUES(?,?,?,?)",(r for r in relations if r[0] in parsed and r[1] in parsed and r[0]!=r[1]))
    return {"records":len(records),"categories":len(cats),"source":src,"sha256":digest,"source_date":source_date}
def reminders(c):
    return rows(c,"SELECT id,title,due FROM nodes WHERE source='local' AND active=1 AND kind='task' AND status='open' AND due IS NOT NULL AND due<=? AND reminded=0 ORDER BY due",(now(),))
def mark_reminded(c,id):
    with c:c.execute("UPDATE nodes SET reminded=1 WHERE id=? AND source='local' AND kind='task'",(id,))
def backup(c,dest):
    dest=Path(dest)
    if dest.exists():raise ValueError("Backup destination already exists")
    dest.parent.mkdir(parents=True,exist_ok=True)
    out=sqlite3.connect(dest)
    try:c.backup(out)
    finally:out.close()
def shareable(c,id):
    n=get(c,id)
    if not n or n["source"]!="local" or n["kind"]!="note":raise ValueError("Only explicitly selected local notes can be shared")
    return {k:n[k] for k in ("id","title","body","updated")}
def peer_create(c,name):
    import secrets
    name=text(name,100).strip()
    if not name:raise ValueError("Peer name required")
    id=uuid.uuid4().hex; token=secrets.token_urlsafe(32)
    with c:c.execute("INSERT INTO peers(id,name,token_hash,created) VALUES(?,?,?,?)",(id,name,hashlib.sha256(token.encode()).hexdigest(),now()))
    return id,token
def grant(c,peer,id):
    shareable(c,id)
    with c:
        if not c.execute("SELECT 1 FROM peers WHERE id=? AND revoked=0",(peer,)).fetchone():raise ValueError("Unknown/revoked peer")
        c.execute("INSERT OR IGNORE INTO grants VALUES(?,?)",(peer,id))
def revoke(c,peer):
    with c:c.execute("UPDATE peers SET revoked=1 WHERE id=?",(peer,));c.execute("DELETE FROM grants WHERE peer=?",(peer,))
def peer_notes(c,token):
    p=c.execute("SELECT id FROM peers WHERE token_hash=? AND revoked=0",(hashlib.sha256(token.encode()).hexdigest(),)).fetchone()
    if not p:return None
    return rows(c,"SELECT n.id,n.title,n.body,n.updated FROM grants g JOIN nodes n ON n.id=g.node WHERE g.peer=? AND n.active=1 AND n.source='local' AND n.kind='note' ORDER BY n.id",(p["id"],))
