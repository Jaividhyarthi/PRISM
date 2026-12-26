from contextlib import contextmanager
"""PRISM local MVP: stdlib HTTP, SQLite, PBKDF2, cookie sessions and audit log."""
import os,sys,json,sqlite3,hashlib,hmac,secrets,time,base64,re,ipaddress,threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, unquote
from http.cookies import SimpleCookie
from datetime import datetime,timezone
from engine import analysis,route,RULES
ROOT=Path(__file__).resolve().parent
DATA=Path(os.environ.get("PRISM_DATA", ROOT/"data")).resolve()
DATA.mkdir(parents=True,exist_ok=True); (DATA/"evidence").mkdir(exist_ok=True)
DB=DATA/"prism.sqlite3"
ROLE={"admin","surveyor","reviewer","viewer"}
SESSION_TTL=8*3600
DEMO=os.getenv("PRISM_DEMO","1")=="1"
SECURE=os.getenv("PRISM_SECURE_COOKIE","0")=="1"
HOST=os.getenv("PRISM_HOST","127.0.0.1")
PORT=int(os.getenv("PRISM_PORT","8765"))
ATTEMPTS={}; LOCK=threading.Lock()
def now():return datetime.now(timezone.utc).isoformat(timespec="seconds")
@contextmanager
def conn():
    c = sqlite3.connect(DB, timeout=12)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    try:
        with c:
            yield c
    finally:
        c.close()
def hashpw(p,salt=None):
    salt=salt or secrets.token_hex(16)
    return salt+":"+hashlib.pbkdf2_hmac("sha256",p.encode(),bytes.fromhex(salt),310000).hex()
def verify(p,stored):
    try:return hmac.compare_digest(hashpw(p,stored.split(":")[0]),stored)
    except Exception:return False
def audit(c,uid,event,detail):
    c.execute("INSERT INTO audit(user_id,event,detail,at) VALUES(?,?,?,?)",(uid,event,detail[:500],now()))
