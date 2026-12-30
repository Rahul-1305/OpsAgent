"""Bounded evidence-gathering agent and deterministic policy gate."""
import asyncio,json,os,sys,time
from pathlib import Path
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
import provider,store

ALLOWED={"get_incident","get_runbook","get_telemetry","get_change_context"}
MAX_CALLS=4
class ToolFailure(Exception):pass

def decode(result):
    if result.isError:raise ToolFailure("MCP tool returned an error")
    data=result.structuredContent
    if data is None:data=json.loads(result.content[0].text)
    if not isinstance(data,dict):raise ToolFailure("Tool response was not an object")
    return data

def rules(evidence):
    incident=evidence["get_incident"]
    action="escalate" if incident["severity"]=="P1" else "investigate"
    reason=f"{incident['severity']} {incident['service']} incident. {evidence['get_telemetry']['signals']}. Follow the severity runbook and request {action} approval."
    return provider.Plan(action=action,reason=reason,evidence=list(evidence))

def validate(plan,evidence):
    if not set(plan.evidence)<=set(evidence):
        raise ValueError("Plan references unavailable evidence")
    if evidence["get_incident"]["severity"]=="P1" and plan.action!="escalate":
        return provider.Plan(action="escalate",reason="Policy override: P1 incidents require escalation. "+plan.reason[:900],evidence=plan.evidence),"P1 escalation override"
    return plan,"allowlisted proposal; no mutation authorized"

async def gather(incident_id,trace):
    params=StdioServerParameters(command=sys.executable,args=[str(Path(__file__).with_name("mcp_server.py"))],env={"OPS_DB":str(store.DB.resolve())})
    evidence={}
    async with asyncio.timeout(25):
        async with stdio_client(params) as (reader,writer):
            async with ClientSession(reader,writer) as session:
                await session.initialize()
                discovered={t.name for t in (await session.list_tools()).tools}
                trace["discovered"]=sorted(discovered)
                if not ALLOWED<=discovered:raise ToolFailure("Expected MCP tools unavailable")
                async def call(name,args):
                    if name not in ALLOWED or len(trace["tools"])>=MAX_CALLS:raise ToolFailure("Tool budget exceeded")
                    started=time.perf_counter()
                    entry={"name":name,"arguments":args}
                    trace["tools"].append(entry)
                    try:
                        result=decode(await session.call_tool(name,args))
                        entry.update({"elapsed_ms":round((time.perf_counter()-started)*1000),"status":"ok","result":result})
                        if "error" in result:
                            entry["status"]="error"
                            if name=="get_incident":raise store.Missing("Unknown incident")
                            raise ToolFailure("Evidence unavailable")
                        evidence[name]=result
                        return result
                    except BaseException:
                        entry.update({"elapsed_ms":round((time.perf_counter()-started)*1000),"status":"error"})
                        raise
                incident=await call("get_incident",{"incident_id":incident_id})
                if incident["status"]!="open":raise store.Conflict("Incident has already been handled")
                await call("get_runbook",{"severity":incident["severity"]})
                await call("get_telemetry",{"incident_id":incident_id})
                # Conditional next tool: critical and high-priority incidents need change evidence.
                if incident["severity"] in {"P1","P2"}:
                    await call("get_change_context",{"incident_id":incident_id})
    return evidence

async def triage(incident_id,mode,actor):
    current=store.lookup(incident_id)
    if not current:raise store.Missing("Unknown incident")
    if current["status"]!="open":raise store.Conflict("Incident has already been handled")
    trace={"discovered":[],"tools":[],"policy":None,"planner":mode}
    started=time.perf_counter()
    try:
        evidence=await gather(incident_id,trace)
        if mode=="ollama":
            plan,meta=await asyncio.to_thread(provider.plan,evidence)
            trace["model"]=meta
        else:plan=rules(evidence)
        plan,policy=validate(plan,evidence)
        trace.update({"policy":policy,"evidence_refs":plan.evidence})
        elapsed=round((time.perf_counter()-started)*1000)
        proposal=store.propose(evidence["get_incident"],mode,actor,plan.action,plan.reason,trace,elapsed)
        return {"proposal":proposal,"trace":trace,"elapsed_ms":elapsed}
    except (store.Conflict,store.Missing):raise
    except Exception as exc:
        reason="Planner or evidence collection failed: "+type(exc).__name__
        rid=store.record_failure(incident_id,mode,actor,trace,reason,round((time.perf_counter()-started)*1000))
        raise ToolFailure(reason+(" (run "+rid+")" if rid else "")) from exc
