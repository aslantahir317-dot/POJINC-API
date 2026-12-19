from __future__ import annotations
import base64, hashlib, hmac, json, os, secrets, time
import psycopg
from psycopg.rows import dict_row
from psycopg.errors import UniqueViolation
from pathlib import Path
from typing import Any
import httpx
from fastapi import FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

APP_NAME = "POJINC API"
SIGNING_SECRET = os.getenv("POJINC_SIGNING_SECRET", "")
ADMIN_KEY = os.getenv("POJINC_ADMIN_KEY", "")
UPSTREAM_BASE_URL = os.getenv("UPSTREAM_BASE_URL", "").rstrip("/")
UPSTREAM_API_KEY = os.getenv("UPSTREAM_API_KEY", "")
UPSTREAM_MODEL = os.getenv("UPSTREAM_MODEL", "")
DATABASE_URL = os.getenv("DATABASE_URL", "")
app = FastAPI(title=APP_NAME, version="0.2.0")
app.mount("/static", StaticFiles(directory="static"), name="static")

def db():
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL is not configured")
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)

@app.on_event("startup")
def startup():
    if not DATABASE_URL:
        return
    with db() as c:
        c.execute("CREATE TABLE IF NOT EXISTS users(id BIGSERIAL PRIMARY KEY, username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, created_at BIGINT NOT NULL)")
        c.execute("CREATE TABLE IF NOT EXISTS api_keys(id BIGSERIAL PRIMARY KEY, user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE, label TEXT NOT NULL, key_hash TEXT UNIQUE NOT NULL, prefix TEXT NOT NULL, created_at BIGINT NOT NULL)")
        c.execute("CREATE INDEX IF NOT EXISTS api_keys_user_id_idx ON api_keys(user_id)")

def hash_password(p):
    salt=secrets.token_bytes(16); d=hashlib.pbkdf2_hmac("sha256",p.encode(),salt,240000)
    return base64.urlsafe_b64encode(salt+d).decode()

def check_password(p, stored):
    try:
        raw=base64.urlsafe_b64decode(stored); return hmac.compare_digest(hashlib.pbkdf2_hmac("sha256",p.encode(),raw[:16],240000),raw[16:])
    except Exception: return False

def session_token(uid):
    if not SIGNING_SECRET: raise HTTPException(503,"POJINC_SIGNING_SECRET is not configured")
    p=base64.urlsafe_b64encode(json.dumps({"uid":uid,"exp":int(time.time())+1209600}).encode()).decode().rstrip("=")
    s=hmac.new(SIGNING_SECRET.encode(),p.encode(),hashlib.sha256).hexdigest()
    return p+"."+s

def user_from(request):
    try:
        p,s=request.cookies["pojinc_session"].rsplit(".",1)
        want=hmac.new(SIGNING_SECRET.encode(),p.encode(),hashlib.sha256).hexdigest()
        if not SIGNING_SECRET or not hmac.compare_digest(s,want): raise ValueError()
        data=json.loads(base64.urlsafe_b64decode(p+"="*(-len(p)%4)))
        if data["exp"]<int(time.time()): raise ValueError()
        with db() as c: u=c.execute("SELECT id,username FROM users WHERE id=%s",(data["uid"],)).fetchone()
        if not u: raise ValueError()
        return u
    except Exception: raise HTTPException(401,"Please sign in")

def issue_key(uid,label):
    key="pja_"+secrets.token_urlsafe(32); digest=hashlib.sha256(key.encode()).hexdigest()
    with db() as c: c.execute("INSERT INTO api_keys(user_id,label,key_hash,prefix,created_at) VALUES(%s,%s,%s,%s,%s)",(uid,label[:40],digest,key[:12],int(time.time())))
    return key

def require_api_key(auth):
    if not auth or not auth.startswith("Bearer "): raise HTTPException(401,"Missing Bearer API key")
    key=auth[7:].strip(); digest=hashlib.sha256(key.encode()).hexdigest()
    with db() as c: row=c.execute("SELECT id FROM api_keys WHERE key_hash=%s",(digest,)).fetchone()
    if row: return
    # Backward compatibility for legacy admin-issued signed keys
    try:
        raw=base64.urlsafe_b64decode(key[4:]+"="*(-len(key[4:])%4))
        token,sig=raw.rsplit(b".",1)
        expected=hmac.new(SIGNING_SECRET.encode(),token,hashlib.sha256).digest()
        if key.startswith("pja_") and SIGNING_SECRET and hmac.compare_digest(sig,expected): return
    except Exception: pass
    raise HTTPException(401,"Invalid API key")

@app.get("/")
async def root(): return FileResponse("static/index.html")

@app.get("/health")
async def health(): return {"status":"ok","service":"POJINC","model_configured":str(bool(UPSTREAM_BASE_URL and UPSTREAM_MODEL)).lower()}

