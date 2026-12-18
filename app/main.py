"""Local-only Yulduz Bank simulator. SQLite transactions isolate each profile."""

import json, os, sqlite3, time, secrets, io, base64
from pathlib import Path
from . import operations as ops, workflows as flows
from contextlib import contextmanager
import pyotp, qrcode, qrcode.image.svg
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import FastAPI, Request, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from app.bank import workspace, open_card, change, transfer, CONTACTS, RATES
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
DB = Path(os.environ.get("YULDUZ_DB", ROOT / "yulduz.sqlite3"))
UI = ROOT / "static/ui"
app = FastAPI(title="Yulduz Bank")
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["localhost", "127.0.0.1", "testserver"]
    + ([ops.LAN] if ops.LAN else []),
)
app.mount("/ui", StaticFiles(directory=UI), name="ui")
ph = PasswordHasher()


@contextmanager
def conn():
    c = sqlite3.connect(DB, timeout=10)
    c.row_factory = sqlite3.Row
    try:
        with c:
            c.execute("begin immediate")
            yield c
    finally:
        c.close()


def init():
    DB.touch(mode=0o600, exist_ok=True)
    with conn() as c:
        ops.schema(c)
        c.execute(
            "create table if not exists profiles(login text primary key,pw text,otp text,recovery text,last_step integer,data text)"
        )
        c.execute(
            "create table if not exists sessions(id text primary key,login text,expires real,pending text)"
        )
        if not c.execute("select 1 from profiles where login='demo'").fetchone():
            c.execute(
                "insert into profiles values('demo',null,null,null,0,?)",
                (json.dumps(workspace("Samir", True)),),
            )

        flows.init(c)


init()


@app.middleware("http")
async def local(request: Request, call_next):
    if not ops.local(request) and request.url.path in {
        "/admin",
        "/developer",
        "/presentation",
        "/ui/desk.js",
        "/ui/desk.css",
        "/ui/staff.html",
        "/docs",
        "/openapi.json",
    }:
        return Response(status_code=403)
    if request.method == "POST" and (
        (
            request.headers.get("origin")
            and request.headers["origin"] != "http://" + request.headers.get("host", "")
        )
        or request.headers.get("x-yulduz") != "1"
        or request.headers.get("sec-fetch-site") == "cross-site"
    ):
        return Response(status_code=403)
    r = await call_next(request)
    r.headers["Cache-Control"] = "no-store"
    r.headers["X-Frame-Options"] = "DENY"
    return r


def check(ok, msg="invalid"):
    if not ok:
        raise HTTPException(400, msg)


def password(u, p):
    try:
        return bool(u and u["pw"] and ph.verify(u["pw"], p))
    except VerifyMismatchError:
        return False


class Authenticator:
    def verify(self, c, u, code):
        step = int(time.time() / 30)
        if step <= u["last_step"] or not pyotp.TOTP(u["otp"]).verify(code):
            return False
        c.execute("update profiles set last_step=? where login=?", (step, u["login"]))
        return True


class Backup:
    def verify(self, c, u, code):
        if not u["recovery"]:
            return False
        try:
            ph.verify(u["recovery"], code)
        except VerifyMismatchError:
            return False
        c.execute("update profiles set recovery=null where login=?", (u["login"],))
        return True


def factor(c, u, code):
    method = Authenticator() if len(code) == 6 else Backup()
    check(code.isascii() and method.verify(c, u, code), "code")


def session(c, token):
    u = c.execute(
        "select * from sessions join profiles using(login) where id=? and expires>?",
        (token, time.time()),
    ).fetchone()
    if not u:
        raise HTTPException(401, "login")
    return u


def view(u, w):
    return dict(
        **w, login=u["login"], otp=bool(u["otp"]), contacts=CONTACTS, rates=RATES
    )


@app.get("/api/me")
def me(request: Request):
    with conn() as c:
        u = session(c, request.cookies.get("yb", ""))
        w = json.loads(u["data"])
        w["numbers"] = flows.numbers(c, u["login"])
        w["cases"] = flows.cases(c, u["login"])
        w["revision"] = ops.revision(c, u["login"])
        return view(u, ops.customer_view(w))


