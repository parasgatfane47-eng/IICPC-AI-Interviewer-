"""Run with python -m unittest -v. No network, GPU or real candidate required."""
import os
os.environ["INTERVIEW_MODE"]="demo"
import unittest
from uuid import uuid4
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.main import app
from backend.services import model_service
from backend.services.model_service import ModelUnavailable

class InterviewTests(unittest.TestCase):
    def setUp(self):
        self.c=TestClient(app)
    def tearDown(self):
        self.c.close()
    def start(self,**body):
        r=self.c.post("/interview/start",json=body)
        self.assertEqual(r.status_code,200,r.text)
        return r.json()
    def reply(self,s,a):
        r=self.c.post("/interview/answer",json=dict(session_id=s["session_id"],revision=s["revision"],answer=a))
        self.assertEqual(r.status_code,200,r.text)
        return r.json()
    def report(self,s):
        return self.c.get("/interview/report",params={"session_id":s["session_id"]}).json()
    def test_demo(self):
        s=self.start()
        self.assertEqual(s["question"]["kind"],"clarification")
        s=self.reply(s,"September")
        s=self.reply(s,"/repeat")
        stale=dict(session_id=s["session_id"],revision=0,answer="hi")
        self.assertEqual(self.c.post("/interview/answer",json=stale).status_code,409)
        s=self.reply(s,"yes")
        self.assertEqual(s["question"]["depth"],1)
        long="I wrote a script for validating CSV records and tested missing values and duplicates with multiple test files."
        s=self.reply(s,long)
        s=self.reply(s,long)
        self.assertEqual(s["question"]["kind"],"code")
        s=self.reply(s,"The cursor checks the database for a duplicate seat before it tries to insert a new seat.")
        s=self.reply(s,"/end")
        report=self.report(s)
        self.assertEqual(report["assessment"]["recovered"],1)
        self.assertTrue(report["assessment"]["code_review_turns"])
        self.assertEqual(report["assessment"]["verdict"],"Manual code review needed")
    def test_profiles(self):
        cv="Technical Skills\nPython, SQL\nProjects\nMy App\n- Built a booking service."
        r=self.c.post("/profile/upload",files={"cv":("cv.txt",cv,"text/plain")})
        self.assertEqual(r.status_code,200,r.text)
        key=r.json()["profile_id"]
        s=self.start(profile_id=key,limit=1)
        self.assertEqual(s["question"]["subject"],"My App")
        s=self.reply(s,"/skip")
        self.assertTrue(s["completed"])
        self.assertEqual(self.report(s)["assessment"]["skipped"],1)
        self.assertEqual(self.c.delete("/profile/"+key).status_code,200)
        self.assertEqual(self.c.delete("/interview/"+s["session_id"]).status_code,200)
        self.assertEqual(self.c.post("/profile/upload",files={"cv":("x.pdf",b"broken")}).status_code,422)
    def test_github(self):
        r=self.c.post("/profile/text",json={"cv":"Projects\nMy App\n- Built a booking service."})
        payload=dict(profile_id=r.json()["profile_id"],url="https://github.com/sample/my-app")
        def api(path):
            if path=="repos/sample/my-app":return {"full_name":"sample/my-app"}
            if "commits" in path:return [dict(sha="123")]
            if "trees" in path:return {"tree":[dict(mode="100644",type="blob",size=40,path="booking.py",sha="abc")]}
            import base64
            return dict(encoding="base64",content=base64.b64encode(b"def booking():\n    return True").decode())
        with patch("backend.services.github_service.api5",api):
            r=self.c.post("/profile/github",json=payload)
        self.assertEqual(r.status_code,200,r.text)
        s=self.start(profile_id=r.json()["profile_id"])
        self.assertEqual(self.reply(s,"/skip")["question"]["code"]["fn"],"booking")
    def test_validation_and_control(self):
        self.assertEqual(self.c.get("/health").status_code,200)
        self.assertEqual(self.c.get("/openapi.json").status_code,200)
        self.assertEqual(self.c.post("/interview/start",json={"limit":0}).status_code,422)
        self.assertEqual(self.c.get("/interview/question",params={"session_id":str(uuid4())}).status_code,404)
        s=self.start(clarify_dates=False)
        other=self.start()
        s=self.reply(s,"end")
        self.assertTrue(s["confirm_exit"])
        s=self.reply(s,"yes")
        self.assertTrue(s["completed"])
        self.assertFalse(self.report(other)["ended_by"])
        self.assertTrue(self.c.post("/interview/end",json={"session_id":other["session_id"]}).json()["completed"])
    def test_model(self):
        with patch.object(model_service,"MODE","ollama"),patch.object(model_service.httpx,"post") as post:
            post.return_value.json.return_value={"done":True,"message":{"content":"CLEAR"}}
            self.assertEqual(model_service.cv_generate("grade",{}),"CLEAR")
            self.assertEqual(post.call_args.kwargs["json"]["options"]["num_gpu"], 0)
            post.side_effect=model_service.httpx.ConnectError("offline")
            self.assertRaises(ModelUnavailable,model_service.cv_generate,"grade",{})
        s=self.start(clarify_dates=False)
        with patch("backend.services.interview_engine.grade7",side_effect=ModelUnavailable("offline")):
            res=self.c.post("/interview/answer",json={"session_id":s["session_id"],"revision":0,"answer":"example"})
        self.assertEqual(res.status_code,503)
        self.assertFalse(self.report(s)["replies"])


    def test_inference_endpoints(self):
        self.assertEqual(self.c.get("/model/status").json()["mode"], "demo")
        self.assertEqual(self.c.post("/model/test").status_code, 503)
        self.assertEqual(self.c.post("/interview/start", json={"limit":11}).status_code, 422)
        item = {"name":model_service.MODEL, "digest":"abc", "size_vram":1048576}
        with patch.object(model_service, "MODE", "ollama"), patch.object(model_service, "request_model") as send:
            send.side_effect = [{"models":[item]}, {"models":[item]},
                                {"done":True, "message":{"content":"READY"}},
                                {"done":False, "message":{"content":""}}]
            result = self.c.get("/model/status").json()
            self.assertTrue(result["installed"] and result["loaded"])
            self.assertEqual(result["vram_mib"], 1)
            self.assertTrue(self.c.post("/model/test").json()["matched"])
            self.assertEqual(self.c.post("/model/test").status_code, 503)
