import unittest,tempfile,threading,json,urllib.request,urllib.error,datetime as dt
from pathlib import Path
import brain,api,mcp_server
class BrainTest(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/"test.sqlite3";self.c=brain.connect(self.path)
 def tearDown(self):
  self.c.close();self.tmp.cleanup()
 def test_notes_search_graph_and_due(self):
  a=brain.save(self.c,"Fixture note","searchable body");b=brain.save(self.c,"Fixture task",kind="task",due="2001-01-01T10:00:00+00:00")
  brain.link(self.c,a["id"],b["id"]);self.assertEqual(len(brain.graph(self.c,a["id"])["edges"]),1)
  self.assertEqual(len(brain.search(self.c,"searchable")),1);self.assertEqual(len(brain.reminders(self.c)),1)
  brain.mark_reminded(self.c,b["id"]);self.assertEqual(brain.reminders(self.c),[])
  brain.save(self.c,b["title"],kind="task",due="2001-01-02T10:00:00+00:00",id=b["id"]);self.assertEqual(len(brain.reminders(self.c)),1)
  with self.assertRaises(ValueError):brain.save(self.c,"Invalid",kind="task",due="2026-01-01")
 def test_snapshot_readonly_idempotent(self):
  root=Path(self.tmp.name);src=root/brain.PROFILE["source"];src.parent.mkdir(parents=True)
  kind=brain.PROFILE["source_kind"];obj={"as_of_date":"2026-01-01","ideas":[{"id":"x","name":"Fixture","category":"Test","relatedIdeaIds":[]}]} if kind=="idea" else {"as_of_date":"2026-01-01","tasks":[{"id":"x","title":"Fixture","category":"Test","due":"2026-01-02"}]}
  src.write_text(json.dumps(obj),encoding="utf-8");before=src.read_bytes()
  brain.snapshot(self.c,root);brain.snapshot(self.c,root);self.assertEqual(brain.count(self.c)[kind],1)
  self.assertEqual(src.read_bytes(),before);self.assertEqual(brain.reminders(self.c),[])
  with self.assertRaises(ValueError):brain.save(self.c,"edit",id=kind+":x")
  with self.assertRaises(ValueError):brain.shareable(self.c,kind+":x")
  self.assertEqual(len(brain.graph(self.c,kind+":x")["edges"]),1)
 def test_peer_isolation_and_revocation(self):
  a=brain.save(self.c,"Shareable","fixture");b=brain.save(self.c,"Private","fixture")
  p,t=brain.peer_create(self.c,"Test");self.assertEqual(brain.peer_notes(self.c,t),[])
  brain.grant(self.c,p,a["id"]);self.assertEqual([x["id"] for x in brain.peer_notes(self.c,t)],[a["id"]])
  brain.revoke(self.c,p);self.assertIsNone(brain.peer_notes(self.c,t))
 def test_backup(self):
  brain.save(self.c,"Fixture");dst=Path(self.tmp.name)/"backup.sqlite3";brain.backup(self.c,dst)
  other=brain.connect(dst)
  try:self.assertEqual(brain.count(other),{"note":1})
  finally:other.close()
  with self.assertRaises(ValueError):brain.backup(self.c,dst)
 def test_api_security(self):
  owner="test-owner-token";server=api.make_server(self.path,owner)
  thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
  base=f"http://127.0.0.1:{server.server_port}"
  def req(path,token=None,data=None,extra=None):
   headers=extra or {}
   if token:headers["Authorization"]="Bearer "+token
   if data is not None:headers["Content-Type"]="application/json"
   try:
    with urllib.request.urlopen(urllib.request.Request(base+path,data=json.dumps(data).encode() if data is not None else None,headers=headers),timeout=4) as r:return r.status,json.load(r)
   except urllib.error.HTTPError as e:return e.code,json.load(e)
  try:
   self.assertEqual(req("/v1/status")[0],401)
   self.assertEqual(req("/v1/status",owner,extra={"Origin":"http://evil.test"})[0],403)
   self.assertEqual(req("/v1/status",owner,extra={"Host":"evil.test"})[0],403)
   self.assertEqual(req("/v1/status","wrong")[0],403)
   code,n=req("/v1/local",owner,{"title":"Local fixture"});self.assertEqual(code,200)
   peer,t=brain.peer_create(self.c,"Test");brain.grant(self.c,peer,n["id"])
   self.assertEqual(req("/v1/search",t)[0],403)
   self.assertEqual(req("/v1/local",t,{"title":"Forbidden"})[0],403)
   self.assertEqual(len(req("/v1/shared",t)[1]["notes"]),1)
   brain.revoke(self.c,peer);self.assertEqual(req("/v1/shared",t)[0],403)
   self.assertEqual(req("/v1/graph?id="+n["id"],owner)[0],200)
  finally:server.shutdown();server.server_close();thread.join()
 def test_mcp_schema(self):
  self.assertEqual(mcp_server.dispatch({"method":"initialize"})["protocolVersion"],"2024-11-05")
  self.assertEqual({t["name"] for t in mcp_server.dispatch({"method":"tools/list"})["tools"]},{"search_brain","brain_graph","brain_get","brain_status"})
if __name__=="__main__":unittest.main()
