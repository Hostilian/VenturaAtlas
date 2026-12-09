import tempfile,unittest,subprocess,json,threading,urllib.request,urllib.error
from pathlib import Path
import brain,api,knowledge,search_index
class KnowledgeTest(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.c=brain.connect(self.root/"fixture.sqlite3")
 def tearDown(self):
  self.c.close();self.tmp.cleanup()
 def test_fulltext_updates(self):
  n=brain.save(self.c,"Café planning","Orchard soil monitoring")
  self.assertEqual(search_index.ranked(self.c,"cafe")[0]["id"],n["id"])
  self.assertEqual(search_index.ranked(self.c,"orchard monitor")[0]["id"],n["id"])
  brain.save(self.c,"Changed title","Updated body",id=n["id"])
  self.assertEqual(search_index.ranked(self.c,"orchard"),[])
  self.assertEqual(search_index.ranked(self.c,"updated")[0]["id"],n["id"])
 def test_bounded_connections(self):
  ids=[brain.save(self.c,f"Node {i}")["id"] for i in range(5)]
  for a,b in zip(ids,ids[1:]):brain.link(self.c,a,b)
  g=knowledge.neighborhood(self.c,ids[0],depth=2,limit=20)
  self.assertEqual(len(g["nodes"]),3);self.assertEqual(len(g["edges"]),2)
  self.assertNotIn("body",g["nodes"][0]);self.assertEqual(len(knowledge.neighborhood(self.c,ids[0],3,2)["nodes"]),2)
 def test_document_index_scope_and_removal(self):
  repo=self.root/"repo";repo.mkdir();subprocess.run(["git","init","-q",str(repo)],check=True)
  prefix=knowledge.PREFIXES[brain.PROFILE["id"]][0].strip("/")
  d=repo/prefix;d.mkdir();a=d/"a.md";b=d/"b.md"
  a.write_text("# Fixture A\n[Link](b.md)\nSearchable fixture.",encoding="utf-8");b.write_text("# Fixture B",encoding="utf-8")
  (repo/"unrelated.md").write_text("# Private unrelated",encoding="utf-8")
  source=repo/brain.PROFILE["source"];source.parent.mkdir(parents=True,exist_ok=True)
  source.write_text(json.dumps({"ideas":[],"tasks":[]}),encoding="utf-8")
  subprocess.run(["git","-C",str(repo),"add","."],check=True)
  orig=a.read_bytes();r=knowledge.index_documents(self.c,repo);self.assertEqual(r["documents"],2)
  self.assertEqual(a.read_bytes(),orig);self.assertEqual(len(search_index.ranked(self.c,"searchable")),1)
  n=search_index.ranked(self.c,"Fixture A")[0];self.assertTrue(any(e["relation"]=="document link" for e in knowledge.neighborhood(self.c,n["id"])["edges"]))
  with self.assertRaises(ValueError):brain.shareable(self.c,n["id"])
  b.unlink();knowledge.index_documents(self.c,repo);self.assertEqual(brain.count(self.c)["document"],1)
 def test_companion_security(self):
  server=api.make_server(self.root/"fixture.sqlite3","synthetic-owner")
  t=threading.Thread(target=server.serve_forever,daemon=True);t.start();base=f"http://127.0.0.1:{server.server_port}"
  def get(path,headers={}):
   try:
    with urllib.request.urlopen(urllib.request.Request(base+path,headers=headers),timeout=4) as r:return r.status,r.read(),r.headers
   except urllib.error.HTTPError as e:return e.code,e.read(),e.headers
  try:
   code,body,h=get("/app");self.assertEqual(code,200);self.assertIn(b"Unlock",body);self.assertIn("frame-ancestors 'none'",h["Content-Security-Policy"])
   self.assertEqual(get("/v1/ranked")[0],401)
   self.assertEqual(get("/v1/ranked",{"Authorization":"Bearer synthetic-owner","Origin":"https://evil.example"})[0],403)
   self.assertEqual(get("/v1/ranked",{"Authorization":"Bearer synthetic-owner","Origin":base})[0],200)
   self.assertEqual(get("/owner.token")[0],401)
  finally:server.shutdown();server.server_close();t.join()
if __name__=="__main__":unittest.main()
