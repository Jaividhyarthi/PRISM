"""Run with python -m unittest discover -s tests (uses isolated demo database)."""
import unittest, tempfile, subprocess, sys, os, time, json, urllib.request, urllib.error, http.cookiejar, socket, base64
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class Client:
    def __init__(self,url):
        self.url=url;self.csrf="";self.op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def req(self,p,d=None,csrf=True):
        h={}
        if d is not None:h={"Content-Type":"application/json","X-CSRF-Token":self.csrf if csrf else ""}
        try:
            r=self.op.open(urllib.request.Request(self.url+"/api/"+p,data=json.dumps(d).encode() if d is not None else None,headers=h),timeout=10)
            return r.status,json.loads(r.read())
        except urllib.error.HTTPError as e:return e.code,json.loads(e.read())
    def login(self,role):
        code,j=self.req("login",{"email":role+"@prism.local","password":"PrismDemo!2026"});assert code==200,j;self.csrf=j["csrf"]
class API(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        with socket.socket() as s:s.bind(("127.0.0.1",0));port=s.getsockname()[1]
        cls.url=f"http://127.0.0.1:{port}";cls.proc=subprocess.Popen([sys.executable,str(ROOT/"server.py")],env={**os.environ,"PRISM_DATA":cls.tmp.name,"PRISM_PORT":str(port),"PRISM_DEMO":"1","PRISM_HOST":"127.0.0.1"},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        for _ in range(60):
            try:urllib.request.urlopen(cls.url+"/api/config",timeout=.5);break
            except Exception:time.sleep(.15)
        else:raise RuntimeError("Server failed to start")
    @classmethod
    def tearDownClass(cls):cls.proc.terminate();cls.proc.wait(timeout=5);cls.tmp.cleanup()
    def test_01_unauthenticated_and_roles(self):
        c=Client(self.url);self.assertEqual(c.req("buildings")[0],401);c.login("viewer")
        self.assertEqual(c.req("users")[0],403);self.assertEqual(c.req("buildings",{"name":"x","category":"x","location":"x"})[0],403)
    def test_02_csrf_and_survey(self):
        c=Client(self.url);c.login("survey")
        self.assertEqual(c.req("buildings",{},False)[0],403)
        status,b=c.req("buildings",{"name":"Test site","category":"Library","location":"Test district"});self.assertEqual(status,201);i=b["id"]
        status,b=c.req(f"buildings/{i}/measurements",{"measurements":{"entrance":{"value":1000,"uncertainty":10,"verified":True,"evidence":"Tape"}}});self.assertEqual(status,200);self.assertEqual(b["analysis"]["counts"]["pass"],1)
        self.assertEqual(c.req(f"buildings/{i}/submit",{})[0],200)
        self.assertEqual(c.req(f"buildings/{i}/measurements",{"measurements":{}})[0],403)
        r=Client(self.url);r.login("review");self.assertEqual(r.req(f"buildings/{i}/review",{"decision":"Reviewed","note":"Checked sample"})[0],200)
    def test_03_admin_and_revocation(self):
        a=Client(self.url);a.login("admin");self.assertEqual(a.req("users")[0],200)
        code,j=a.req("users",{"email":"test@prism.local","name":"Test User","role":"viewer","password":"TestPassword!456"});self.assertEqual(code,201)
        users=a.req("users")[1];uid=next(u["id"] for u in users if u["email"]=="test@prism.local")
        c=Client(self.url);code,j=c.req("login",{"email":"test@prism.local","password":"TestPassword!456"});self.assertEqual(code,200)
        self.assertEqual(a.req(f"users/{uid}",{"active":0})[0],200);self.assertEqual(c.req("me")[0],401);self.assertEqual(a.req("audit")[0],200)
    def test_04_evidence_and_route(self):
        c=Client(self.url);c.login("admin")
        raw=(ROOT/"static/assets/library.png").read_bytes()
        code,b=c.req("buildings/1/evidence",{"filename":"sample.png","base64":base64.b64encode(raw).decode()});self.assertEqual(code,200);self.assertEqual(len(b["evidence"][0]["sha256"]),64)
        self.assertEqual(c.req("buildings/1/evidence",{"filename":"bad.txt","base64":"aGk="})[0],400)
        code,r=c.req("buildings/1/route",{"selected":["threshold","corridor"],"destination":"service"});self.assertEqual(code,200);self.assertFalse(r["baseline"]["reachable"]);self.assertTrue(r["proposed"]["reachable"])

    def test_05_assignment_and_password_change(self):
        a=Client(self.url);a.login("admin")
        code,b=a.req("buildings",{"name":"Assignment test","category":"Office","location":"Demo district"});self.assertEqual(code,201);bid=b["id"]
        u=Client(self.url);u.login("survey")
        self.assertEqual(u.req(f"buildings/{bid}")[0],403)
        uid=next(x["id"] for x in a.req("users")[1] if x["email"]=="survey@prism.local")
        self.assertEqual(a.req(f"buildings/{bid}/assign",{"user_id":uid})[0],200)
        self.assertEqual(u.req(f"buildings/{bid}")[0],200)
        self.assertEqual(u.req("password",{"current_password":"PrismDemo!2026","new_password":"NewTestPassword!2026"})[0],200)
        self.assertEqual(u.req("me")[0],401)
