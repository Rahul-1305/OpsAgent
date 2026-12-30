"""Start a real HTTP server against a temporary DB and verify main workflow."""
import json,os,socket,subprocess,sys,tempfile,time,urllib.request
from pathlib import Path
def main():
    with tempfile.TemporaryDirectory() as tmp:
        with socket.socket() as s:s.bind(("127.0.0.1",0));port=s.getsockname()[1]
        base=f"http://127.0.0.1:{port}"
        with open(Path(tmp)/"server.log","w+") as log:
            server=subprocess.Popen([sys.executable,"-m","uvicorn","app:app","--host","127.0.0.1","--port",str(port)],
                env={**os.environ,"OPS_DB":str(Path(tmp)/"smoke.db"),"OPS_ANALYST_TOKEN":"","OPS_APPROVER_TOKEN":""},stdout=log,stderr=log)
            def api(path,data=None,role="analyst"):
                req=urllib.request.Request(base+path,data=None if data is None else json.dumps(data).encode(),headers={"Content-Type":"application/json","X-Demo-Role":role})
                with urllib.request.urlopen(req,timeout=30) as r:return json.load(r)
            try:
                for _ in range(60):
                    try:api("/api/health");break
                    except OSError:time.sleep(.2)
                else:raise RuntimeError("Server did not start")
                with urllib.request.urlopen(base+"/") as r:assert b"Incident command" in r.read()
                assert api("/api/demo",{})["created"]==6
                result=api("/api/triage",{"incident_id":"INC-101"})
                p=result["proposal"];assert len(result["trace"]["tools"])==4
                assert api("/api/state")["incidents"][0]["status"]=="open"
                route="/api/proposals/"+p["id"]+"/decision"
                assert api(route,{"decision":"approve"},"approver")["proposal"]["state"]=="approved"
                assert not api(route,{"decision":"approve"},"approver")["changed"]
                state=api("/api/state");assert state["stats"]["audit_valid"]
                assert next(i for i in state["incidents"] if i["id"]=="INC-101")["status"]=="escalated"
                print("PASS: live HTTP dashboard, seed, real MCP triage, approval, retry and audit chain.")
            finally:
                server.terminate()
                try:server.wait(10)
                except subprocess.TimeoutExpired:server.kill();server.wait()
if __name__=="__main__":main()