def bootstrap():
    with conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL, password TEXT NOT NULL, role TEXT NOT NULL, active INTEGER DEFAULT 1, created TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,user_id INTEGER REFERENCES users(id),csrf TEXT,expires REAL);
        CREATE TABLE IF NOT EXISTS buildings(id INTEGER PRIMARY KEY,name TEXT,category TEXT,location TEXT,owner_id INTEGER REFERENCES users(id),status TEXT,measurements TEXT,created TEXT);
        CREATE TABLE IF NOT EXISTS evidence(id INTEGER PRIMARY KEY,building INTEGER REFERENCES buildings(id),filename TEXT,stored TEXT,mime TEXT,sha256 TEXT,created TEXT,source TEXT);
        CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,user_id INTEGER,event TEXT,detail TEXT,at TEXT);
        CREATE TABLE IF NOT EXISTS reviews(id INTEGER PRIMARY KEY,building INTEGER REFERENCES buildings(id),user_id INTEGER,decision TEXT,note TEXT,created TEXT);
        """)
        if c.execute("SELECT count(*) FROM users").fetchone()[0]:return
        pw=os.getenv("PRISM_ADMIN_PASSWORD")
        if not DEMO and (not pw or len(pw)<12):raise RuntimeError("Set PRISM_ADMIN_PASSWORD (12+ characters) for non-demo mode")
        c.execute("INSERT INTO users(name,email,password,role,created) VALUES(?,?,?,?,?)",("District administrator", "admin@prism.local",hashpw(pw or "PrismDemo!2026"),"admin",now()))
        if not DEMO:return
        for n,e,r in [("Survey officer","survey@prism.local","surveyor"),("Accessibility reviewer","review@prism.local","reviewer"),("Planning observer","viewer@prism.local","viewer")]:
            c.execute("INSERT INTO users(name,email,password,role,created) VALUES(?,?,?,?,?)",(n,e,hashpw("PrismDemo!2026"),r,now()))
        for name,cat,loc,vals in [
          ("Kanyakumari Public Library","Library","Nagercoil · sample site",{"entrance":(1020,10),"ramp":(12.5,.3),"corridor":(1080,15),"toilet":(1340,20),"threshold":(28,2)}),
          ("Coastal Community Health Centre","Healthcare","Colachel · sample site",{"entrance":(1100,10),"ramp":(6.4,.3),"corridor":(1420,15),"threshold":(8,1)}),
          ("District Service Centre","Government office","Kalkulam · sample site",{"entrance":(820,10),"corridor":(1340,10),"threshold":(8,2)})]:
            ms={k:{"value":v,"uncertainty":u,"verified":True,"evidence":"Sample survey record (synthetic)"} for k,(v,u) in vals.items()}
            c.execute("INSERT INTO buildings(name,category,location,owner_id,status,measurements,created) VALUES(?,?,?,?,?,?,?)",(name,cat,loc,2,"Draft",json.dumps(ms),now()))
        audit(c,1,"DEMO_INITIALIZED","Synthetic records created. Not a field audit.")
def safe_user(u):return {k:u[k] for k in ("id","name","email","role","active","created")}
def digest(t):return hashlib.sha256(t.encode()).hexdigest()
def building(c,i,u):
    b=c.execute("SELECT * FROM buildings WHERE id=?",(i,)).fetchone()
    if not b:raise ValueError("Building not found")
    if u["role"]=="surveyor" and b["owner_id"]!=u["id"]:raise PermissionError("Not assigned to this building")
    return b
def serialize(c,b):
    d=dict(b);d["measurements"]=json.loads(d["measurements"]);d["analysis"]=analysis(d["measurements"])
    d["evidence"]=[dict(x) for x in c.execute("SELECT id,filename,mime,sha256,created,source FROM evidence WHERE building=? ORDER BY id DESC",(b["id"],))]
    d["reviews"]=[dict(x) for x in c.execute("SELECT reviews.*,users.name AS reviewer FROM reviews LEFT JOIN users ON users.id=reviews.user_id WHERE building=? ORDER BY reviews.id DESC",(b["id"],))]
    return d
def clean(s,maxlen=150):
    if not isinstance(s,str) or not s.strip() or len(s)>maxlen:raise ValueError("Invalid text field")
    return s.strip()
class Handler(BaseHTTPRequestHandler):
    server_version="PRISM"
    def log_message(self,fmt,*args):sys.stderr.write("[PRISM] "+str(self.command)+" "+str(self.path).split("?")[0]+"\n")
    def send(self,status,data,ctype="application/json",extra=None):
        if ctype=="application/json":data=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status);self.send_header("Content-Type",ctype); self.send_header("Content-Length",str(len(data)))
        self.send_header("X-Content-Type-Options","nosniff");self.send_header("X-Frame-Options","DENY");self.send_header("Referrer-Policy","no-referrer");self.send_header("Cache-Control","no-store")
        self.send_header("Content-Security-Policy","default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; img-src 'self' data: blob:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        if extra:
            for k,v in extra.items():self.send_header(k,v)
        self.end_headers();self.wfile.write(data)
    def body(self):
        n=int(self.headers.get("Content-Length","0"))
        if n<0 or n>12_000_000:raise ValueError("Payload too large")
        if self.headers.get("Content-Type","").split(";")[0]!="application/json":raise ValueError("Expected JSON")
        d=json.loads(self.rfile.read(n))
        if not isinstance(d,dict):raise ValueError("Expected JSON object")
        return d
    def auth(self,c):
        cookie=SimpleCookie(self.headers.get("Cookie","")); tok=cookie.get("prism_session")
        if not tok:return None,None
        s=c.execute("SELECT * FROM sessions WHERE token=? AND expires>?",(digest(tok.value),time.time())).fetchone()
        if not s:return None,None
        u=c.execute("SELECT * FROM users WHERE id=? AND active=1",(s["user_id"],)).fetchone()
        return u,s
    def do_GET(self):self.handle_req(False)
    def do_POST(self):self.handle_req(True)
    def handle_req(self,write):
        p=urlparse(self.path).path
        try:
            if not p.startswith("/api/"):
                if write:return self.send(405,{"error":"Method not allowed"})
                f=(ROOT/"static"/("index.html" if p=="/" else unquote(p).lstrip("/"))).resolve()
                if not f.is_relative_to(ROOT/"static") or not f.is_file():return self.send(404,{"error":"Not found"})
                mime={".html":"text/html; charset=utf-8",".css":"text/css",".js":"text/javascript",".jpg":"image/jpeg",".jpeg":"image/jpeg",".png":"image/png",".webp":"image/webp"}.get(f.suffix,"application/octet-stream")
                return self.send(200,f.read_bytes(),mime)
            with conn() as c:
                u,s=self.auth(c)
                if p=="/api/config" and not write:return self.send(200,{"demo":DEMO})
                if p=="/api/login" and write:
                    d=self.body();email=str(d.get("email","")).lower().strip();pw=str(d.get("password",""))
                    key=self.client_address[0]
                    with LOCK:
                        times=[t for t in ATTEMPTS.get(key,[]) if time.time()-t<300]
                        if len(times)>=15:return self.send(429,{"error":"Too many attempts. Wait five minutes."})
                        ATTEMPTS[key]=times+[time.time()]
                    a=c.execute("SELECT * FROM users WHERE email=? AND active=1",(email,)).fetchone()
                    if not a or len(pw)>256 or not verify(pw,a["password"]):return self.send(401,{"error":"Invalid credentials"})
                    token=secrets.token_urlsafe(32);csrf=secrets.token_urlsafe(24)
                    c.execute("DELETE FROM sessions WHERE expires<?",(time.time(),))
                    c.execute("INSERT INTO sessions VALUES(?,?,?,?)",(digest(token),a["id"],csrf,time.time()+SESSION_TTL));audit(c,a["id"],"LOGIN","Successful sign in");c.commit()
                    return self.send(200,{"user":safe_user(a),"csrf":csrf},extra={"Set-Cookie":"prism_session="+token+"; Path=/; HttpOnly; SameSite=Strict; Max-Age=28800"+("; Secure" if SECURE else "")})
                if not u:return self.send(401,{"error":"Sign in required"})
                if write and not hmac.compare_digest(self.headers.get("X-CSRF-Token",""),s["csrf"]):return self.send(403,{"error":"CSRF verification failed"})
                def permit(*roles):
                    if u["role"] not in roles:raise PermissionError("You do not have permission")
                if p=="/api/me" and not write:return self.send(200,{"user":safe_user(u),"csrf":s["csrf"]})
                if p=="/api/password" and write:
                    d=self.body();old=d.get("current_password");new=d.get("new_password")
                    if not isinstance(old,str) or len(old)>256 or not verify(old,u["password"]):raise ValueError("Current password is incorrect")
                    if not isinstance(new,str) or not 12<=len(new)<=256:raise ValueError("New password must contain 12–256 characters")
                    c.execute("UPDATE users SET password=? WHERE id=?",(hashpw(new),u["id"]));c.execute("DELETE FROM sessions WHERE user_id=?",(u["id"],));audit(c,u["id"],"PASSWORD_CHANGED","All sessions revoked");c.commit()
                    return self.send(200,{"ok":True},extra={"Set-Cookie":"prism_session=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0"})
                if p=="/api/logout" and write:
                    c.execute("DELETE FROM sessions WHERE token=?",(s["token"],));audit(c,u["id"],"LOGOUT","Session ended");c.commit()
                    return self.send(200,{"ok":True},extra={"Set-Cookie":"prism_session=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0"})
                if p=="/api/buildings":
                    if not write:
                        q="SELECT * FROM buildings"; args=()
                        if u["role"]=="surveyor":q+=" WHERE owner_id=?";args=(u["id"],)
                        return self.send(200,[serialize(c,b) for b in c.execute(q+" ORDER BY id",args)])
                    permit("admin","surveyor");d=self.body();name=clean(d.get("name"));cat=clean(d.get("category"),60);loc=clean(d.get("location"))
                    cur=c.execute("INSERT INTO buildings(name,category,location,owner_id,status,measurements,created) VALUES(?,?,?,?,?,?,?)",(name,cat,loc,u["id"],"Draft","{}",now()));audit(c,u["id"],"BUILDING_CREATED",name);c.commit()
                    return self.send(201,{"id":cur.lastrowid})
                m=re.fullmatch(r"/api/buildings/(\d+)(?:/(measurements|evidence|review|route|submit|assign))?",p)
                if m:
                    b=building(c,int(m[1]),u);act=m[2];bid=b["id"]
                    if not write and not act:return self.send(200,serialize(c,b))
                    if not write:return self.send(405,{"error":"Method not allowed"})
                    d=self.body()
                    if act=="measurements":
                        permit("admin","surveyor")
                        if b["status"] not in ("Draft","Changes requested"):raise PermissionError("Reopen or request changes before editing")
                        ms={}
                        for k,v in d.get("measurements",{}).items():
                            if k not in RULES or not isinstance(v,dict):raise ValueError("Invalid measurement")
                            val=v.get("value");un=v.get("uncertainty",0)
                            if val is None:continue
                            if type(val) not in (int,float) or not 0<=val<=100000 or type(un) not in (int,float) or not 0<=un<=10000:raise ValueError("Invalid numeric measurement")
                            ev=str(v.get("evidence",""))[:200];ms[k]={"value":val,"uncertainty":un,"verified":bool(v.get("verified")),"evidence":ev}
                        c.execute("UPDATE buildings SET measurements=? WHERE id=?",(json.dumps(ms),bid));audit(c,u["id"],"MEASUREMENTS_UPDATED",f"Building #{bid}");c.commit()
                    elif act=="evidence":
                        permit("admin","surveyor")
                        if b["status"] not in ("Draft","Changes requested"):raise PermissionError("Evidence is locked during review")
                        raw=base64.b64decode(d.get("base64",""),validate=True)
                        if len(raw)>8_000_000 or not raw:raise ValueError("Image maximum 8 MB")
                        mime="image/png" if raw.startswith(b"\x89PNG\r\n\x1a\n") else "image/jpeg" if raw.startswith(b"\xff\xd8\xff") else None
                        if not mime:raise ValueError("Only PNG and JPEG images accepted")
                        # Pillow is optional but recommended; validate dimensions and decodability.
                        try:
                            from PIL import Image
                            from io import BytesIO
                            im=Image.open(BytesIO(raw))
                            if im.width*im.height>40_000_000:raise ValueError("Image resolution exceeds 40 MP")
                            im.verify()
                        except ImportError:
                            if not DEMO:raise ValueError("Pillow is required for non-demo evidence uploads")
                        except Exception:raise ValueError("Invalid or oversized image")
                        sha=hashlib.sha256(raw).hexdigest();stored=secrets.token_hex(16)+(".png" if mime=="image/png" else ".jpg")
                        (DATA/"evidence"/stored).write_bytes(raw);filename=Path(clean(d.get("filename"),160)).name
                        c.execute("INSERT INTO evidence(building,filename,stored,mime,sha256,created,source) VALUES(?,?,?,?,?,?,?)",(bid,filename,stored,mime,sha,now(),"User upload"));audit(c,u["id"],"EVIDENCE_ADDED",f"Building #{bid} SHA256 {sha}");c.commit()
                    elif act=="route":
                        selected=d.get("selected",[]);dest=d.get("destination","service");f=analysis(json.loads(b["measurements"]))["findings"]
                        if not isinstance(selected,list) or not all(x in RULES for x in selected) or dest not in ("service","toilet"):raise ValueError("Invalid scenario")
                        return self.send(200,{"baseline":route(f,[],dest),"proposed":route(f,selected,dest)})
                    elif act=="assign":
                        permit("admin")
                        uid=d.get("user_id")
                        assignee=c.execute("SELECT id FROM users WHERE id=? AND role IN ('surveyor','admin') AND active=1",(uid,)).fetchone()
                        if not assignee:raise ValueError("Choose an active surveyor or admin")
                        c.execute("UPDATE buildings SET owner_id=? WHERE id=?",(uid,bid));audit(c,u["id"],"BUILDING_ASSIGNED",f"Building #{bid} to user #{uid}");c.commit()
                    elif act=="submit":
                        permit("admin","surveyor")
                        if b["status"] not in ("Draft","Changes requested"):raise ValueError("Already submitted")
                        if not json.loads(b["measurements"]):raise ValueError("Add measurements before submitting")
                        c.execute("UPDATE buildings SET status='In review' WHERE id=?",(bid,));audit(c,u["id"],"REVIEW_REQUESTED",f"Building #{bid}");c.commit()
                    elif act=="review":
                        permit("admin","reviewer")
                        if b["status"]!="In review":raise ValueError("Submit assessment for review first")
                        dec=d.get("decision");note=clean(d.get("note"),1000)
                        if dec not in ("Reviewed","Changes requested"):raise ValueError("Invalid decision")
                        c.execute("INSERT INTO reviews(building,user_id,decision,note,created) VALUES(?,?,?,?,?)",(bid,u["id"],dec,note,now()));c.execute("UPDATE buildings SET status=? WHERE id=?",(dec,bid));audit(c,u["id"],"REVIEW_RECORDED",f"Building #{bid}: {dec}");c.commit()
                    else:return self.send(404,{"error":"Unknown operation"})
                    return self.send(200,serialize(c,building(c,bid,u)))
                m=re.fullmatch(r"/api/evidence/(\d+)",p)
                if m and not write:
                    e=c.execute("SELECT * FROM evidence WHERE id=?",(int(m[1]),)).fetchone()
                    if not e:return self.send(404,{"error":"Not found"})
                    building(c,e["building"],u)
                    raw=(DATA/"evidence"/e["stored"]).read_bytes()
                    if not hmac.compare_digest(hashlib.sha256(raw).hexdigest(),e["sha256"]):return self.send(409,{"error":"Evidence integrity check failed"})
                    return self.send(200,raw,e["mime"])
                if p=="/api/users":
                    permit("admin")
                    if not write:return self.send(200,[safe_user(x) for x in c.execute("SELECT * FROM users ORDER BY id")])
                    d=self.body();name=clean(d.get("name"));email=clean(d.get("email")).lower();role=d.get("role");pw=d.get("password")
                    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+",email) or role not in ROLE or not isinstance(pw,str) or not 12<=len(pw)<=256:raise ValueError("Valid email, role and password of 12+ characters required")
                    c.execute("INSERT INTO users(name,email,password,role,created) VALUES(?,?,?,?,?)",(name,email,hashpw(pw),role,now()));audit(c,u["id"],"USER_CREATED",email);c.commit();return self.send(201,{"ok":True})
                m=re.fullmatch(r"/api/users/(\d+)",p)
                if m and write:
                    permit("admin");d=self.body();uid=int(m[1]);target=c.execute("SELECT * FROM users WHERE id=?",(uid,)).fetchone()
                    if not target:raise ValueError("User not found")
                    if uid==u["id"]:raise ValueError("Cannot modify your own account here")
                    active=d.get("active",target["active"]);role=d.get("role",target["role"])
                    if active not in (0,1) or role not in ROLE:raise ValueError("Invalid account settings")
                    if target["role"]=="admin" and (not active or role!="admin") and c.execute("SELECT count(*) FROM users WHERE role='admin' AND active=1").fetchone()[0]<=1:raise ValueError("Keep at least one administrator")
                    pw=d.get("password")
                    if pw is not None and (not isinstance(pw,str) or not 12<=len(pw)<=256):raise ValueError("Password must have 12+ characters")
                    c.execute("UPDATE users SET active=?,role=?,password=? WHERE id=?",(active,role,hashpw(pw) if pw else target["password"],uid));c.execute("DELETE FROM sessions WHERE user_id=?",(uid,));audit(c,u["id"],"USER_UPDATED",target["email"]);c.commit();return self.send(200,{"ok":True})
                if p=="/api/audit" and not write:
                    permit("admin");return self.send(200,[dict(x) for x in c.execute("SELECT audit.*,users.name FROM audit LEFT JOIN users ON users.id=audit.user_id ORDER BY audit.id DESC LIMIT 200")])
                return self.send(404,{"error":"Not found"})
        except PermissionError as e:return self.send(403,{"error":str(e)})
        except (ValueError,TypeError,KeyError,sqlite3.IntegrityError) as e:return self.send(400,{"error":str(e) if isinstance(e,ValueError) else "Invalid request or duplicate record"})
        except Exception as e:
            print(type(e).__name__,str(e),file=sys.stderr);return self.send(500,{"error":"Request could not be completed"})
if __name__=="__main__":
    if DEMO and HOST not in ("127.0.0.1","localhost","::1"):raise SystemExit("Demo mode must bind to localhost")
    bootstrap();print(f"PRISM running at http://{HOST}:{PORT} (demo={DEMO})",flush=True)
    ThreadingHTTPServer((HOST,PORT),Handler).serve_forever()
