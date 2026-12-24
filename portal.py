"""Teacher and Parent Portal. Run with Python 3.11+."""
import csv
import hashlib
import hmac
import io
import json
import os
import secrets
import sqlite3
import time
from contextlib import contextmanager
from http.cookies import SimpleCookie
from pathlib import Path
from socketserver import ThreadingMixIn
from wsgiref.simple_server import WSGIServer, make_server
from pdf_engine import PDF

ROOT = Path(__file__).resolve().parent
DB = Path(os.environ.get("PORTAL_DB", ROOT / "portal.sqlite3"))
DEMO = os.environ.get("PORTAL_DEMO", "1") == "1"
SOURCE_LOGIN_LIMIT = 60
ACCOUNT_LOGIN_LIMIT = 15
LOGIN_WINDOW_SECONDS = 300
SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
 password TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('admin','classroom','subject','parent')));
CREATE TABLE IF NOT EXISTS classrooms(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL);
CREATE TABLE IF NOT EXISTS subjects(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL);
CREATE TABLE IF NOT EXISTS teaching(user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
 class_id INTEGER REFERENCES classrooms(id) ON DELETE CASCADE, subject_id INTEGER REFERENCES subjects(id) ON DELETE CASCADE,
 UNIQUE(user_id,class_id,subject_id));
CREATE TABLE IF NOT EXISTS students(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
 class_id INTEGER NOT NULL REFERENCES classrooms(id), attendance REAL NOT NULL DEFAULT 100 CHECK(attendance BETWEEN 0 AND 100));
CREATE TABLE IF NOT EXISTS children(parent_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
 student_id INTEGER REFERENCES students(id) ON DELETE CASCADE, PRIMARY KEY(parent_id,student_id));
CREATE TABLE IF NOT EXISTS marks(id INTEGER PRIMARY KEY, student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
 subject_id INTEGER NOT NULL REFERENCES subjects(id), exam TEXT NOT NULL, score REAL NOT NULL,
 maximum REAL NOT NULL CHECK(maximum>0 AND score>=0 AND score<=maximum), remarks TEXT NOT NULL DEFAULT '',
 updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, UNIQUE(student_id,subject_id,exam));
CREATE TABLE IF NOT EXISTS subject_attendance(student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
 subject_id INTEGER NOT NULL REFERENCES subjects(id), percentage REAL NOT NULL CHECK(percentage BETWEEN 0 AND 100),
 PRIMARY KEY(student_id,subject_id));
