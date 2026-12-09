"""Local command line for explicit operations; no automatic sending or publishing."""
import argparse,json,os
from pathlib import Path
import brain,api,knowledge

def emit(x):print(json.dumps(x,ensure_ascii=True,indent=2))
def main():
    a=argparse.ArgumentParser(description="Local Second Brain")
    s=a.add_subparsers(dest="cmd",required=True)
    s.add_parser("sync");s.add_parser("status");s.add_parser("index-documents")
    q=s.add_parser("search");q.add_argument("query",nargs="?",default="");q.add_argument("--kind",default="");q.add_argument("--limit",type=int,default=50)
    g=s.add_parser("graph");g.add_argument("id")
    n=s.add_parser("note");n.add_argument("title");n.add_argument("--body-file",type=Path);n.add_argument("--id");n.add_argument("--kind",choices=["note","task"],default="note");n.add_argument("--due");n.add_argument("--status",choices=["open","done"],default="open")
    l=s.add_parser("link");l.add_argument("a");l.add_argument("b");l.add_argument("--relation",default="related")
    b=s.add_parser("backup");b.add_argument("destination",type=Path)
    p=s.add_parser("peer-create");p.add_argument("name")
    p=s.add_parser("peer-grant");p.add_argument("peer");p.add_argument("node");p.add_argument("--confirm-share",action="store_true")
    p=s.add_parser("peer-revoke");p.add_argument("peer")
    p=s.add_parser("export-note");p.add_argument("node");p.add_argument("destination",type=Path);p.add_argument("--confirm-share",action="store_true")
    args=a.parse_args();c=brain.connect()
    try:
        if args.cmd=="sync":emit(brain.snapshot(c))
        elif args.cmd=="index-documents":emit(knowledge.index_documents(c))
        elif args.cmd=="status":emit({"profile":brain.PROFILE["id"],"counts":brain.count(c)})
        elif args.cmd=="search":emit(brain.search(c,args.query,args.kind,args.limit))
        elif args.cmd=="graph":emit(brain.graph(c,args.id))
        elif args.cmd=="note":emit(brain.save(c,args.title,args.body_file.read_text(encoding="utf-8") if args.body_file else "",args.kind,args.due,args.id,args.status))
        elif args.cmd=="link":brain.link(c,args.a,args.b,args.relation);emit({"ok":True})
        elif args.cmd=="backup":brain.backup(c,args.destination);emit({"ok":True})
        elif args.cmd=="peer-create":
            peer,token=brain.peer_create(c,args.name)
            path=brain.home()/("peer-"+peer+".token")
            try:
                with path.open("x",encoding="ascii") as f:f.write(token)
            except Exception:brain.revoke(c,peer);raise
            emit({"peer_id":peer,"token_saved_locally":True,"note":"No connection or sharing enabled. Token file is under the private application data directory."})
        elif args.cmd=="peer-grant":
            if not args.confirm_share:raise ValueError("Review the selected local note and explicitly add --confirm-share")
            brain.grant(c,args.peer,args.node);emit({"ok":True,"note":"Grant is live while peer endpoint is reachable. No external send occurred."})
        elif args.cmd=="peer-revoke":
            brain.revoke(c,args.peer);emit({"ok":True})
        elif args.cmd=="export-note":
            if not args.confirm_share:raise ValueError("Explicit --confirm-share required")
            note=brain.shareable(c,args.node)
            with args.destination.open("x",encoding="utf-8") as f:json.dump({"schema":"local-brain-note-v1","note":note},f,ensure_ascii=False,indent=2)
            emit({"ok":True,"note":"Local file created; no external send."})
    finally:c.close()
if __name__=="__main__":main()
