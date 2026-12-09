"""Local full-text index and ranked search. Falls back to substring matching."""
import re
import brain

def ensure(c):
    try:
        c.execute("CREATE VIRTUAL TABLE IF NOT EXISTS brain_fts USING fts5(id UNINDEXED,title,body,kind UNINDEXED, tokenize='unicode61 remove_diacritics 2')")
    except Exception:return False
    c.executescript("""
    CREATE TRIGGER IF NOT EXISTS brain_fts_insert AFTER INSERT ON nodes WHEN new.active=1 BEGIN
       INSERT INTO brain_fts(id,title,body,kind) VALUES(new.id,new.title,new.body,new.kind);
    END;
    CREATE TRIGGER IF NOT EXISTS brain_fts_delete AFTER DELETE ON nodes BEGIN
       DELETE FROM brain_fts WHERE id=old.id;
    END;
    CREATE TRIGGER IF NOT EXISTS brain_fts_update AFTER UPDATE OF title,body,kind,active ON nodes BEGIN
       DELETE FROM brain_fts WHERE id=old.id;
       INSERT INTO brain_fts(id,title,body,kind) SELECT new.id,new.title,new.body,new.kind WHERE new.active=1;
    END;
    """)
    if c.execute("SELECT COUNT(*) FROM brain_fts").fetchone()[0]!=c.execute("SELECT COUNT(*) FROM nodes WHERE active=1").fetchone()[0]:
        with c:
            c.execute("DELETE FROM brain_fts")
            c.execute("INSERT INTO brain_fts(id,title,body,kind) SELECT id,title,body,kind FROM nodes WHERE active=1")
    return True

def ranked(c,q="",kind="",limit=50):
    limit=max(1,min(int(limit),100))
    terms=re.findall(r"[^\W_]+",str(q)[:300],flags=re.UNICODE)[:12]
    if not terms or not ensure(c):
        return [{**{k:v for k,v in n.items() if k!="body"},"excerpt":n["body"][:400]} for n in brain.search(c,q,kind,limit)]
    query=" AND ".join('"'+term+'"'+"*" for term in terms)
    results=brain.rows(c,"""SELECT n.id,n.kind,n.title,n.status,n.source,n.source_date,n.updated,n.due,
        substr(n.body,1,400) AS excerpt FROM brain_fts f JOIN nodes n ON n.id=f.id
        WHERE brain_fts MATCH ? AND n.active=1 AND (?='' OR n.kind=?)
        ORDER BY bm25(brain_fts,0,6,1,0),n.title LIMIT ?""",(query,kind,kind,limit))
    return results
