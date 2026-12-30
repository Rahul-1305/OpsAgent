"""FastAPI API and browser console. All incident writes are synthetic."""
import hmac, os
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, HTTPException, Request, Depends
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, ConfigDict
import agent,store
BASE=Path(__file__).parent
app=FastAPI(title="OpsAgent",version="2.0.0",description="MCP tool-based incident triage with governed human decisions (synthetic data).")
class Triage(BaseModel):
    model_config=ConfigDict(extra="forbid")
    incident_id:str=Field(pattern=r"^INC-[0-9]{3,8}$")
    mode:Literal["rules","ollama"]="rules"
class Decision(BaseModel):
    model_config=ConfigDict(extra="forbid")
    decision:Literal["approve","reject"]

def auth_mode():
    a,b=os.getenv("OPS_ANALYST_TOKEN",""),os.getenv("OPS_APPROVER_TOKEN","")
    if a or b:
        if len(a)<16 or len(b)<16 or not a.isascii() or not b.isascii() or hmac.compare_digest(a,b):return "invalid"
        return "token"
    return "demo"

def identity(request:Request):
    mode=auth_mode()
    if mode=="invalid":raise HTTPException(503,"Configure two distinct tokens of at least 16 characters")
    if mode=="token":
        token=request.headers.get("authorization","")
        if not token.startswith("Bearer "):raise HTTPException(401,"Bearer token required")
        token=token[7:]
        if not token.isascii():raise HTTPException(401,"Invalid token")
        for role,name in (("analyst","OPS_ANALYST_TOKEN"),("approver","OPS_APPROVER_TOKEN")):
            if hmac.compare_digest(token,os.environ[name]):return role
        raise HTTPException(401,"Invalid token")
    role=request.headers.get("x-demo-role","analyst")
    if role not in {"analyst","approver"}:raise HTTPException(403,"Unknown demo role")
    return role

def analyst(role=Depends(identity)):
    if role!="analyst":raise HTTPException(403,"Analyst role required")
    return role

def approver(role=Depends(identity)):
    if role!="approver":raise HTTPException(403,"Approver role required")
    return role

@app.middleware("http")
async def harden(request,call_next):
    response=await call_next(request)
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["Referrer-Policy"]="no-referrer"
    response.headers["X-Frame-Options"]="DENY"
    response.headers["Cache-Control"]="no-store"
    if request.url.path not in {"/docs","/redoc"}:
        response.headers["Content-Security-Policy"]="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'"
    return response

@app.get("/",include_in_schema=False)
def home():return FileResponse(BASE/"dashboard.html")
@app.get("/dashboard.css",include_in_schema=False)
def css():return FileResponse(BASE/"dashboard.css",media_type="text/css")
@app.get("/dashboard.js",include_in_schema=False)
def js():return FileResponse(BASE/"dashboard.js",media_type="application/javascript")
@app.get("/api/health")
def health():return {"status":"ok","auth_mode":auth_mode(),"version":"2.0.0","scope":"synthetic incident workspace"}
@app.get("/api/state")
def state(role=Depends(identity)):return store.snapshot()
@app.post("/api/demo")
def demo(role=Depends(analyst)):return {"created":store.seed(role)}
@app.post("/api/triage")
async def triage(body:Triage,role=Depends(analyst)):
    try:return await agent.triage(body.incident_id,body.mode,role)
    except store.Missing as e:raise HTTPException(404,str(e))
    except store.Conflict as e:raise HTTPException(409,str(e))
    except agent.ToolFailure as e:raise HTTPException(502,str(e))
@app.post("/api/proposals/{pid}/decision")
def decide(pid:str,body:Decision,role=Depends(approver)):
    try:return store.decide(pid,body.decision,role)
    except store.Missing as e:raise HTTPException(404,str(e))