CREATE TABLE IF NOT EXISTS announcements(id INTEGER PRIMARY KEY, author INTEGER NOT NULL REFERENCES users(id),
 class_id INTEGER REFERENCES classrooms(id), subject_id INTEGER REFERENCES subjects(id), title TEXT NOT NULL,
 body TEXT NOT NULL, created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
 subject_id INTEGER REFERENCES subjects(id), sender INTEGER NOT NULL REFERENCES users(id),
 recipient INTEGER NOT NULL REFERENCES users(id), body TEXT NOT NULL, created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 csrf TEXT NOT NULL, expires INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS login_attempts(source TEXT NOT NULL, email TEXT NOT NULL,
 failures INTEGER NOT NULL CHECK(failures>0), expires INTEGER NOT NULL,
 PRIMARY KEY(source,email));
CREATE INDEX IF NOT EXISTS login_attempts_expiry ON login_attempts(expires);
CREATE TABLE IF NOT EXISTS login_source_attempts(source TEXT PRIMARY KEY,
 failures INTEGER NOT NULL CHECK(failures>0), expires INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS login_source_attempts_expiry ON login_source_attempts(expires);
CREATE INDEX IF NOT EXISTS messages_thread ON messages(student_id, sender, recipient, subject_id);
"""

@contextmanager
def database():
    con = sqlite3.connect(DB, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()

def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 310000).hex()
    return salt + ":" + digest

def verify(password, stored):
    return hmac.compare_digest(password_hash(password, stored.split(":")[0]), stored)

def init():
    with database() as c:
        c.executescript(SCHEMA)
        c.execute("PRAGMA journal_mode=WAL")
        if c.execute("SELECT count(*) FROM users").fetchone()[0]:
            return
        if not DEMO:
            email = os.environ.get("PORTAL_ADMIN_EMAIL")
            password = os.environ.get("PORTAL_ADMIN_PASSWORD")
            if not email or not password or len(password)<12:
                raise RuntimeError("Set PORTAL_ADMIN_EMAIL and PORTAL_ADMIN_PASSWORD (12+ characters) for first startup.")
            c.execute("INSERT INTO users(name,email,password,role) VALUES(?,?,?,'admin')",
                      ("Portal Administrator", email.lower(), password_hash(password)))
            return
        users = [
            ("Ananya Sharma","classroom@school.test","classroom"),
            ("Rohit Mehta","subject@school.test","subject"),
            ("Priya Nair","parent@school.test","parent"),
            ("Kavya Rao","parent2@school.test","parent"),
            ("School Admin","admin@school.test","admin"),
            ("Meera Iyer","science@school.test","subject"),
            ("Arun Kumar","classb@school.test","classroom")]
        for name,email,role in users:
            c.execute("INSERT INTO users(name,email,password,role) VALUES(?,?,?,?)",
                      (name,email,password_hash("PortalDemo123!"),role))
        c.executemany("INSERT INTO classrooms(name) VALUES(?)",[("Grade 8 · Section A",),("Grade 8 · Section B",)])
        c.executemany("INSERT INTO subjects(name) VALUES(?)",[("Mathematics",),("Science",),("English",)])
        c.executemany("INSERT INTO teaching VALUES(?,?,?)",[(1,1,None),(2,1,1),(6,1,2),(7,2,None)])
        names = ["Aarav Nair","Diya Patel","Ishaan Rao","Meera Joshi","Riya Menon","Vihaan Shah","Anika Das","Kabir Singh"]
        for i,name in enumerate(names):
            c.execute("INSERT INTO students(name,class_id,attendance) VALUES(?,?,?)",(name,1,[96,92,88,98,94,81,97,91][i]))
        c.execute("INSERT INTO students(name,class_id,attendance) VALUES('Neel Verma',2,95)")
        c.executemany("INSERT INTO children VALUES(?,?)",[(3,1),(4,2)])
        for i in range(1,9):
            for s in range(1,4):
                c.execute("INSERT INTO marks(student_id,subject_id,exam,score,maximum,remarks) VALUES(?,?,?,?,100,?)",
                          (i,s,"Term 1",70+(i*7+s*5)%28,"Good progress" if s==1 else ""))
                c.execute("INSERT INTO subject_attendance VALUES(?,?,?)",(i,s,85+(i*3+s*2)%16))
        c.execute("INSERT INTO announcements(author,class_id,title,body) VALUES(1,1,?,?)",
                  ("Parent-teacher conference","The next parent-teacher conference is on Friday. Please use the inbox to arrange a time."))
        c.execute("INSERT INTO announcements(author,class_id,subject_id,title,body) VALUES(2,1,1,?,?)",
                  ("Mathematics revision","Practice worksheets will be reviewed during the next lesson."))
        c.execute("INSERT INTO messages(student_id,sender,recipient,body) VALUES(1,3,1,?)",
                  ("Hello Ms Sharma, could we discuss Aarav’s progress at the conference?",))

class Error(Exception):
    def __init__(self, status, message):
        self.status, self.message = status, message

def require(condition, status=400, message="Invalid request"):
    if not condition:
        raise Error(status, message)

def rows(c, sql, args=()):
    return [dict(r) for r in c.execute(sql,args)]

def text(data, key, limit=200):
    value = data.get(key, "")
    require(isinstance(value,str) and 0<len(value.strip())<=limit, message=f"Invalid {key}")
    return value.strip()

def number(data,key,low,high):
    try:
        value=float(data[key])
    except (ValueError,TypeError,KeyError):
        raise Error(400,f"Invalid {key}")
    require(low<=value<=high,message=f"Invalid {key}")
    return value

def ident(data,key):
    try:
        n=int(data[key])
        require(n>0)
        return n
    except (ValueError,TypeError,KeyError):
        raise Error(400,f"Invalid {key}")

def scope(c,u):
    if u["role"]=="admin":
        return "1=1", ()
    if u["role"]=="parent":
        return "EXISTS(SELECT 1 FROM children ch WHERE ch.student_id=s.id AND ch.parent_id=?)",(u["id"],)
    return "EXISTS(SELECT 1 FROM teaching t WHERE t.class_id=s.class_id AND t.user_id=?)",(u["id"],)

def student(c,u,sid):
    clause,args=scope(c,u)
    r=c.execute(f"SELECT s.*,cl.name class_name FROM students s JOIN classrooms cl ON cl.id=s.class_id WHERE s.id=? AND {clause}",(sid,*args)).fetchone()
    require(r is not None,404,"Student not found")
    return dict(r)

def can_subject(c,u,cl,sub):
    return u["role"]=="admin" or bool(c.execute(
        "SELECT 1 FROM teaching WHERE user_id=? AND class_id=? AND (subject_id=? OR subject_id IS NULL)",
        (u["id"],cl,sub)).fetchone())

def class_access(c,u,cl):
    return u["role"]=="admin" or bool(c.execute("SELECT 1 FROM teaching WHERE user_id=? AND class_id=? AND subject_id IS NULL",(u["id"],cl)).fetchone())

def visible_marks(c,u,s):
    result=rows(c,"SELECT m.*,sub.name subject FROM marks m JOIN subjects sub ON sub.id=m.subject_id WHERE student_id=? ORDER BY updated DESC,id DESC",(s["id"],))
    if u["role"]=="subject":
        result=[m for m in result if can_subject(c,u,s["class_id"],m["subject_id"])]
    return result

def visible_attendance(c,u,s):
    result=rows(c,"""SELECT a.*,sub.name subject FROM subject_attendance a
        JOIN subjects sub ON sub.id=a.subject_id WHERE student_id=? ORDER BY sub.name""",(s["id"],))
    if u["role"]=="subject":
        result=[a for a in result if can_subject(c,u,s["class_id"],a["subject_id"])]
    return result

def scoped_student(c,u,s):
    s["subject_attendance"]=visible_attendance(c,u,s)
    if u["role"]=="subject":
        values=[a["percentage"] for a in s["subject_attendance"]]
        s["attendance"]=sum(values)/len(values) if values else None
    return s

def contacts(c,u,s):
    teachers=rows(c,"""SELECT DISTINCT us.id,us.name,us.role,t.subject_id,sub.name subject FROM teaching t
        JOIN users us ON us.id=t.user_id LEFT JOIN subjects sub ON sub.id=t.subject_id WHERE t.class_id=?""",(s["class_id"],))
    parents=rows(c,"SELECT u.id,u.name,u.role FROM children ch JOIN users u ON u.id=ch.parent_id WHERE ch.student_id=?",(s["id"],))
    if u["role"]=="parent":
        return teachers
    if u["role"] in ("classroom","subject"):
        allowed={t["subject_id"] for t in teachers if t["id"]==u["id"]}
        return [dict(p,subject_id=sub,subject=next((t["subject"] for t in teachers if t["subject_id"]==sub),None))
                for p in parents for sub in allowed]
    return []

def pdf_report(s,marks):
    pdf=PDF()
    def header():
        pdf.page()
        pdf.rect(0,746,595,96,"0.06 0.16 0.25")
        pdf.text(40,802,11,"CSK SCHOOL  |  SCHOOL PORTAL","0.65 0.85 1")
        pdf.text(40,770,23,"Student progress report","1 1 1")
    header()
    y=714
    for line in pdf.wrap(s["name"],20,510):
        pdf.text(40,y,20,line); y-=24
    pdf.text(40,y,12,s["class_name"]+"  |  Roll #"+str(s["id"])); y-=30
    attendance=("%.1f%%" % s["attendance"]) if s["attendance"] is not None else "Not recorded"
    pdf.rect(40,y-12,515,32,"0.91 0.95 0.99")
    pdf.text(50,y,12,"Attendance: "+attendance); y-=43
    def space(height):
        nonlocal y
        if y-height<45:
            header(); y=710
    if s.get("subject_attendance"):
        pdf.text(40,y,16,"Subject attendance"); y-=22
        for a in s["subject_attendance"]:
            space(18); pdf.text(48,y,12,f"{a['subject']}  -  {a['percentage']:g}%"); y-=18
        y-=12
    space(25)
    pdf.text(40,y,16,"Academic results"); y-=22
    for m in marks:
        lines=pdf.wrap(m["subject"]+" - "+m["exam"],13,380)
        for i,line in enumerate(lines):
            space(19)
            pdf.text(40,y,13,line)
            if i==0: pdf.text(445,y,12,f"{m['score']:g} / {m['maximum']:g}")
            y-=18
        if m["remarks"]:
            for line in pdf.wrap(m["remarks"],10,500):
                space(14); pdf.text(48,y,10,line,"0.32 0.41 0.50"); y-=14
        y-=8
    for i,commands in enumerate(pdf.pages):
        commands.append("0.85 0.89 0.93 rg 40 35 515 1 re f")
        pdf.text(40,20,9,"CSK School  |  Student records","0.32 0.41 0.50")
        commands.append(pdf.pages[-1].pop())
        pdf.text(495,20,9,f"{i+1} / {len(pdf.pages)}","0.32 0.41 0.50")
        commands.append(pdf.pages[-1].pop())
    return pdf.build()

def api(c,u,method,path,data):
    parts=path.strip("/").split("/")
    if path=="/api/bootstrap" and method=="GET":
        clause,args=scope(c,u)
        students=rows(c,f"SELECT s.*,cl.name class_name FROM students s JOIN classrooms cl ON cl.id=s.class_id WHERE {clause} ORDER BY s.name",args)
        for s in students:
            scoped_student(c,u,s)
            s["marks"]=visible_marks(c,u,s)
            s["contacts"]=contacts(c,u,s)
            if u["role"]=="subject":
                s["allowed_subjects"]=[r["id"] for r in c.execute("SELECT id FROM subjects") if can_subject(c,u,s["class_id"],r["id"])]
        if u["role"]=="admin":
            classes=rows(c,"SELECT * FROM classrooms ORDER BY name")
            subjects=rows(c,"SELECT * FROM subjects ORDER BY name")
        elif u["role"]=="parent":
            classes=rows(c,f"SELECT DISTINCT cl.* FROM classrooms cl JOIN students s ON s.class_id=cl.id WHERE {clause}",args)
            subjects=rows(c,"SELECT * FROM subjects ORDER BY name")
        else:
            classes=rows(c,"SELECT DISTINCT cl.* FROM classrooms cl JOIN teaching t ON t.class_id=cl.id WHERE t.user_id=?",(u["id"],))
            if u["role"]=="subject":
                for cl in classes:
                    cl["allowed_subjects"]=[r["subject_id"] for r in c.execute("SELECT subject_id FROM teaching WHERE user_id=? AND class_id=?",(u["id"],cl["id"]))]
            subjects=rows(c,"""SELECT DISTINCT sub.* FROM subjects sub JOIN teaching t
                ON t.subject_id=sub.id OR t.subject_id IS NULL WHERE t.user_id=? ORDER BY sub.name""",(u["id"],))
        classids={cl["id"] for cl in classes}
        announcements=rows(c,"""SELECT a.*,u.name author_name,sub.name subject,cl.name class_name
            FROM announcements a JOIN users u ON u.id=a.author LEFT JOIN subjects sub ON sub.id=a.subject_id
            LEFT JOIN classrooms cl ON cl.id=a.class_id ORDER BY a.id DESC""")
        announcements=[a for a in announcements if (a["class_id"] is None or a["class_id"] in classids)
                       and (u["role"]!="subject" or a["subject_id"] is None or
                            can_subject(c,u,a["class_id"],a["subject_id"]))]
        messages=rows(c,"""SELECT m.*,a.name sender_name,b.name recipient_name FROM messages m
            JOIN users a ON a.id=m.sender JOIN users b ON b.id=m.recipient
            WHERE m.sender=? OR m.recipient=? ORDER BY m.id""",(u["id"],u["id"]))
        allowed={s["id"] for s in students}
        messages=[m for m in messages if m["student_id"] in allowed]
        result=dict(user=u,students=students,classes=classes,subjects=subjects,announcements=announcements,messages=messages)
        if u["role"]=="admin":
            result["users"]=rows(c,"SELECT id,name,email,role FROM users ORDER BY name")
            result["assignments"]=rows(c,"SELECT * FROM teaching")
            result["links"]=rows(c,"SELECT * FROM children")
        return result
    if path=="/api/students" and method=="POST":
        require(u["role"] in ("admin","classroom"),403,"Classroom teacher required")
        cl=ident(data,"class_id")
        require(class_access(c,u,cl),403,"Classroom access denied")
        require(c.execute("SELECT 1 FROM classrooms WHERE id=?",(cl,)).fetchone(),400,"Unknown classroom")
        sid=c.execute("INSERT INTO students(name,class_id,attendance) VALUES(?,?,?)",
                      (text(data,"name",100),cl,number(data,"attendance",0,100))).lastrowid
        return {"id":sid}
    if len(parts)==3 and parts[:2]==["api","students"]:
        sid=ident({"id":parts[2]},"id")
        s=student(c,u,sid)
        require(u["role"] in ("admin","classroom") and class_access(c,u,s["class_id"]),403,"Classroom access denied")
        if method=="PUT":
            c.execute("UPDATE students SET name=?,attendance=? WHERE id=?",(text(data,"name",100),number(data,"attendance",0,100),sid))
            return {"ok":True}
        if method=="DELETE":
            c.execute("DELETE FROM students WHERE id=?",(sid,))
            return {"ok":True}
    if path=="/api/marks" and method=="POST":
        sid,sub=ident(data,"student_id"),ident(data,"subject_id")
        s=student(c,u,sid)
        require(u["role"] in ("admin","classroom","subject") and can_subject(c,u,s["class_id"],sub),403,"Subject access denied")
        require(c.execute("SELECT 1 FROM subjects WHERE id=?",(sub,)).fetchone(),400,"Unknown subject")
        maximum=number(data,"maximum",0.01,100000)
        score=number(data,"score",0,maximum)
        remarks=data.get("remarks","")
        require(isinstance(remarks,str) and len(remarks)<=1000)
        c.execute("""INSERT INTO marks(student_id,subject_id,exam,score,maximum,remarks) VALUES(?,?,?,?,?,?)
            ON CONFLICT(student_id,subject_id,exam) DO UPDATE SET score=excluded.score,maximum=excluded.maximum,
            remarks=excluded.remarks,updated=CURRENT_TIMESTAMP""",(sid,sub,text(data,"exam",100),score,maximum,remarks))
        return {"ok":True}
    if path=="/api/attendance" and method=="POST":
        s=student(c,u,ident(data,"student_id"))
        sub=ident(data,"subject_id")
        require(u["role"] in ("admin","classroom","subject") and can_subject(c,u,s["class_id"],sub),403,"Subject access denied")
        require(c.execute("SELECT 1 FROM subjects WHERE id=?",(sub,)).fetchone(),400)
        c.execute("""INSERT INTO subject_attendance VALUES(?,?,?) ON CONFLICT(student_id,subject_id)
            DO UPDATE SET percentage=excluded.percentage""",(s["id"],sub,number(data,"percentage",0,100)))
        return {"ok":True}
    if path=="/api/announcements" and method=="POST":
        require(u["role"]!="parent",403)
        cl=ident(data,"class_id")
        sub=ident(data,"subject_id") if u["role"]=="subject" else None
        require(can_subject(c,u,cl,sub) if sub else class_access(c,u,cl),403,"Class access denied")
        require(c.execute("SELECT 1 FROM classrooms WHERE id=?",(cl,)).fetchone(),400)
        c.execute("INSERT INTO announcements(author,class_id,subject_id,title,body) VALUES(?,?,?,?,?)",
                  (u["id"],cl,sub,text(data,"title",120),text(data,"body",3000)))
        return {"ok":True}
    if path=="/api/messages" and method=="POST":
        s=student(c,u,ident(data,"student_id"))
        recipient=ident(data,"recipient")
        sub=ident(data,"subject_id") if data.get("subject_id") else None
        valid=contacts(c,u,s)
        require(any(x["id"]==recipient and x.get("subject_id")==sub for x in valid),403,"Contact access denied")
        c.execute("INSERT INTO messages(student_id,subject_id,sender,recipient,body) VALUES(?,?,?,?,?)",
                  (s["id"],sub,u["id"],recipient,text(data,"body",3000)))
        return {"ok":True}
    if path.startswith("/api/admin/") and method=="POST":
        require(u["role"]=="admin",403)
        if path=="/api/admin/classrooms":
            c.execute("INSERT INTO classrooms(name) VALUES(?)",(text(data,"name",100),))
        elif path=="/api/admin/subjects":
            c.execute("INSERT INTO subjects(name) VALUES(?)",(text(data,"name",100),))
        elif path=="/api/admin/users":
            role=text(data,"role",20)
            require(role in ("classroom","subject","parent","admin"))
            password=text(data,"password",200)
            require(len(password)>=12,400,"Password must contain at least 12 characters")
            email=text(data,"email",254).lower()
            require("@" in email,400,"Invalid email")
            c.execute("INSERT INTO users(name,email,password,role) VALUES(?,?,?,?)",
                      (text(data,"name",100),email,password_hash(password),role))
        elif path=="/api/admin/assign":
            uid,cl=ident(data,"user_id"),ident(data,"class_id")
            target=c.execute("SELECT role FROM users WHERE id=?",(uid,)).fetchone()
            require(target and target["role"] in ("classroom","subject"))
            sub=ident(data,"subject_id") if target["role"]=="subject" else None
            require(not c.execute("SELECT 1 FROM teaching WHERE user_id=? AND class_id=? AND subject_id IS ?",(uid,cl,sub)).fetchone(),400,"Assignment already exists")
            c.execute("INSERT INTO teaching VALUES(?,?,?)",(uid,cl,sub))
        elif path=="/api/admin/link":
            uid,sid=ident(data,"user_id"),ident(data,"student_id")
            target=c.execute("SELECT role FROM users WHERE id=?",(uid,)).fetchone()
            require(target and target["role"]=="parent")
            c.execute("INSERT INTO children VALUES(?,?)",(uid,sid))
        elif path=="/api/admin/unassign":
            uid,cl=ident(data,"user_id"),ident(data,"class_id")
            sub=ident(data,"subject_id") if data.get("subject_id") else None
            c.execute("DELETE FROM teaching WHERE user_id=? AND class_id=? AND subject_id IS ?",(uid,cl,sub))
        elif path=="/api/admin/unlink":
            c.execute("DELETE FROM children WHERE parent_id=? AND student_id=?",(ident(data,"user_id"),ident(data,"student_id")))
        elif path=="/api/admin/reset-password":
            uid=ident(data,"user_id")
            password=text(data,"password",200)
            require(len(password)>=12,400,"Password must contain at least 12 characters")
            require(c.execute("SELECT 1 FROM users WHERE id=?",(uid,)).fetchone(),404,"Account not found")
            c.execute("UPDATE users SET password=? WHERE id=?",(password_hash(password),uid))
            c.execute("DELETE FROM sessions WHERE user_id=?",(uid,))
        else:
            raise Error(404,"Not found")
        return {"ok":True}
    raise Error(404,"Not found")

class Server(ThreadingMixIn, WSGIServer):
    daemon_threads=True

def application(env,start):
    method=env["REQUEST_METHOD"]
    path=env.get("PATH_INFO","/")
    headers=[("X-Content-Type-Options","nosniff"),("X-Frame-Options","DENY"),
             ("Referrer-Policy","same-origin"),("Cache-Control","no-store"),
             ("Content-Security-Policy","default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")]
    status=200
    content_type="application/json; charset=utf-8"
    try:
        if not path.startswith("/api/"):
            files={"/":("index.html","text/html; charset=utf-8"),"/app.js":("app.js","text/javascript; charset=utf-8"),
                   "/style.css":("style.css","text/css; charset=utf-8"),"/guide.pdf":("output/pdf/Portal Guide.pdf","application/pdf"),
                   "/manifest.json":("manifest.json","application/manifest+json"),"/sw.js":("sw.js","text/javascript; charset=utf-8"),
                   "/icon.svg":("icon.svg","image/svg+xml")}
            require(method=="GET" and path in files,404,"Not found")
            file,content_type=files[path]
            require((ROOT/file).is_file(),404,"File not found")
            body=(ROOT/file).read_bytes()
        else:
            cookie=SimpleCookie()
            try:
                cookie.load(env.get("HTTP_COOKIE",""))
            except Exception:
                pass
            token=cookie["portal_session"].value if "portal_session" in cookie else ""
            data={}
            if method in ("POST","PUT","DELETE"):
                length=int(env.get("CONTENT_LENGTH") or 0)
                require(0<=length<=16384,413,"Request too large")
                if length:
                    require(env.get("CONTENT_TYPE","").split(";")[0]=="application/json",415,"JSON required")
                    try:
                        data=json.loads(env["wsgi.input"].read(length))
                    except (ValueError,UnicodeError):
                        raise Error(400,"Invalid JSON")
                    require(isinstance(data,dict))
            with database() as c:
                if path=="/api/config" and method=="GET":
                    result={"demo":DEMO}
                    body=json.dumps(result).encode()
                elif path=="/api/login" and method=="POST":
                    ip=env.get("REMOTE_ADDR","")
                    now=int(time.time())
                    email=text(data,"email",254).lower()
                    password=text(data,"password",200)
                    source_attempts=c.execute("SELECT failures,expires FROM login_source_attempts WHERE source=?",(ip,)).fetchone()
                    account_attempts=c.execute("SELECT failures,expires FROM login_attempts WHERE source=? AND email=?",
                                               (ip,email)).fetchone()
                    require(source_attempts is None or source_attempts["expires"]<=now or
                            source_attempts["failures"]<SOURCE_LOGIN_LIMIT,
                            429,"Too many attempts from this address. Try again later.")
                    require(account_attempts is None or account_attempts["expires"]<=now or
                            account_attempts["failures"]<ACCOUNT_LOGIN_LIMIT,
                            429,"Too many attempts for this account. Try again later.")
                    u=c.execute("SELECT * FROM users WHERE email=?",(email,)).fetchone()
                    if not u or not verify(password,u["password"]):
                        c.execute("BEGIN IMMEDIATE")
                        c.execute("DELETE FROM login_attempts WHERE expires<=?",(now,))
                        c.execute("DELETE FROM login_source_attempts WHERE expires<=?",(now,))
                        source_attempts=c.execute("SELECT failures FROM login_source_attempts WHERE source=?",(ip,)).fetchone()
                        account_attempts=c.execute("SELECT failures FROM login_attempts WHERE source=? AND email=?",
                                                   (ip,email)).fetchone()
                        require(source_attempts is None or source_attempts["failures"]<SOURCE_LOGIN_LIMIT,
                                429,"Too many attempts from this address. Try again later.")
                        require(account_attempts is None or account_attempts["failures"]<ACCOUNT_LOGIN_LIMIT,
                                429,"Too many attempts for this account. Try again later.")
                        source_failures=source_attempts["failures"]+1 if source_attempts else 1
                        account_failures=account_attempts["failures"]+1 if account_attempts else 1
                        c.execute("""INSERT INTO login_source_attempts(source,failures,expires) VALUES(?,?,?)
                            ON CONFLICT(source) DO UPDATE SET failures=excluded.failures,expires=excluded.expires""",
                            (ip,source_failures,now+LOGIN_WINDOW_SECONDS))
                        c.execute("""INSERT INTO login_attempts(source,email,failures,expires) VALUES(?,?,?,?)
                            ON CONFLICT(source,email) DO UPDATE SET failures=excluded.failures,expires=excluded.expires""",
                            (ip,email,account_failures,now+LOGIN_WINDOW_SECONDS))
                        c.commit()
                        raise Error(401,"Invalid email or password")
                    # Recheck the credential while holding SQLite's write lock.
                    # A password reset that commits first must invalidate this login.
                    c.execute("BEGIN IMMEDIATE")
                    current=c.execute("SELECT id,password FROM users WHERE email=?",(email,)).fetchone()
                    require(current is not None and current["id"]==u["id"] and
                            hmac.compare_digest(current["password"],u["password"]),
                            401,"Invalid email or password")
                    c.execute("DELETE FROM login_attempts WHERE source=? AND email=?",(ip,email))
                    token=secrets.token_urlsafe(32)
                    csrf=secrets.token_urlsafe(24)
                    c.execute("DELETE FROM sessions WHERE expires<?",(now,))
                    c.execute("INSERT INTO sessions VALUES(?,?,?,?)",(token,u["id"],csrf,now+28800))
                    secure="; Secure" if os.environ.get("PORTAL_SECURE_COOKIE")=="1" else ""
                    headers.append(("Set-Cookie",f"portal_session={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age=28800{secure}"))
                    result={"csrf":csrf}
                else:
                    session=c.execute("""SELECT u.id,u.name,u.email,u.role,se.csrf FROM sessions se JOIN users u
                        ON u.id=se.user_id WHERE se.token=? AND se.expires>?""",(token,int(time.time()))).fetchone()
                    require(session is not None,401,"Please sign in")
                    u={k:session[k] for k in ("id","name","email","role")}
                    if method!="GET":
                        # Serialize writes with password resets and session revocations.
                        c.execute("BEGIN IMMEDIATE")
                        active=c.execute("SELECT csrf FROM sessions WHERE token=? AND expires>?",
                                         (token,int(time.time()))).fetchone()
                        require(active is not None,401,"Please sign in")
                        require(hmac.compare_digest(env.get("HTTP_X_CSRF_TOKEN",""),active["csrf"]),
                                403,"Invalid request token")
                    if path=="/api/logout" and method=="POST":
                        c.execute("DELETE FROM sessions WHERE token=?",(token,))
                        headers.append(("Set-Cookie","portal_session=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0"))
                        result={"ok":True}
                    elif path=="/api/password" and method=="POST":
                        old=text(data,"current",200)
                        new=text(data,"password",200)
                        stored=c.execute("SELECT password FROM users WHERE id=?",(u["id"],)).fetchone()[0]
                        require(verify(old,stored),403,"Current password is incorrect")
                        require(len(new)>=12,400,"Password must contain at least 12 characters")
                        c.execute("UPDATE users SET password=? WHERE id=?",(password_hash(new),u["id"]))
                        c.execute("DELETE FROM sessions WHERE user_id=? AND token<>?",(u["id"],token))
                        result={"ok":True}
                    elif path=="/api/session" and method=="GET":
                        result={"csrf":session["csrf"]}
                    elif path.startswith("/api/report/") and method=="GET":
                        sid=ident({"id":path.split("/")[-1]},"id")
                        s=scoped_student(c,u,student(c,u,sid))
                        body=pdf_report(s,visible_marks(c,u,s))
                        content_type="application/pdf"
                        headers.append(("Content-Disposition",f'attachment; filename="student-{sid}-report.pdf"'))
                        result=None
                    elif path=="/api/export" and method=="GET":
                        clause,args=scope(c,u)
                        students=rows(c,f"SELECT s.*,cl.name class_name FROM students s JOIN classrooms cl ON cl.id=s.class_id WHERE {clause}",args)
                        buf=io.StringIO()
                        writer=csv.writer(buf)
                        writer.writerow(["Roll","Name","Class","Attendance","Subject","Exam","Score","Maximum"])
                        def safe(v):
                            return "'"+v if isinstance(v,str) and v[:1] in ("=","+","-","@","\t","\r") else v
                        for s in students:
                            scoped_student(c,u,s)
                            for m in visible_marks(c,u,s) or [{}]:
                                writer.writerow([safe(v) for v in [s["id"],s["name"],s["class_name"],s["attendance"],m.get("subject",""),m.get("exam",""),m.get("score",""),m.get("maximum","")]])
                        body=buf.getvalue().encode("utf-8-sig")
                        content_type="text/csv; charset=utf-8"
                        headers.append(("Content-Disposition",'attachment; filename="academic-records.csv"'))
                        result=None
                    else:
                        if path=="/api/bootstrap" and method=="GET":
                            result=api(c,u,method,path,data)
                        else:
                            result=api(c,u,method,path,data)
                    if result is not None:
                        body=json.dumps(result,allow_nan=False).encode()
                    elif path not in ("/api/export",) and not path.startswith("/api/report/"):
                        body=b"{}"
                if path=="/api/login":
                    body=json.dumps(result).encode()
    except Error as e:
        status=e.status
        content_type="application/json; charset=utf-8"
        body=json.dumps({"error":e.message}).encode()
    except (sqlite3.IntegrityError,ValueError,TypeError):
        status=400
        content_type="application/json; charset=utf-8"
        body=b'{"error":"Invalid or duplicate record"}'
    except Exception:
        import traceback
        traceback.print_exc()
        status=500
        content_type="application/json; charset=utf-8"
        body=b'{"error":"Internal server error"}'
    labels={200:"OK",400:"Bad Request",401:"Unauthorized",403:"Forbidden",404:"Not Found",413:"Payload Too Large",
            415:"Unsupported Media Type",429:"Too Many Requests",500:"Internal Server Error"}
    start(f"{status} {labels.get(status,'Error')}",headers+[("Content-Type",content_type),("Content-Length",str(len(body)))])
    return [body]

if __name__=="__main__":
    init()
    host=os.environ.get("PORTAL_HOST","127.0.0.1")
    port=int(os.environ.get("PORT","8000"))
    with make_server(host,port,application,server_class=Server) as server:
        print(f"Portal running at http://{host}:{port}",flush=True)
        server.serve_forever()
