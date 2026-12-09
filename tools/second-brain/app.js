"use strict";
let token="", pending=new AbortController();
const $=id=>document.getElementById(id);
function text(el,value){el.textContent=String(value??"");}
function node(tag,value,cls){const e=document.createElement(tag);text(e,value);if(cls)e.className=cls;return e;}
async function request(path,data){const options={headers:{"Authorization":"Bearer "+token},cache:"no-store",signal:pending.signal};if(data!==undefined){options.method="POST";options.headers["Content-Type"]="application/json";options.body=JSON.stringify(data);}const res=await fetch(path,options);if(!res.ok)throw Error("Request rejected ("+res.status+")");return res.json();}
function message(v){text($("message"),v);}
function lock(){pending.abort();pending=new AbortController();token="";$("q").value="";$("token").value="";$("title").value="";$("body").value="";for(const id of ["results","record","graph","counts"])$(id).replaceChildren();$("workspace").hidden=true;$("editor").hidden=true;$("lock").hidden=true;$("login").hidden=false;message("Locked.");$("token").focus();}
async function counts(){const s=await request("/v1/status");$("counts").replaceChildren(...Object.entries(s.counts).map(([k,v])=>node("span",v+" "+k)));text(document.querySelector("h1"),s.profile==="ventura"?"Venture Atlas Brain":"Life Index Brain");}
async function search(){const data=await request("/v1/ranked?q="+encodeURIComponent($("q").value));$("results").replaceChildren();for(const n of data){const b=node("button",n.title,"result");b.append(node("span",n.kind+" · "+n.status,"meta"));b.onclick=()=>openRecord(n.id).catch(e=>message(e.message));$("results").append(b);}message(data.length+" results");}
function graphView(g){
 const space="http://www.w3.org/2000/svg",svg=document.createElementNS(space,"svg");svg.setAttribute("viewBox","0 0 360 270");svg.setAttribute("role","img");svg.setAttribute("aria-label","Relationship graph. Use the record buttons below for keyboard navigation.");
 const points=new Map([[g.center,[180,135]]]),dist=new Map([[g.center,0]]);
 for(let i=0;i<3;i++)for(const e of g.edges){if(dist.has(e.a)&&!dist.has(e.b))dist.set(e.b,dist.get(e.a)+1);if(dist.has(e.b)&&!dist.has(e.a))dist.set(e.a,dist.get(e.b)+1);}
 for(let ring=1;ring<=3;ring++){const items=g.nodes.filter(n=>n.id!==g.center&&Math.min(3,dist.get(n.id)||3)===ring);items.forEach((n,i)=>{const a=2*Math.PI*i/items.length-Math.PI/2,r=ring===1?52:ring===2?93:120;points.set(n.id,[180+r*Math.cos(a),135+r*Math.sin(a)]);});}
 for(const e of g.edges){if(!points.has(e.a)||!points.has(e.b))continue;const a=points.get(e.a),b=points.get(e.b),l=document.createElementNS(space,"line");for(const [k,v] of Object.entries({x1:a[0],y1:a[1],x2:b[0],y2:b[1],stroke:"currentColor","stroke-opacity":".28"}))l.setAttribute(k,v);svg.append(l);}
 for(const n of g.nodes){const p=points.get(n.id);if(!p)continue;const c=document.createElementNS(space,"circle");c.setAttribute("cx",p[0]);c.setAttribute("cy",p[1]);c.setAttribute("r",n.id===g.center?"10":"5");c.setAttribute("fill",n.id===g.center?"var(--accent)":"var(--muted)");const t=document.createElementNS(space,"title");t.textContent=n.title;c.append(t);c.addEventListener("click",()=>openRecord(n.id).catch(e=>message(e.message)));svg.append(c);}
 return svg;
}

async function openRecord(id){const n=await request("/v1/node?id="+encodeURIComponent(id));$("record").replaceChildren(node("h3",n.title),node("p",n.kind+" · "+n.status,"meta"),node("pre",n.body),node("p","Source: "+n.source,"meta"));const g=await request("/v1/neighborhood?id="+encodeURIComponent(id)+"&depth=2&limit=36");$("graph").replaceChildren(node("h3","Related records · "+(g.nodes.length-1)),graphView(g));for(const other of g.nodes.filter(v=>v.id!==id)){const b=node("button",other.title);b.onclick=()=>openRecord(other.id).catch(e=>message(e.message));$("graph").append(b);}}
$("unlock").onsubmit=async e=>{e.preventDefault();token=$("token").value;$("token").value="";try{await counts();$("login").hidden=true;$("workspace").hidden=false;$("lock").hidden=false;await search();}catch(err){lock();message(err.message);}};
$("lock").onclick=lock;$("query").onsubmit=e=>{e.preventDefault();search().catch(err=>message(err.message));};
$("new").onclick=()=>{$("editor").hidden=false;$("title").focus();};$("cancel").onclick=()=>{$("editor").hidden=true;$("title").value="";$("body").value="";};
$("editor").onsubmit=async e=>{e.preventDefault();try{const n=await request("/v1/local",{title:$("title").value,body:$("body").value,kind:"note"});$("cancel").click();await counts();await search();await openRecord(n.id);message("Saved locally.");}catch(err){message(err.message);}};
window.addEventListener("pagehide",()=>{token="";});
