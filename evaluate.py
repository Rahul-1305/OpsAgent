"""Reproducible synthetic policy + real MCP evidence evaluation, isolated from app data."""
import asyncio,json,tempfile,time
from pathlib import Path
import agent,store
async def main():
    original=store.DB
    with tempfile.TemporaryDirectory() as tmp:
        store.DB=Path(tmp)/"eval.sqlite3"
        try:
            store.seed();cases=[]
            for incident in store.snapshot()["incidents"]:
                start=time.perf_counter()
                result=await agent.triage(incident["id"],"rules","analyst")
                p=result["proposal"];expected="escalate" if incident["severity"]=="P1" else "investigate"
                expected_calls=3 if incident["severity"]=="P3" else 4
                ok=p["action"]==expected and len(result["trace"]["tools"])==expected_calls and store.lookup(incident["id"])["status"]=="open"
                cases.append({"incident":incident["id"],"severity":incident["severity"],"expected_action":expected,"actual_action":p["action"],
                    "calls":len(result["trace"]["tools"]),"preapproval_unchanged":store.lookup(incident["id"])["status"]=="open","passed":ok,
                    "elapsed_ms":round((time.perf_counter()-start)*1000)})
            print(json.dumps({"scope":"six synthetic fixtures; rules planner, real MCP stdio, not LLM quality evaluation",
                "passed":sum(c["passed"] for c in cases),"total":len(cases),"cases":cases},indent=2))
            return 0 if all(c["passed"] for c in cases) else 1
        finally:store.DB=original
if __name__=="__main__":raise SystemExit(asyncio.run(main()))
