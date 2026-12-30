"""Real MCP stdio server. Only read operations are registered."""
from mcp.server.fastmcp import FastMCP
import store
mcp=FastMCP("OpsAgent incident evidence")
RUNBOOKS={
    "P1":["Declare severity and notify incident commander","Assess impact from telemetry","Request escalation approval"],
    "P2":["Review service telemetry","Compare recent change and health signals","Request investigation approval"],
    "P3":["Review alert and service impact","Assign investigation through approval","Track follow-up"],
}
@mcp.tool()
def get_incident(incident_id:str)->dict:
    """Retrieve an incident and its immutable snapshot version."""
    return store.lookup(incident_id) or {"error":"Incident not found"}
@mcp.tool()
def get_runbook(severity:str)->dict:
    """Retrieve governed response steps for P1, P2 or P3."""
    if severity not in RUNBOOKS:return {"error":"Unknown severity"}
    return {"severity":severity,"steps":RUNBOOKS[severity]}
@mcp.tool()
def get_telemetry(incident_id:str)->dict:
    """Retrieve synthetic diagnostic signals; no infrastructure connection."""
    incident=store.lookup(incident_id)
    return {"incident_id":incident_id,"service":incident["service"],"signals":incident["telemetry"],"source":"synthetic-demo"} if incident else {"error":"Incident not found"}
@mcp.tool()
def get_change_context(incident_id:str)->dict:
    """Read simulated recent change metadata for an incident."""
    incident=store.lookup(incident_id)
    if not incident:return {"error":"Incident not found"}
    changes={"payments":"release v2.8.1","identity":"configuration rollout","search":"index schema update","catalog":"cache policy update"}
    return {"incident_id":incident_id,"recent_change":changes.get(incident["service"],"No correlated change in demo"),"source":"synthetic-demo"}
if __name__=="__main__":mcp.run(transport="stdio")
