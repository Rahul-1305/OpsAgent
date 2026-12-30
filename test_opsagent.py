import concurrent.futures, json, os, tempfile, time, unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
import app,agent,store,provider
from pydantic import ValidationError

class OpsTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.old=store.DB;store.DB=Path(self.tmp.name)/"ops.sqlite3"
        self.env=patch.dict(os.environ,{"OPS_ANALYST_TOKEN":"","OPS_APPROVER_TOKEN":""});self.env.start()
        self.c=TestClient(app.app)
        self.c.post("/api/demo")
    def tearDown(self):
        self.c.close();self.env.stop();store.DB=self.old;self.tmp.cleanup()
    def triage(self,id="INC-101",mode="rules"):
        return self.c.post("/api/triage",json={"incident_id":id,"mode":mode})
    def proposal(self,id="INC-101",ttl=900):
        incident=store.lookup(id); action="escalate" if incident["severity"]=="P1" else "investigate"
        return store.propose(incident,"rules","analyst",action,"synthetic test",{"tools":[]},0,ttl)
    def decide(self,p,decision="approve",role="approver"):
        return self.c.post("/api/proposals/"+p["id"]+"/decision",json={"decision":decision},headers={"X-Demo-Role":role})
    def test_home_assets(self):
        for path in ("/","/dashboard.css","/dashboard.js","/api/health"):self.assertEqual(self.c.get(path).status_code,200)
    def test_security_headers(self):
        r=self.c.get("/")
        self.assertEqual(r.headers["x-frame-options"],"DENY")
        self.assertIn("default-src 'self'",r.headers["content-security-policy"])
    def test_seed_idempotence(self):
        self.assertEqual(self.c.post("/api/demo").json()["created"],0)
        self.assertEqual(len(store.snapshot()["incidents"]),6)
    def test_real_mcp_p1(self):
        r=self.triage();self.assertEqual(r.status_code,200,r.text)
        result=r.json();self.assertEqual(result["proposal"]["action"],"escalate")
        self.assertEqual(len(result["trace"]["tools"]),4)
        self.assertEqual(set(result["trace"]["discovered"]),agent.ALLOWED)
        self.assertEqual(store.lookup("INC-101")["status"],"open")
    def test_real_mcp_p3_budget(self):
        r=self.triage("INC-103");self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(len(r.json()["trace"]["tools"]),3)
        self.assertEqual(r.json()["proposal"]["action"],"investigate")
    def test_unknown_incident(self):self.assertEqual(self.triage("INC-999").status_code,404)
    def test_invalid_incident(self):self.assertEqual(self.triage("invalid").status_code,422)
    def test_invalid_mode(self):self.assertEqual(self.triage(mode="bad").status_code,422)
    def test_analyst_cannot_approve(self):
        p=self.proposal();self.assertEqual(self.decide(p,role="analyst").status_code,403)
        self.assertEqual(store.lookup("INC-101")["status"],"open")
    def test_approver_cannot_triage(self):
        self.assertEqual(self.c.post("/api/triage",json={"incident_id":"INC-101"},headers={"X-Demo-Role":"approver"}).status_code,403)
    def test_approval_single_transition(self):
        p=self.proposal();r=self.decide(p).json();self.assertEqual(r["proposal"]["state"],"approved")
        self.assertEqual(store.lookup("INC-101")["status"],"escalated")
        self.assertEqual(store.lookup("INC-101")["version"],2)
        self.assertFalse(self.decide(p).json()["changed"])
        self.assertEqual(store.lookup("INC-101")["version"],2)
    def test_rejection(self):
        p=self.proposal("INC-102")
        self.assertEqual(self.decide(p,"reject").json()["proposal"]["state"],"rejected")
        self.assertEqual(store.lookup("INC-102")["status"],"open")
        self.assertFalse(self.decide(p).json()["changed"])
    def test_duplicate_pending(self):
        self.proposal()
        with self.assertRaises(store.Conflict):self.proposal()
    def test_expiration(self):
        p=self.proposal(ttl=-1)
        self.assertEqual(self.decide(p).json()["proposal"]["state"],"expired")
        self.assertEqual(store.lookup("INC-101")["status"],"open")
    def test_stale_version(self):
        p=self.proposal()
        with store.connect() as db:db.execute("UPDATE incidents SET version=version+1 WHERE id='INC-101'")
        self.assertEqual(self.decide(p).json()["proposal"]["state"],"stale")
        self.assertEqual(store.lookup("INC-101")["status"],"open")
    def test_concurrent_decisions(self):
        p=self.proposal()
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            results=list(pool.map(lambda _:store.decide(p["id"],"approve","approver"),range(2)))
        self.assertEqual(sum(r["changed"] for r in results),1)
        self.assertEqual(store.lookup("INC-101")["version"],2)
    def test_concurrent_duplicate_proposals(self):
        def run(_):
            try:self.proposal();return True
            except store.Conflict:return False
        with concurrent.futures.ThreadPoolExecutor(2) as pool:self.assertEqual(sum(pool.map(run,range(2))),1)
    def test_policy_store_guard(self):
        with self.assertRaises(store.Conflict):store.propose(store.lookup("INC-101"),"rules","analyst","investigate","fail",{"tools":[]},0)
    def test_policy_model_override(self):
        mocked=provider.Plan(action="investigate",reason="wrong priority",evidence=["get_incident"])
        with patch("provider.plan",return_value=(mocked,{"model":"test-double"})):
            r=self.triage(mode="ollama")
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()["proposal"]["action"],"escalate")
        self.assertIn("override",r.json()["trace"]["policy"])
    def test_unsupported_evidence_fails_closed(self):
        mocked=provider.Plan(action="escalate",reason="bad",evidence=["imaginary"])
        with patch("provider.plan",return_value=(mocked,{"model":"test-double"})):
            r=self.triage(mode="ollama")
        self.assertEqual(r.status_code,502,r.text)
        self.assertEqual(len(store.snapshot()["proposals"]),0)
        self.assertEqual(store.snapshot()["stats"]["failed_runs"],1)
    def test_provider_unavailable_fails_closed(self):
        with patch("provider.plan",side_effect=RuntimeError("unavailable")):
            self.assertEqual(self.triage(mode="ollama").status_code,502)
        self.assertEqual(store.lookup("INC-101")["status"],"open")
        self.assertEqual(len(store.snapshot()["proposals"]),0)
    def test_plan_schema_rejects_arbitrary_action(self):
        with self.assertRaises(ValidationError):provider.Plan(action="restart",reason="no",evidence=["get_incident"])
    def test_hash_chain(self):
        self.decide(self.proposal())
        self.assertTrue(store.snapshot()["stats"]["audit_valid"])
        with store.connect() as db:db.execute("UPDATE audit SET event='tampered' WHERE seq=1")
        self.assertFalse(store.snapshot()["stats"]["audit_valid"])
    def test_token_mode(self):
        with patch.dict(os.environ,{"OPS_ANALYST_TOKEN":"a"*32,"OPS_APPROVER_TOKEN":"b"*32}):
            self.assertEqual(self.c.get("/api/state").status_code,401)
            self.assertEqual(self.c.get("/api/state",headers={"Authorization":"Bearer "+"a"*32}).status_code,200)
            p=self.proposal()
            self.assertEqual(self.c.post("/api/proposals/"+p["id"]+"/decision",json={"decision":"approve"},headers={"Authorization":"Bearer "+"a"*32,"X-Demo-Role":"approver"}).status_code,403)
            self.assertEqual(self.c.post("/api/proposals/"+p["id"]+"/decision",json={"decision":"approve"},headers={"Authorization":"Bearer "+"b"*32}).status_code,200)
    def test_partial_token_config_fails_closed(self):
        with patch.dict(os.environ,{"OPS_ANALYST_TOKEN":"a"*32,"OPS_APPROVER_TOKEN":""}):
            self.assertEqual(self.c.get("/api/state").status_code,503)
    def test_unknown_proposal(self):
        self.assertEqual(self.decide({"id":"not-found"}).status_code,404)
    def test_invalid_decision(self):
        self.assertEqual(self.decide(self.proposal(),"delete").status_code,422)
    def test_handled_incident_conflict(self):
        self.decide(self.proposal())
        self.assertEqual(self.triage().status_code,409)
    def test_provider_http_contract(self):
        import io
        response={"message":{"content":json.dumps({"action":"investigate","reason":"synthetic","evidence":["get_incident"]})},"prompt_eval_count":42,"eval_count":13}
        with patch("provider.urllib.request.urlopen",return_value=io.BytesIO(json.dumps(response).encode())) as mocked:
            plan,meta=provider.plan({"get_incident":{"severity":"P2"}})
        self.assertEqual(plan.action,"investigate");self.assertEqual(meta["input_tokens"],42)
        request=mocked.call_args.args[0];payload=json.loads(request.data)
        self.assertEqual(payload["format"]["additionalProperties"],False)
        self.assertEqual(payload["stream"],False)
if __name__=="__main__":unittest.main()
