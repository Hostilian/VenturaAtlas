"""Minimal read-only MCP stdio adapter. Enable explicitly in a trusted local client."""
import json,sys
import brain,knowledge,search_index
TOOLS=[
 {"name":"search_brain","description":"Search this local profile; may return private content. Use only for the user's requested scope.","inputSchema":{"type":"object","properties":{"q":{"type":"string"},"kind":{"type":"string"},"limit":{"type":"integer"}},"additionalProperties":False}},
 {"name":"brain_graph","description":"Read selected node and its connections from this profile.","inputSchema":{"type":"object","properties":{"id":{"type":"string"}},"required":["id"],"additionalProperties":False}},
 {"name":"brain_get","description":"Read one selected record from this local profile; may contain private content.","inputSchema":{"type":"object","properties":{"id":{"type":"string"}},"required":["id"],"additionalProperties":False}},
 {"name":"brain_status","description":"Return local counts, not content.","inputSchema":{"type":"object","properties":{},"additionalProperties":False}},
]
def dispatch(req):
    method=req.get("method")
    if method=="initialize":return {"protocolVersion":"2024-11-05","capabilities":{"tools":{}},"serverInfo":{"name":"local-brain-"+brain.PROFILE["id"],"version":"0.1.0"}}
    if method=="ping":return {}
    if method=="tools/list":return {"tools":TOOLS}
    if method=="tools/call":
        p=req.get("params",{});name=p.get("name");a=p.get("arguments",{})
        c=brain.connect()
        try:
            if name=="search_brain":data=search_index.ranked(c,a.get("q",""),a.get("kind",""),min(int(a.get("limit",30)),100))
            elif name=="brain_graph":data=knowledge.neighborhood(c,a["id"],depth=2,limit=30)
            elif name=="brain_get":data=brain.get(c,a["id"])
            elif name=="brain_status":data=brain.count(c)
            else:raise ValueError("Unknown tool")
            return {"content":[{"type":"text","text":json.dumps(data,ensure_ascii=False)}]}
        finally:c.close()
    raise ValueError("Unknown method")
def main():
    for line in sys.stdin:
        try:
            req=json.loads(line)
            if "id" not in req:continue
            try:r={"jsonrpc":"2.0","id":req["id"],"result":dispatch(req)}
            except Exception:r={"jsonrpc":"2.0","id":req["id"],"error":{"code":-32602,"message":"Invalid or unsupported request"}}
            print(json.dumps(r,ensure_ascii=True),flush=True)
        except (ValueError,TypeError):continue
if __name__=="__main__":main()
