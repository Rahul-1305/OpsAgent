"use strict";
const $=id=>document.getElementById(id);
let authMode="demo",busy=false;
function make(tag,text,cls){const e=document.createElement(tag);if(text!=null)e.textContent=String(text);if(cls)e.className=cls;return e}
function pill(text,cls=""){return make("span",text,"pill "+cls)}
function note(msg,error=false){$("notice").textContent=msg;$("notice").className=error?"error":""}
function clock(ts){return ts?new Date(ts*1000).toLocaleString():"—"}
function button(text,action,cls="",disabled=false){const b=make("button",text,cls);b.type="button";b.disabled=disabled;b.addEventListener("click",action);return b}
async function api(path,body){const headers={"Content-Type":"application/json","X-Demo-Role":$("role").value};if(authMode==="token")headers.Authorization="Bearer "+$("token").value;const r=await fetch(path,{method:body?"POST":"GET",headers,body:body?JSON.stringify(body):undefined});const data=await r.json();if(!r.ok)throw new Error(typeof data.detail==="string"?data.detail:JSON.stringify(data.detail));return data}
async function perform(action){if(busy)return;busy=true;note("Working…");try{await action();await load()}catch(e){note(e.message,true)}finally{busy=false}}
function empty(target,text){target.replaceChildren(make("p",text,"empty"))}
function render(s){
  for(const [id,key] of [["open","open"],["critical","critical"],["pending","pending"],["calls","tool_calls"]])$(id).textContent=s.stats[key];
  $("inbox-count").textContent=s.stats.pending+" pending";
  $("audit-status").textContent=s.stats.audit_valid?"Chain verified":"Chain invalid";
  $("audit-status").className="pill "+(s.stats.audit_valid?"good":"bad");
  const isAnalyst=$("role").value==="analyst",isApprover=!isAnalyst;
  $("seed").disabled=!isAnalyst;
  const body=$("incident-list");body.replaceChildren();
  if(!s.incidents.length){const tr=make("tr"),td=make("td","Load the synthetic incident queue to begin.","empty");td.colSpan=4;tr.append(td);body.append(tr)}
  for(const i of s.incidents){const tr=make("tr"),priority=make("td"),identity=make("td"),status=make("td"),act=make("td");
    priority.append(pill(i.severity,i.severity));identity.append(make("strong",i.id+" · "+i.service),make("small",i.summary));
    status.append(pill(i.status,i.status==="open"?"":"good"));
    const pending=s.proposals.some(p=>p.incident===i.id&&p.state==="pending");
    act.append(button(pending?"In review":"Triage",()=>perform(async()=>{const r=await api("/api/triage",{incident_id:i.id,mode:$("mode").value});note("Proposal "+r.proposal.id+" created. Switch to Approver to review.")}),"",!isAnalyst||i.status!=="open"||pending));
    tr.append(priority,identity,status,act);body.append(tr)}
  const proposals=$("proposal-list");proposals.replaceChildren();
  if(!s.proposals.length)empty(proposals,"No proposed changes. Triage an incident first.");
  for(const p of s.proposals){const card=make("div",null,"card"),line=make("div",null,"line");
    line.append(make("strong",p.incident+" · "+p.action),pill(p.state,p.state==="approved"?"good":p.state==="rejected"?"bad":""));card.append(line,make("p",p.reason),make("small","Expires "+clock(p.expires_at)+" · "+p.id));
    if(p.state==="pending"){const actions=make("div",null,"buttons");for(const [decision,label,cls] of [["approve","Approve",""],["reject","Reject","danger"]])actions.append(button(label,()=>perform(async()=>{if(!confirm(label+" this synthetic proposal?"))return;const d=await api("/api/proposals/"+encodeURIComponent(p.id)+"/decision",{decision});note("Decision: "+d.proposal.state)}),cls,!isApprover));card.append(actions)}
    proposals.append(card)}
  const runs=$("run-list");runs.replaceChildren();if(!s.runs.length)empty(runs,"Tool executions will appear here after triage.");
  for(const r of s.runs){const card=make("div",null,"card"),line=make("div",null,"line");line.append(make("strong",r.incident+" · "+r.mode),pill(r.error?"failed":r.elapsed_ms+" ms",r.error?"bad":"good"));card.append(line,make("small",r.error||r.trace.policy||"No policy decision"));
    for(const t of r.trace.tools){const details=make("details",null,"trace-call");details.append(make("summary",t.name+" · "+t.status+" · "+t.elapsed_ms+" ms"),make("pre",JSON.stringify(t.result||t.arguments,null,2)));card.append(details)}runs.append(card)}
  const audit=$("audit-list");audit.replaceChildren();if(!s.audit.length)empty(audit,"No events recorded yet.");
  for(const a of s.audit){const card=make("div",null,"card"),line=make("div",null,"line");line.append(make("strong",a.event),make("small",clock(a.ts)));card.append(line,make("p",a.actor+" · "+a.entity),make("small",a.hash.slice(0,16)+"…"));audit.append(card)}
}
async function load(){try{render(await api("/api/state"))}catch(e){note(e.message,true)}}
$("refresh").addEventListener("click",load);$("role").addEventListener("change",()=>{if(authMode==="token")$("token").value="";load()});$("seed").addEventListener("click",()=>perform(async()=>{const x=await api("/api/demo",{});note(x.created+" synthetic incidents added.")}));
$("token").addEventListener("change",load);document.querySelectorAll("nav a").forEach(a=>a.addEventListener("click",()=>{document.querySelectorAll("nav a").forEach(n=>n.classList.remove("selected"));a.classList.add("selected")}));
(async()=>{try{const h=await api("/api/health");authMode=h.auth_mode;if(authMode==="token"){$("token").hidden=false;$("token-label").hidden=false;note("Enter a role bearer token to load the workspace.")}else await load()}catch(e){note(e.message,true)}})();
