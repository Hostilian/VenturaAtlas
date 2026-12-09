"""Authenticated, loopback-only HTTP API. No CORS, no remote bind."""
import json, secrets, hmac, argparse, os
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlparse,parse_qs
import brain,knowledge,search_index
def keyfile():return brain.home()/"owner.token"
def owner_key():
    f=keyfile();f.parent.mkdir(parents=True,exist_ok=True)
    try:
        with f.open("x",encoding="ascii") as out:out.write(secrets.token_urlsafe(32))
    except FileExistsError:pass
    token=f.read_text(encoding="ascii").strip()
    if len(token)<32:raise ValueError("Invalid local token file")
    return token
def make_server(path=None,token=None,port=0):
    token=token or owner_key()
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*a):pass
        def respond(self,status,payload):
            body=json.dumps(payload,ensure_ascii=False).encode()
            self.send_response(status);self.send_header("Content-Type","application/json; charset=utf-8");self.send_header("Cache-Control","no-store");self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
        def handle_request(self):
            if self.headers.get("Host") not in (f"127.0.0.1:{self.server.server_port}",f"localhost:{self.server.server_port}"):
                return self.respond(403,{"error":"Invalid host"})
            origin=self.headers.get("Origin")
            if origin and origin!="http://"+self.headers.get("Host",""):return self.respond(403,{"error":"Browser origin not permitted"})
            u=urlparse(self.path)
            assets={"/app":("app.html","text/html; charset=utf-8"),"/app.css":("app.css","text/css; charset=utf-8"),"/app.js":("app.js","text/javascript; charset=utf-8")}
            if self.command=="GET" and u.path in assets:
                name,ctype=assets[u.path];body=(brain.APP/name).read_bytes()
                self.send_response(200);self.send_header("Content-Type",ctype);self.send_header("Content-Length",str(len(body)));self.send_header("Cache-Control","no-store")
                self.send_header("Content-Security-Policy","default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; form-action 'none'; frame-ancestors 'none'; base-uri 'none'")
                self.send_header("X-Content-Type-Options","nosniff");self.send_header("Referrer-Policy","no-referrer");self.end_headers();self.wfile.write(body);return
            auth=self.headers.get("Authorization","")
            if not auth.startswith("Bearer "):return self.respond(401,{"error":"Authentication required"})
            supplied=auth[7:];u=urlparse(self.path);q=parse_qs(u.query)
            c=brain.connect(path)
            try:
                if u.path=="/v1/shared" and self.command=="GET":
                    notes=brain.peer_notes(c,supplied)
                    return self.respond(200,{"notes":notes}) if notes is not None else self.respond(403,{"error":"Invalid peer token"})
                if not hmac.compare_digest(supplied,token):return self.respond(403,{"error":"Owner authorization required"})
                if self.command=="GET":
                    if u.path=="/v1/status":return self.respond(200,{"profile":brain.PROFILE["id"],"counts":brain.count(c)})
                    if u.path=="/v1/search":return self.respond(200,brain.search(c,q.get("q",[""])[0],q.get("kind",[""])[0],q.get("limit",[100])[0]))
                    if u.path=="/v1/ranked":return self.respond(200,search_index.ranked(c,q.get("q",[""])[0],q.get("kind",[""])[0],q.get("limit",[50])[0]))
                    if u.path=="/v1/node":
                        n=brain.get(c,q.get("id",[""])[0]);return self.respond(200,n) if n else self.respond(404,{"error":"Unknown record"})
                    if u.path=="/v1/neighborhood":return self.respond(200,knowledge.neighborhood(c,q.get("id",[""])[0],q.get("depth",[2])[0],q.get("limit",[60])[0]))
                    if u.path=="/v1/graph":return self.respond(200,brain.graph(c,q.get("id",[""])[0]))
                if self.command=="POST":
                    if self.headers.get("Content-Type","").split(";")[0]!="application/json":return self.respond(415,{"error":"JSON required"})
                    n=int(self.headers.get("Content-Length","0"))
                    if not 0<n<=100000:return self.respond(413,{"error":"Invalid body size"})
                    data=json.loads(self.rfile.read(n))
                    if not isinstance(data,dict):raise ValueError("Expected JSON object")
                    if u.path=="/v1/local":return self.respond(200,brain.save(c,**data))
                    if u.path=="/v1/link":brain.link(c,**data);return self.respond(200,{"ok":True})
                return self.respond(404,{"error":"Unknown endpoint"})
            except (ValueError,TypeError,KeyError):return self.respond(400,{"error":"Invalid request"})
            finally:c.close()
        do_GET=do_POST=handle_request
    return ThreadingHTTPServer(("127.0.0.1",port),Handler)
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--port",type=int,default=brain.PROFILE["port"]);args=a.parse_args()
    s=make_server(port=args.port);print("Local API listening on 127.0.0.1:"+str(s.server_port),flush=True)
    try:s.serve_forever()
    except KeyboardInterrupt:pass
    finally:s.server_close()