def profile_names(data):
    names = {}
    for field, minimum in (("name", 3), ("surname", 1)):
        value = data.get(field)
        check(isinstance(value, str), field)
        value = value.strip()
        check(len(value) <= 35 and sum(c.isalpha() for c in value) >= minimum, field)
        names[field] = value
    return names


attempts = {}


@app.post("/api/{op}")
def command(op: str, d: dict, request: Request, response: Response):
    token = request.cookies.get("yb", "")
    login = str(d.get("login", "")).strip().lower()
    pw = str(d.get("password", ""))
    code = str(d.get("code", "")).strip()
    with conn() as c:
        c.execute("delete from sessions where expires<=?", (time.time(),))
        if not ops.local(request) and op in {
            "login",
            "demo",
            "register",
            "setup",
            "enable",
            "password",
            "disable",
        }:
            raise HTTPException(403, "guest")
        if op == "join":
            names = profile_names(d)
            login = "guest-" + secrets.token_hex(5)
            w = workspace(**names)
            w["guest"] = True
            c.execute(
                "insert into profiles values(?,null,null,null,0,?)",
                (login, json.dumps(w)),
            )
        if op == "logout":
            old = c.execute(
                "select login from sessions where id=?", (token,)
            ).fetchone()
            if old:
                ops.log(c, request, old[0], old[0], "LOGOUT")
            c.execute("delete from sessions where id=?", (token,))
            response.delete_cookie("yb")
            return {}
        if op in ("login", "register", "demo", "join"):
            if op == "register":
                names = profile_names(d)
                check(
                    isinstance(d.get("password"), str) and 8 <= len(pw) <= 128, "length"
                )
                check(3 <= len(login) <= 48, "username")
                check(login != "demo", "taken")
            if op == "demo":
                login = "demo"
            else:
                check(
                    login != "demo" and 3 <= len(login) <= 48 and len(pw) <= 128,
                    "credentials",
                )
                recent = [v for v in attempts.get(login, []) if v > time.time() - 60]
                check(len(recent) < 8, "wait")
                attempts[login] = recent + [time.time()]
            if op == "register":
                profile = workspace(**names)
                check(
                    not c.execute(
                        "select 1 from profiles where login=?", (login,)
                    ).fetchone(),
                    "taken",
                )
                c.execute(
                    "insert into profiles values(?,?,null,null,0,?)",
                    (login, ph.hash(pw), json.dumps(profile)),
                )
            u = c.execute("select * from profiles where login=?", (login,)).fetchone()
            if op == "login":
                check(password(u, pw), "credentials")
                if u["otp"]:
                    if not code:
                        return {"challenge": True}
                    factor(c, u, code)
            flows.route_cards(c, login, json.loads(u["data"]))
            ops.signin(c, request, response, login, op)
            attempts.pop(login, None)
            c.execute("delete from sessions where id=?", (token,))
            token = secrets.token_urlsafe(32)
            c.execute(
                "insert into sessions values(?,?,?,null)",
                (token, login, time.time() + 28800),
            )
            response.set_cookie(
                "yb", token, httponly=True, samesite="strict", max_age=28800
            )
            return {}
        u = session(c, token)
        login = u["login"]
        w = json.loads(u["data"])
        if op in ("setup", "enable", "disable", "password"):
            check(login != "demo" and password(u, pw), "credentials")
            if op == "setup":
                check(not u["otp"])
                key = pyotp.random_base32()
                c.execute("update sessions set pending=? where id=?", (key, token))
                uri = pyotp.TOTP(key).provisioning_uri(
                    name=login, issuer_name="Yulduz Bank"
                )
                buf = io.BytesIO()
                qrcode.make(uri, image_factory=qrcode.image.svg.SvgPathImage).save(buf)
                return dict(key=key, qr=base64.b64encode(buf.getvalue()).decode())
            result = {}
            if op == "enable":
                check(
                    not u["otp"]
                    and u["pending"]
                    and code.isascii()
                    and pyotp.TOTP(u["pending"]).verify(code),
                    "code",
                )
                backup = secrets.token_hex(8)
                c.execute(
                    "update profiles set otp=?,recovery=?,last_step=? where login=?",
                    (u["pending"], ph.hash(backup), int(time.time() / 30), login),
                )
                result["backup"] = backup
            else:
                if u["otp"]:
                    factor(c, u, code)
                if op == "disable":
                    c.execute(
                        "update profiles set otp=null,recovery=null,last_step=0 where login=?",
                        (login,),
                    )
                else:
                    new = str(d.get("new", ""))
                    check(8 <= len(new) <= 128, "length")
                    c.execute(
                        "update profiles set pw=? where login=?", (ph.hash(new), login)
                    )
            c.execute("delete from sessions where login=? and id<>?", (login, token))
            c.execute("update sessions set pending=null where id=?", (token,))
            ops.log(c, request, login, login, op.upper())
            return result
        result = {}
        try:
            if op == "transfer":
                ops.require(
                    not any(d.get(k) for k in ("night", "new", "foreign", "auditor"))
                )
                if d.get("dst") in ("profile", "number"):
                    result = flows.peer_transfer(c, request, login, w, d)
                else:
                    result = transfer(
                        w,
                        d["src"],
                        d["dst"],
                        float(d["amount"]),
                        fx=d.get("fx", "USD"),
                        note=str(d.get("note", ""))[:80],
                        limits=ops.rules(c),
                        ip=request.client.host,
                        location="Local network",
                    )
                ops.event(c, request, login, w, result)
                save_result = ops.customer_view(
                    json.loads(json.dumps({"events": [result]}))
                )["events"][0]
            elif op == "recipient":
                return flows.resolve(c, login, d)[3]
            elif op == "topup":
                flows.request_topup(c, request, login, w, d)
            elif op == "answer":
                flows.respond(c, request, login, w, d)
            elif op == "card":
                amount = float(d.get("amount", 0))
                check(amount == 0 and d["kind"] in ["debit", "credit", "multicurrency"])
                open_card(w, d["kind"], amount)
                flows.route_cards(c, login, w)
            elif op == "state":
                ops.require(not w["cards"][d["id"]].get("admin_lock"))
                change(w["cards"][d["id"]], d["action"])
                ops.push(
                    w,
                    d["id"]
                    + " · "
                    + {
                        "freeze": "Карта заморожена",
                        "unfreeze": "Карта разморожена",
                        "close": "Карта закрыта",
                    }[d["action"]],
                )
                w["audit"].insert(
                    0,
                    dict(
                        timestamp=datetime.now(timezone.utc).isoformat(),
                        operation=d["action"].upper(),
                        account_id=d["id"],
                        allowed=True,
                        actor_role="CUSTOMER",
                    ),
                )
            elif op == "read":
                for item in w.get("inbox", []):
                    item["read"] = True
                if w["events"]:
                    w["seen"] = w["events"][0]["transaction"]["transaction_id"]
            elif op == "report":
                e = next(
                    e
                    for e in w["events"]
                    if e["transaction"]["transaction_id"] == d["id"]
                )
                ops.require(not e.get("reported"), 409)
                e["reported"] = True
                flows.report(c, request, login, w, e)
                ops.log(
                    c,
                    request,
                    login,
                    login,
                    "REPORT",
                    "Клиент сообщил о подозрительной операции",
                    d["id"],
                    True,
                )
            elif op == "profile":
                w.update(profile_names(d))
                name = w["name"] + " " + w["surname"]
                for a in w["cards"].values():
                    a["owner_name"] = name
            else:
                raise HTTPException(404)
        except (ValueError, KeyError, TypeError, StopIteration, OverflowError) as exc:
            raise HTTPException(
                400,
                str(exc)
                if str(exc) in ("state", "amount", "currency", "card")
                else "invalid",
            )
        if op not in ("report", "transfer", "answer", "topup"):
            ops.log(
                c,
                request,
                login,
                login,
                op.upper(),
                str(d.get("id", "")) + " " + str(d.get("action", "")),
            )
        ops.save(c, login, w)
        return save_result if op == "transfer" else result


ops.install(app, conn, ph, password)


@app.get("/")
@app.get("/{page}")
def index(page: str = "dashboard"):
    if page == "admin":
        return FileResponse(UI / "staff.html")
    if page in ("presentation", "developer"):
        raise HTTPException(403)
    return FileResponse(UI / "index.html")