@app.post("/auth/register")
async def register(request:Request,response:Response):
    d=await request.json(); name=str(d.get("username","")).strip().lower(); pw=str(d.get("password",""))
    if len(name)<3 or len(name)>24 or not name.replace("_","").isalnum(): raise HTTPException(400,"Kullanıcı adı 3-24 karakter olmalı.")
    if len(pw)<8 or len(pw)>128: raise HTTPException(400,"Şifre en az 8 karakter olmalı.")
    try:
        with db() as c: uid=c.execute("INSERT INTO users(username,password_hash,created_at) VALUES(%s,%s,%s) RETURNING id",(name,hash_password(pw),int(time.time()))).fetchone()["id"]
    except UniqueViolation: raise HTTPException(409,"Bu kullanıcı adı zaten alınmış.")
    response.set_cookie("pojinc_session",session_token(uid),httponly=True,secure=True,samesite="lax",max_age=1209600)
    return {"username":name}

@app.post("/auth/login")
async def login(request:Request,response:Response):
    d=await request.json(); name=str(d.get("username","")).strip().lower(); pw=str(d.get("password",""))
    with db() as c: u=c.execute("SELECT * FROM users WHERE username=%s",(name,)).fetchone()
    if not u or not check_password(pw,u["password_hash"]): raise HTTPException(401,"Kullanıcı adı veya şifre hatalı.")
    response.set_cookie("pojinc_session",session_token(u["id"]),httponly=True,secure=True,samesite="lax",max_age=1209600)
    return {"username":name}

@app.post("/auth/logout")
async def logout(response:Response):
    response.delete_cookie("pojinc_session"); return {"ok":True}

@app.get("/account")
async def account(request:Request):
    u=user_from(request)
    with db() as c: rows=c.execute("SELECT id,label,prefix,created_at FROM api_keys WHERE user_id=%s ORDER BY id DESC",(u["id"],)).fetchall()
    return {"username":u["username"],"keys":[dict(x) for x in rows]}

@app.post("/account/keys")
async def new_key(request:Request):
    u=user_from(request); d=await request.json()
    return {"api_key":issue_key(u["id"],str(d.get("label","My API key")).strip() or "My API key"),"warning":"Bu anahtar yalnızca bir kez gösterilir."}

@app.delete("/account/keys/{kid}")
async def delete_key(kid:int,request:Request):
    u=user_from(request)
    with db() as c: cur=c.execute("DELETE FROM api_keys WHERE id=%s AND user_id=%s",(kid,u["id"]))
    if not cur.rowcount: raise HTTPException(404,"API anahtarı bulunamadı.")
    return {"ok":True}

@app.post("/admin/keys")
async def admin_key(x_admin_key:str|None=Header(default=None)):
    if not ADMIN_KEY or not x_admin_key or not hmac.compare_digest(x_admin_key,ADMIN_KEY): raise HTTPException(401,"Invalid admin key")
    with db() as c: uid=c.execute("INSERT INTO users(username,password_hash,created_at) VALUES(%s,%s,%s) RETURNING id",("admin-"+secrets.token_hex(4),hash_password(secrets.token_urlsafe(24)),int(time.time()))).fetchone()["id"]
    return {"api_key":issue_key(uid,"Admin key")}

@app.get("/v1/models")
async def models(authorization:str|None=Header(default=None)):
    require_api_key(authorization)
    return {"object":"list","data":[{"id":UPSTREAM_MODEL,"object":"model","owned_by":"pojinc"}] if UPSTREAM_MODEL else []}

@app.post("/v1/chat/completions")
async def chat(request:Request,authorization:str|None=Header(default=None)):
    require_api_key(authorization)
    if not UPSTREAM_BASE_URL or not UPSTREAM_MODEL: raise HTTPException(503,"Model bağlantısı yapılandırılmamış.")
    try: payload=await request.json()
    except Exception: raise HTTPException(400,"Geçersiz JSON.")
    if not isinstance(payload,dict) or not isinstance(payload.get("messages"),list): raise HTTPException(400,"messages dizisi gerekli.")
    payload["model"]=UPSTREAM_MODEL; headers={"Content-Type":"application/json"}
    if UPSTREAM_API_KEY: headers["Authorization"]="Bearer "+UPSTREAM_API_KEY
    try:
        async with httpx.AsyncClient(timeout=120) as client: r=await client.post(UPSTREAM_BASE_URL+"/chat/completions",json=payload,headers=headers)
        return JSONResponse(status_code=r.status_code,content=r.json() if r.content else {})
    except httpx.TimeoutException: raise HTTPException(504,"Model sunucusu zaman aşımına uğradı.")
    except httpx.RequestError: raise HTTPException(502,"Model sunucusuna bağlanılamadı.")
    except ValueError: raise HTTPException(502,"Model sunucusu geçersiz yanıt verdi.")
