import asyncio
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
from urllib.parse import urlparse
from functools import wraps

from flask import Flask, jsonify, request, session, Response

import payments
from db import DB
import pages

APP_SECRET = os.environ.get("APP_SECRET", "")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
DATABASE_URL = os.environ.get("DATABASE_URL", "")
PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "").rstrip("/")
ADMIN_EMAILS = {e.strip().lower() for e in os.environ.get("ADMIN_EMAILS", "").split(",") if e.strip()}

app = Flask(__name__)
app.secret_key = APP_SECRET or secrets.token_hex(32)

# Fail loudly in the logs (Vercel -> Logs) when a required environment variable is missing.
_REQUIRED_ENV = ("APP_SECRET", "ADMIN_PASSWORD", "DATABASE_URL", "PUBLIC_BASE_URL",
                 "CPM1_FIREBASE_API_KEY", "CPM2_FIREBASE_API_KEY", "CPM2_OG_API_KEY", "CPM2_KEY_ADD", "CPM2_IV_ADD")
MISSING_ENV = [k for k in _REQUIRED_ENV if not os.environ.get(k, "").strip()]
if MISSING_ENV:
    app.logger.warning("Missing environment variables: %s", ", ".join(MISSING_ENV))
elif len(APP_SECRET) < 32 or len(ADMIN_PASSWORD) < 10:
    app.logger.warning("APP_SECRET should be >=32 chars and ADMIN_PASSWORD >=10 chars")
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  SESSION_COOKIE_SECURE=PUBLIC_BASE_URL.startswith("https://"),
                  PERMANENT_SESSION_LIFETIME=14 * 86400, MAX_CONTENT_LENGTH=64 * 1024)

_db = None

# ---------------------------------------------------------------- small in-process caches
# A warm serverless instance / gunicorn worker keeps these between requests. Money-moving paths
# (checkout, price check before running a paid service) always read the database directly.
CATALOG_TTL = 15      # prices + coin packs shown in /api/me
ACCOUNT_TTL = 20      # CPM account snapshot (the slowest call: it talks to the game servers)
_catalog = {"t": 0.0, "prices": None, "packs": None, "disc": None}
_acct = {}            # uid -> (timestamp, payload)
ACCOUNT_STALE_OK = 600   # if the game servers fail, show a snapshot up to 10 min old instead of an error
ACCOUNT_MAX = 500
_catalog_lock = threading.Lock()


def catalog_invalidate():
    _catalog["t"] = 0.0


def account_invalidate(uid):
    _acct.pop(int(uid), None)


def catalog():
    now = time.time()
    if _catalog["prices"] is not None and now - _catalog["t"] <= CATALOG_TTL:
        return _catalog["prices"], _catalog["packs"]
    with _catalog_lock:  # one request refreshes, the others reuse it (no thundering herd)
        now = time.time()
        if _catalog["prices"] is not None and now - _catalog["t"] <= CATALOG_TTL:
            return _catalog["prices"], _catalog["packs"]
        try:
            _catalog["prices"] = all_prices()
            _catalog["packs"] = [{"id": r["id"], "price": int(r["price"]), "coins": int(r["coins"]), "money": int(r["money"])}
                                 for r in db().q("SELECT * FROM coin_packs WHERE active=1 ORDER BY sort")]
            _catalog["disc"] = get_discount()
            _catalog["t"] = now
        except Exception:
            if _catalog["prices"] is None:
                raise
            app.logger.warning("catalog refresh failed, serving the last good copy")
            _catalog["t"] = now - CATALOG_TTL + 5  # retry in ~5 s instead of hammering the DB
    return _catalog["prices"], _catalog["packs"]


def db():
    global _db
    if _db is None:
        if not DATABASE_URL:
            raise RuntimeError("DATABASE_URL тохируулаагүй байна")
        d = DB(DATABASE_URL)
        d.init()
        _db = d
    return _db


# ---------------------------------------------------------------- engine access
def make_nuker():
    from webnuker import WebNuker, make_fernet
    return WebNuker(db(), make_fernet(APP_SECRET))


def seal(obj):
    """Encrypt a small JSON value for storage inside an order (service inputs may contain passwords)."""
    from webnuker import make_fernet
    return make_fernet(APP_SECRET).encrypt(json.dumps(obj).encode()).decode()


def unseal(token):
    from webnuker import make_fernet
    return json.loads(make_fernet(APP_SECRET).decrypt(token.encode()).decode())


def call_engine(uid, method, *args):
    nk = make_nuker()

    async def run():
        try:
            return await getattr(nk, method)(uid, *args)
        finally:
            await nk.aclose()

    return asyncio.run(run())


def max_money():
    import cpm_engine
    return cpm_engine.MAX_MONEY


def max_coin():
    import cpm_engine
    return cpm_engine.MAX_COIN


# ---------------------------------------------------------------- services
# id, label, engine method, input fields
SERVICES = [
    ("clone_account", "Clone Account", "clone_account_from_source", [("source_email", "email", "Source account email"), ("source_password", "password", "Source account password")]),
    ("cars", "Unlock Cars", "unlock_cars_from_source", [("car_ids", "text", "Car ID (1-231, таслалаар; хоосон = бүгд)")]),
    ("w16", "W16 Engine", "unlock_w16", []),
    ("horns", "Horns", "unlock_horns", []),
    ("fuel", "Unlimited Fuel", "unlimited_fuel", []),
    ("damage", "Disable Damage", "disable_damage", []),
    ("smoke", "Smoke", "unlock_smoke", []),
    ("rank", "King Rank", "set_rank", []),
    ("cpm2_rank", "King Rank CPM2", "cpm2_king_rank", []),
    ("fix", "Fix Account", "fix_account", []),
    ("animations", "Unlock Animations", "unlock_animations", []),
    ("wheels", "Unlock Wheels", "unlock_wheels", []),
    ("houses", "Unlock Houses", "unlock_houses", []),
    ("levels", "Complete Levels", "complete_all_levels", []),
    ("ultimate", "Ultimate Unlock", "unlock_all_features", []),
    ("change_id", "Change ID", "change_player_id", [("id", "text", "Шинэ ID")]),
    ("money", "Add Money", "set_money", [("amount", "number", "Money хэмжээ")]),
    ("coin", "Add Coins (custom)", "set_coin", [("amount", "number", "Coin хэмжээ")]),
    ("change_email", "Change Email", "change_email",
     [("new_email", "email", "Шинэ имэйл"), ("password", "password", "Одоогийн нууц үг")]),
    ("change_pass", "Change Password", "change_password",
     [("new_password", "password", "Шинэ нууц үг"), ("password", "password", "Одоогийн нууц үг")]),
    ("all_clothes", "Unlock All Clothes", "unlock_all_clothes", []),
    ("plates", "Unlock Plates", "inject_plates", []),
    ("siren", "Unlock Siren", "unlock_siren", [("car_id", "text", "Car ID (хоосон = бүгд)")]),
    ("remove_bumper", "Remove Bumpers", "remove_bumpers",
     [("car_id", "text", "Car ID (хоосон = бүгд)"), ("side", "text", "both / front / rear (default: both)")]),
    ("transfer_vinyl", "Transfer Vinyl", "transfer_vinyl",
     [("source_email", "email", "Source account email"), ("source_password", "password", "Source account password"), ("car_id", "text", "Car ID (хоосон = бүгд)")]),
    ("rainbow_name", "Rainbow Name", "set_rainbow_name", [("name", "text", "Солонгон нэр (max 20)")]),
    ("rainbow_id", "Rainbow ID", "set_rainbow_id", [("id", "text", "Солонгон ID (max 20)")]),
]
SVC = {s[0]: s for s in SERVICES}
KEY_ONLY = {"coin"}  # custom coin amounts are only for key holders / admins; everyone else buys packs


def safe_eq(a, b):
    return hmac.compare_digest(str(a).encode("utf-8"), str(b).encode("utf-8"))


def jerr(msg, code=400, **extra):
    return jsonify(dict(error=msg, **extra)), code


def clean_params(sid, p, uid):
    p = p or {}
    try:
        if sid == "clone_account":
            email = str(p.get("source_email", "")).strip()
            password = str(p.get("source_password", ""))
            if not re.fullmatch(r"[^@\s]{1,64}@[^@\s]{1,120}\.[^@\s]{2,20}", email):
                raise ValueError("Source account имэйл буруу байна.")
            if not password or len(password) > 128:
                raise ValueError("Source account нууц үгээ оруулна уу.")
            td = make_nuker().get_token_data(uid)
            if td and td.get("email", "").lower() == email.lower():
                raise ValueError("Source болон одоогийн аккаунт ижил байна.")
            return (email, password)
        if sid == "cars":
            raw = str(p.get("car_ids", "")).strip()
            if not raw:
                return (None,)
            parts = [x.strip() for x in raw.split(",") if x.strip()]
            if not parts or len(parts) > 231 or any(not x.isdigit() for x in parts):
                raise ValueError("Car ID-г таслалаар бичнэ үү. Жишээ: 1,2,3")
            ids = sorted(set(int(x) for x in parts))
            if any(x < 1 or x > 231 for x in ids):
                raise ValueError("Car ID нь 1-231 хооронд байна.")
            return (ids,)
        if sid == "change_id":
            v = str(p.get("id", "")).strip()
            if not re.fullmatch(r"[A-Za-z0-9]{1,20}", v):
                raise ValueError("ID нь 1-20 үсэг/тооноос бүрдэнэ.")
            return (v,)
        if sid in ("money", "coin"):
            lim = max_money() if sid == "money" else max_coin()
            n = int(re.sub(r"[^\d]", "", str(p.get("amount", ""))) or "x")
            if n < 0 or n > lim:
                raise ValueError("0-ээс %s хүртэл тоо оруулна уу." % format(lim, ","))
            return (n,)
        if sid in ("change_email", "change_pass"):
            td = make_nuker().get_token_data(uid)
            cur = str(p.get("password", ""))
            if not td or not td.get("password") or not safe_eq(cur, td["password"]):
                raise ValueError("Одоогийн нууц үг буруу байна.")
            if sid == "change_email":
                v = str(p.get("new_email", "")).strip()
                if not re.fullmatch(r"[^@\s]{1,64}@[^@\s]{1,120}\.[^@\s]{2,20}", v):
                    raise ValueError("Имэйл буруу байна.")
                return (v,)
            v = str(p.get("new_password", ""))
            if len(v) < 6 or len(v) > 64:
                raise ValueError("Шинэ нууц үг 6-64 тэмдэгттэй байна.")
            return (v,)
        if sid == "siren":
            raw = str(p.get("car_id", "")).strip()
            if not raw:
                return (None,)
            if not raw.isdigit():
                raise ValueError("Car ID нь тоо байх ёстой.")
            return (int(raw),)
        if sid == "remove_bumper":
            raw = str(p.get("car_id", "")).strip()
            cid = None
            if raw:
                if not raw.isdigit():
                    raise ValueError("Car ID нь тоо байх ёстой.")
                cid = int(raw)
            side = str(p.get("side", "both")).strip().lower() or "both"
            if side not in ("both", "front", "rear"):
                raise ValueError("side нь both, front эсвэл rear байна.")
            return (cid, side)
        if sid == "transfer_vinyl":
            email = str(p.get("source_email", "")).strip()
            password = str(p.get("source_password", ""))
            if not re.fullmatch(r"[^@\s]{1,64}@[^@\s]{1,120}\.[^@\s]{2,20}", email):
                raise ValueError("Source account имэйл буруу байна.")
            if not password or len(password) > 128:
                raise ValueError("Source account нууц үгээ оруулна уу.")
            raw = str(p.get("car_id", "")).strip()
            cid = None
            if raw:
                if not raw.isdigit():
                    raise ValueError("Car ID нь тоо байх ёстой.")
                cid = int(raw)
            return (email, password, cid)
        if sid == "rainbow_name":
            v = str(p.get("name", "")).strip()
            if not v or len(v) > 20:
                raise ValueError("Нэр 1-20 тэмдэгттэй байна.")
            return (v,)
        if sid == "rainbow_id":
            v = str(p.get("id", "")).strip()
            if not v or len(v) > 20:
                raise ValueError("ID 1-20 тэмдэгттэй байна.")
            return (v,)
    except ValueError as e:
        raise ValueError(str(e) if str(e) and not str(e).startswith("invalid literal") else "Утга буруу байна.")
    return ()


DEFAULT_PRICES = {"cpm2_rank": 2500, "all_clothes": 2500, "plates": 1500, "siren": 2000, "remove_bumper": 1500, "transfer_vinyl": 3000, "rainbow_name": 1500, "rainbow_id": 1500}  # used until the admin sets a price (otherwise a new service would be free)


def price_of(sid):
    r = db().q1("SELECT price FROM service_prices WHERE service=%s", (sid,))
    return int(r["price"]) if r else DEFAULT_PRICES.get(sid, 0)


def all_prices():
    out = dict(DEFAULT_PRICES)
    out.update({r["service"]: int(r["price"]) for r in db().q("SELECT service,price FROM service_prices")})
    return out


_disc_ready = False


def ensure_disc_table():
    """Own table: the existing `settings` table in production has a different layout."""
    global _disc_ready
    if not _disc_ready:
        db().x("CREATE TABLE IF NOT EXISTS store_discount(k TEXT PRIMARY KEY, v TEXT NOT NULL)")
        _disc_ready = True


def get_discount():
    """Active store-wide discount or None. Always read from the DB (used by money-moving paths)."""
    try:
        ensure_disc_table()
        m = {r["k"]: r["v"] for r in db().q("SELECT k,v FROM store_discount WHERE k IN ('disc_pct','disc_until','disc_label')")}
        pct, until = int(m.get("disc_pct") or 0), int(m.get("disc_until") or 0)
    except Exception:
        return None
    if pct <= 0 or pct > 90 or (until and until <= time.time()):
        return None
    return {"pct": pct, "until": until, "label": (m.get("disc_label") or "")[:40]}


_contact_cache = {"t": 0.0, "v": {}}
SOCIAL_HOSTS = {"facebook": ("facebook.com", "fb.com", "fb.me", "m.me"), "instagram": ("instagram.com",)}
SOCIAL_BASE = {"facebook": "https://www.facebook.com/", "instagram": "https://www.instagram.com/"}


def clean_social(kind, raw):
    """Admin input -> safe https URL on the right network. Accepts a link, 'www.facebook.com/x' or a bare handle."""
    raw = (raw or "").strip()[:200]
    if not raw:
        return ""
    if not re.match(r"^https?://", raw, re.I):
        if re.match(r"^(www\.|m\.)?(facebook|fb|instagram)\.(com|me)/", raw, re.I):
            raw = "https://" + raw
        else:
            handle = raw.lstrip("@").strip("/")
            if not re.fullmatch(r"[A-Za-z0-9._-]{1,60}", handle):
                raise ValueError(kind)
            return SOCIAL_BASE[kind] + handle
    u = urlparse(raw)
    host = (u.hostname or "").lower()
    if u.username or u.password or not any(host == h or host.endswith("." + h) for h in SOCIAL_HOSTS[kind]):
        raise ValueError(kind)
    return "https://" + host + (u.path or "") + ("?" + u.query if u.query else "")


def get_contact():
    """{'facebook': url, 'instagram': url} edited in the admin panel (cached 30 s per instance)."""
    if time.time() - _contact_cache["t"] < 30:
        return _contact_cache["v"]
    try:
        ensure_disc_table()
        rows = db().q("SELECT k,v FROM store_discount WHERE k IN ('contact_facebook','contact_instagram')")
        v = {r["k"][8:]: r["v"] for r in rows if r["v"]}
    except Exception:
        return _contact_cache["v"]
    _contact_cache.update(t=time.time(), v=v)
    return v


def get_notice():
    """Site-wide announcement (set from admin panel or bot /broadcast)."""
    try:
        ensure_disc_table()
        r = db().q1("SELECT v FROM store_discount WHERE k='notice_text'")
        return (r["v"] if r else "") or ""
    except Exception:
        return ""


def sale(price, d):
    """Price after discount d; never below 100 MNT (or the original price if that is already lower)."""
    price = int(price)
    if not d or price <= 0:
        return price
    # Round the discounted price to a "round" amount (default: nearest 50 MNT). Odd amounts such as 1,575 / 2,275 / 875
    # were reversed by the bank after payment ("Үйлдэл шаардсан"), while 1,500 / 2,250 / 5,000 went through.
    try:
        step = max(1, int(os.environ.get("PRICE_ROUND_STEP", "50")))
    except ValueError:
        step = 50
    raw = price * (100 - d["pct"]) / 100.0
    out = int(raw // step * step + (step if raw % step >= step / 2.0 else 0))
    return max(min(price, 100), out)


def credits_of(uid):
    return {r["service"]: int(r["n"]) for r in db().q("SELECT service,n FROM credits WHERE uid=%s AND n>0", (uid,))}


def credit_take(uid, sid):
    return db().x("UPDATE credits SET n=n-1 WHERE uid=%s AND service=%s AND n>0", (uid, sid)) == 1


CREDIT_SQL = ("INSERT INTO credits(uid,service,n) VALUES(%s,%s,1) "
              "ON CONFLICT(uid,service) DO UPDATE SET n=credits.n+1")


def credit_add(uid, sid):
    db().x(CREDIT_SQL, (uid, sid))


# ---------------------------------------------------------------- users / sessions
def uid_from_firebase(fuid):
    return int(hashlib.sha256(fuid.encode()).hexdigest()[:14], 16)


def session_ok(u):
    """False when the admin revoked this user's sessions after this browser logged in."""
    iat = int((session.get("iats") or {}).get(str(u["uid"]), 0))
    return iat >= int(u.get("sess_after") or 0)


def cur_user():
    uid = session.get("uid")
    if not uid:
        return None
    u = db().q1("SELECT * FROM users WHERE uid=%s", (uid,))
    if not u or u["banned"] or not session_ok(u):
        session.clear()
        return None
    return u


def is_free(u):
    if u["free"]:
        fu = u.get("free_until")  # time-limited key: free only until then
        if not fu or int(fu) > time.time():
            return True
    return (u.get("email") or "").lower() in ADMIN_EMAILS


def login_required(fn):
    @wraps(fn)
    def w(*a, **k):
        u = cur_user()
        if not u:
            return jerr("Нэвтэрнэ үү.", 401)
        return fn(u, *a, **k)
    return w


def admin_required(fn):
    @wraps(fn)
    def w(*a, **k):
        if not session.get("admin"):
            return jerr("Админ эрх шаардлагатай.", 401)
        return fn(*a, **k)
    return w


def client_ip():
    xff = request.headers.get("x-forwarded-for", "")
    return (xff.split(",")[0].strip() or request.remote_addr or "?")[:64]


def too_many_attempts(kind):
    ip = kind + ":" + client_ip()
    n = db().q1("SELECT COUNT(*) AS n FROM attempts WHERE ip=%s AND ts>%s", (ip, int(time.time()) - 600))
    return int(n["n"]) >= 8


def record_attempt(kind):
    db().x("INSERT INTO attempts(ip,ts) VALUES(%s,%s)", (kind + ":" + client_ip(), int(time.time())))
    if secrets.randbelow(50) == 0:  # keep the table (and the rate-limit query) small
        db().x("DELETE FROM attempts WHERE ts<%s", (int(time.time()) - 3600,))


@app.before_request
def csrf_guard():
    if request.method == "POST" and request.path != "/webhooks/wire":
        if request.headers.get("X-Requested-With") != "fetch" or not request.is_json:
            return jerr("Хүсэлт буруу байна.", 403)


@app.after_request
def secure_headers(r):
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["X-Frame-Options"] = "DENY"
    r.headers["Referrer-Policy"] = "same-origin"
    r.headers.setdefault("Cache-Control", "no-store")  # API + auth responses; pages/assets set their own
    r.headers["Content-Security-Policy"] = ("default-src 'self'; style-src 'self' 'unsafe-inline'; "
                                            "script-src 'self'; img-src 'self' data: https:; "
                                            "frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
    return r


@app.errorhandler(Exception)
def on_error(e):
    from werkzeug.exceptions import HTTPException
    if isinstance(e, HTTPException):
        return jerr(e.description, e.code)
    app.logger.exception("unhandled")
    return jerr("Серверийн алдаа гарлаа. Дахин оролдоно уу.", 500)


# ---------------------------------------------------------------- pages
def _page(html, etag, cdn=False):
    """HTML shell: always revalidated (so deploys show up at once) but answered with a tiny 304."""
    r = Response(html, mimetype="text/html")
    r.set_etag(etag)
    r.headers["Cache-Control"] = "no-cache"
    if cdn:  # static shell, no user data: safe for the CDN; Vercel purges it on every deploy
        r.headers["Vercel-CDN-Cache-Control"] = "public, s-maxage=300, stale-while-revalidate=86400"
    return r.make_conditional(request)


@app.get("/")
def index():
    return _page(pages.INDEX_HTML, pages.INDEX_ETAG, cdn=True)


@app.get("/admin")
def admin_page():
    r = _page(pages.ADMIN_HTML, pages.ADMIN_ETAG)
    r.headers["X-Robots-Tag"] = "noindex"
    return r


@app.get("/assets/<name>")
def asset(name):
    """Content-hashed CSS/JS: the URL changes whenever the file does, so it can be cached forever."""
    a = pages.ASSETS.get(name)
    if not a:
        return jerr("Not found", 404)
    use_gz = "gzip" in request.headers.get("Accept-Encoding", "")
    r = Response(a["gz"] if use_gz else a["raw"], mimetype=a["mime"].split(";")[0])
    r.headers["Content-Type"] = a["mime"]
    if use_gz:
        r.headers["Content-Encoding"] = "gzip"
    r.headers["Vary"] = "Accept-Encoding"
    r.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return r


@app.get("/healthz")
def healthz():
    return jsonify(ok=True)


# ---------------------------------------------------------------- auth
@app.post("/api/login")
def api_login():
    if too_many_attempts("login"):
        return jerr("Хэт олон оролдлого. 10 минутын дараа дахин оролдоно уу.", 429)
    d = request.get_json(silent=True) or {}
    email = str(d.get("email", "")).strip()
    password = str(d.get("password", ""))
    if not email or not password or len(email) > 200 or len(password) > 200:
        return jerr("Имэйл болон нууц үгээ оруулна уу.")
    nk = make_nuker()
    try:
        res = asyncio.run(nk.account_login(email, password))
    finally:
        # Vercel reuses Python workers; close aiohttp resources before the event loop exits.
        try:
            asyncio.run(nk.aclose())
        except Exception:
            app.logger.warning("aiohttp cleanup after account login failed", exc_info=True)
    if not res or not res.get("ok"):
        record_attempt("login")
        msg = (res or {}).get("message", "")
        if "NETWORK" in msg:
            return jerr("CPM сервертэй холбогдож чадсангүй. Дахин оролдоно уу.", 502)
        return jerr("Имэйл эсвэл нууц үг буруу байна.", 401)
    fuid = res.get("firebase_uid", "")
    if not fuid:
        return jerr("Нэвтрэлт амжилтгүй.", 502)
    uid = uid_from_firebase(fuid)
    existing = db().q1("SELECT banned FROM users WHERE uid=%s", (uid,))
    if existing and existing["banned"]:
        return jerr("Энэ аккаунт хаагдсан байна.", 403)
    nk.save_token(uid, res["auth"], email, password, res.get("refresh_token", ""), fuid)
    now = int(time.time())
    db().x("INSERT INTO users(uid,email,firebase_uid,created_at,last_login) VALUES(%s,%s,%s,%s,%s) "
           "ON CONFLICT(uid) DO UPDATE SET email=excluded.email,last_login=excluded.last_login",
           (uid, email, fuid, now, now))
    linked = [x for x in (session.get("linked") or []) if str(x) != str(uid)]
    iats = dict(session.get("iats") or {})
    iats[str(uid)] = now
    session.clear()
    session["uid"] = uid
    session["linked"] = ([uid] + linked)[:5]
    session["iats"] = {k: v for k, v in iats.items() if k in {str(x) for x in session["linked"]}}
    session.permanent = True
    db().audit(uid, "login", email)
    return jsonify(ok=True)


def forget_account(uid):
    """Full logout of one account: the saved CPM token + encrypted password are deleted and every other
    browser/bot session of this user is invalidated. Never raises: logging out must always work."""
    try:
        db().x("DELETE FROM cpm_tokens WHERE uid=%s", (int(uid),))
        db().x("UPDATE users SET sess_after=%s WHERE uid=%s", (int(time.time()) + 1, int(uid)))
        account_invalidate(uid)
        db().audit(int(uid), "logout", "token removed")
    except Exception:
        app.logger.exception("logout cleanup failed for %s", uid)


@app.post("/api/logout")
def api_logout():
    """Logs the current account out for good. {"all": true} logs out every account of this browser.
    If another account is still logged in, the browser switches to it instead of showing the login form."""
    d = request.get_json(silent=True) or {}
    linked = [str(x) for x in (session.get("linked") or [])]
    cur = str(session.get("uid") or "")
    targets = linked if d.get("all") else ([cur] if cur else [])
    for t in targets:
        if t.isdigit():
            forget_account(t)
    remaining = [x for x in linked if x not in targets and x.isdigit()]
    if remaining:
        iats = session.get("iats") or {}
        session["uid"] = int(remaining[0])
        session["linked"] = remaining
        session["iats"] = {k: v for k, v in iats.items() if k in remaining}
    else:
        session.clear()
    return jsonify(ok=True, remaining=len(remaining))


def linked_accounts():
    """Accounts this browser session has logged into with a password (max 5)."""
    out = []
    for x in session.get("linked") or []:
        r = db().q1("SELECT uid,email,name,banned,sess_after FROM users WHERE uid=%s", (x,))
        if r and not r["banned"] and session_ok(r):
            out.append(r)
    return out


@app.get("/api/accounts")
@login_required
def api_accounts(u):
    cur = str(u["uid"])
    return jsonify(accounts=[{"uid": str(r["uid"]), "email": r["email"], "name": r.get("name") or "",
                              "current": str(r["uid"]) == cur} for r in linked_accounts()])


@app.post("/api/switch")
@login_required
def api_switch(u):
    target = str((request.get_json(silent=True) or {}).get("uid", ""))
    for r in linked_accounts():
        if str(r["uid"]) == target:
            session["uid"] = r["uid"]
            session.permanent = True
            return jsonify(ok=True)
    return jerr("Энэ аккаунт нэвтэрсэн жагсаалтад алга. Дахин нэвтэрнэ үү.", 404)


@app.get("/api/me")
def api_me():
    u = cur_user()
    if not u:
        return jsonify(logged_in=False)
    prices, packs = catalog()
    disc = None if is_free(u) else _catalog.get("disc")
    packs = [dict(p, price=sale(p["price"], disc), old_price=p["price"] if sale(p["price"], disc) != p["price"] else None)
             for p in packs]
    free = is_free(u)
    services = []
    for sid, label, _m, fields in SERVICES:
        if sid in KEY_ONLY and not free:
            continue
        base = 0 if free else prices.get(sid, 0)
        services.append({"id": sid, "label": label, "price": sale(base, disc), "old_price": base if sale(base, disc) != base else None,
                         "fields": [{"name": n, "type": t, "label": l} for n, t, l in fields]})
    po = db().q1("SELECT id FROM orders WHERE uid=%s AND status IN ('pending','paid') AND created_at>%s "
                 "ORDER BY created_at DESC LIMIT 1", (u["uid"], int(time.time()) - 6 * 3600))
    return jsonify(logged_in=True, inline_pay=os.environ.get("WIRE_INLINE", "") == "1",
                   email=u["email"], name=u["name"], free=free,
                   services=services, packs=packs, credits=credits_of(u["uid"]), discount=disc,
                   notice=get_notice(),
                   free_until=(int(u["free_until"]) if free and u.get("free_until") else None),
                   pending_order=po["id"] if po else None)


@app.get("/api/account")
@login_required
def api_account(u):
    uid = int(u["uid"])
    hit = _acct.get(uid)
    if hit and not request.args.get("fresh") and time.time() - hit[0] < ACCOUNT_TTL:
        return jsonify(hit[1])
    stale = hit[1] if hit and time.time() - hit[0] < ACCOUNT_STALE_OK else None
    try:
        info = call_engine(uid, "get_account_info")
    except Exception:
        app.logger.exception("account info")
        if stale:
            return jsonify(dict(stale, stale=True))
        return jerr("Аккаунтын мэдээлэл авч чадсангүй.", 502)
    if not info or not info.get("ok"):
        return jerr("Аккаунтын мэдээлэл авч чадсангүй. Дахин нэвтэрнэ үү.", 502)
    name = str(info.get("name", ""))[:60]
    if name != (u.get("name") or ""):  # only write when it actually changed
        db().x("UPDATE users SET name=%s WHERE uid=%s", (name, uid))
    out = dict(ok=True, name=info.get("name"), money=info.get("money", 0), coin=info.get("coin", 0),
               local_id=info.get("localID"), cars=info.get("cars", 0), email=info.get("email"))
    if len(_acct) >= ACCOUNT_MAX:  # evict the oldest quarter, keep the rest warm
        for k, _ in sorted(_acct.items(), key=lambda kv: kv[1][0])[:ACCOUNT_MAX // 4]:
            _acct.pop(k, None)
    _acct[uid] = (time.time(), out)
    return jsonify(out)


@app.post("/api/redeem")
@login_required
def api_redeem(u):
    key = str((request.get_json(silent=True) or {}).get("key", "")).strip().upper()
    if not re.fullmatch(r"[A-Z0-9@_\-]{4,60}", key):
        return jerr("Key буруу байна.")
    if too_many_attempts("key"):
        return jerr("Хэт олон оролдлого. Түр хүлээнэ үү.", 429)
    res = redeem_key(u["uid"], key)
    if res != "ok":
        record_attempt("key")
        return jerr("Key буруу байна." if res == "missing" else "Энэ key-ийн account-ын хязгаарт хүрсэн байна.")
    db().audit(u["uid"], "key", key)
    return jsonify(ok=True)


def redeem_key(uid, key):
    """One key may be activated on several accounts (access_keys.max_uses, 0 = unlimited).
    Row-locked so two accounts racing for the last slot cannot both get it."""
    with db().tx() as t:
        rows = t.execute("SELECT access_key,max_uses,hours FROM access_keys WHERE access_key=%s"
                         + ("" if t.is_sqlite else " FOR UPDATE"), (key,))[0]
        if not rows:
            return "missing"
        mx = rows[0]["max_uses"]
        mx = 1 if mx is None else int(mx)
        fresh = False
        if not t.execute("SELECT 1 FROM key_uses WHERE access_key=%s AND uid=%s", (key, uid))[0]:
            used = int(t.execute("SELECT COUNT(*) AS n FROM key_uses WHERE access_key=%s", (key,))[0][0]["n"])
            if mx != 0 and used >= mx:
                return "full"
            now = int(time.time())
            t.execute("INSERT INTO key_uses(access_key,uid,ts) VALUES(%s,%s,%s)", (key, uid, now))
            fresh = True
            t.execute("UPDATE access_keys SET used_by=COALESCE(used_by,%s),used_at=COALESCE(used_at,%s) WHERE access_key=%s",
                      (uid, now, key))
        hrs = int(rows[0].get("hours") or 0)
        cur = t.execute("SELECT free,free_until FROM users WHERE uid=%s", (uid,))[0]
        if hrs <= 0:
            t.execute("UPDATE users SET free=1,free_until=NULL WHERE uid=%s", (uid,))
        elif fresh and not (cur and cur[0]["free"] and not cur[0]["free_until"]):  # a permanent key is never shortened
            base = max(int(time.time()), int((cur[0]["free_until"] if cur else 0) or 0))
            t.execute("UPDATE users SET free=1,free_until=%s WHERE uid=%s", (base + hrs * 3600, uid))
    return "ok"


# ---------------------------------------------------------------- services
@app.post("/api/service/run")
@login_required
def api_service_run(u):
    d = request.get_json(silent=True) or {}
    sid = str(d.get("service", ""))
    if sid not in SVC:
        return jerr("Үйлчилгээ олдсонгүй.", 404)
    uid = u["uid"]
    free = is_free(u)
    if sid in KEY_ONLY and not free:
        return jerr("Coin-г багцаар авна уу.", 403)
    try:
        args = clean_params(sid, d.get("params"), uid)
    except ValueError as e:
        return jerr(str(e))
    price = 0 if free else sale(price_of(sid), get_discount())
    consumed = False
    if price > 0:
        if not credit_take(uid, sid):
            return jerr("Төлбөр шаардлагатай.", 402, need_payment=True, price=price)
        consumed = True
    try:
        res = call_engine(uid, SVC[sid][2], *args)
    except Exception as e:
        app.logger.exception("service failed")
        res = {"ok": False, "message": "Алдаа: %s" % str(e)[:120]}
    account_invalidate(uid)
    ok = bool(res and res.get("ok"))
    if consumed and not ok:
        credit_add(uid, sid)  # automatic refund of the paid use
    if ok and sid == "change_email":
        db().x("UPDATE users SET email=%s WHERE uid=%s", (args[0], uid))
    db().audit(uid, "service:" + sid, "ok" if ok else (res or {}).get("message", "fail"))
    msg = str((res or {}).get("message", ""))[:600]
    return jsonify(ok=ok, message=msg, refunded=bool(consumed and not ok), credits=credits_of(uid))


# ---------------------------------------------------------------- orders
def get_order(oid):
    return db().q1("SELECT * FROM orders WHERE id=%s", (oid,))


def back_url(oid):
    base = PUBLIC_BASE_URL or request.host_url.rstrip("/")
    return "%s/?order=%s" % (base, oid)


def pay_of(oid):
    o = get_order(oid)
    try:
        d = json.loads(o["pay_data"]) if o and o.get("pay_data") else None
        # Only show the in-site QR sheet when Wire really returned a QR / bank links; otherwise redirect to o["url"].
        return d if d and (d.get("qr_image") or d.get("qr_text") or d.get("urls")) else None
    except ValueError:
        return None


def new_checkout(u, kind, item, amount, payload, label, match=None):
    uid = u["uid"]
    for o in db().q("SELECT * FROM orders WHERE uid=%s AND kind=%s AND item=%s AND amount=%s AND status='pending' "
                    "AND created_at>%s ORDER BY created_at DESC",
                    (uid, kind, item, amount, int(time.time()) - 600)):
        same = o["payload"] == json.dumps(payload, sort_keys=True)
        if not same and match:
            try:
                same = json.loads(o["payload"] or "{}").get(match) == payload.get(match)
            except ValueError:
                same = False
        if (o["url"] or o.get("pay_data")) and same:
            return o["id"], o["url"]
    oid = secrets.token_urlsafe(12)
    db().x("INSERT INTO orders(id,uid,kind,item,amount,status,payload,created_at) VALUES(%s,%s,%s,%s,%s,'pending',%s,%s)",
           (oid, uid, kind, item, amount, json.dumps(payload, sort_keys=True), int(time.time())))
    try:
        pi_id, url, pay = payments.create_payment(
            oid, amount, "ARHAT CPM %s" % label, back_url(oid),
            {"uid": str(uid), "kind": kind, "item": item}
        )
    except Exception as e:
        db().x("UPDATE orders SET status='error',error=%s WHERE id=%s", (str(e)[:300], oid))
        raise
    db().x("UPDATE orders SET pi_id=%s,url=%s,pay_data=%s WHERE id=%s",
           (pi_id, url, json.dumps(pay) if pay else None, oid))
    return oid, url


def coin_room(u):
    """(current coin, free room up to the account cap) or (None, None) when the game servers can't be reached."""
    uid = int(u["uid"])
    hit = _acct.get(uid)
    try:
        if hit and time.time() - hit[0] < ACCOUNT_TTL:
            cur = int(hit[1].get("coin", 0))
        else:
            info = call_engine(uid, "get_account_info")
            if not info or not info.get("ok"):
                return None, None
            cur = int(info.get("coin", 0))
    except Exception:
        app.logger.warning("coin_room lookup failed", exc_info=True)
        return None, None
    return cur, max(0, max_coin() - cur)


@app.post("/api/coin/buy")
@login_required
def api_coin_buy(u):
    pid = str((request.get_json(silent=True) or {}).get("pack", ""))
    p = db().q1("SELECT * FROM coin_packs WHERE id=%s AND active=1", (pid,))
    if not p:
        return jerr("Багц олдсонгүй.", 404)
    payload = {"coins": int(p["coins"]), "money": int(p["money"])}
    cur, room = coin_room(u)  # never take money for coins that cannot fit into the account
    if room is not None and payload["coins"] > 0:
        cap = format(max_coin(), ",")
        if room <= 0:
            return jerr("Таны аккаунт дээр coin дүүрсэн байна (%s). Coin нэмэх боломжгүй тул худалдан авалт хийгдэхгүй." % cap,
                        409, cap=True, room=0, coin=cur)
        if payload["coins"] > room and not (request.get_json(silent=True) or {}).get("confirm"):
            return jerr("Таны аккаунтад зөвхөн %s coin багтана (одоо %s / %s). Багцын илүү хэсэг алдагдана. Үргэлжлүүлэх үү?"
                        % (format(room, ","), format(cur, ","), cap), 409, cap=True, room=room, coin=cur)
    if is_free(u):
        # Key/admin users can claim active coin packs repeatedly without Wire payment.
        try:
            oid = secrets.token_urlsafe(12)
            now = int(time.time())
            db().x(
                "INSERT INTO orders(id,uid,kind,item,amount,status,payload,created_at,paid_at) "
                "VALUES(%s,%s,'coin',%s,0,'paid',%s,%s,%s)",
                (oid, u["uid"], pid, json.dumps(payload, sort_keys=True), now, now)
            )
            fulfil(get_order(oid))
            done = get_order(oid)
            if not done or done["status"] != "done":
                return jerr((done or {}).get("error") or "Coin нэмэхэд алдаа гарлаа. Админд мэдэгдэнэ үү.", 502,
                            order=oid)
            result = json.loads(done["payload"] or "{}")
            account_invalidate(u["uid"])
            return jsonify(ok=True, free=True, order=oid,
                           coin_before=result.get("coin_before"), coin_after=result.get("coin_after"),
                           money_before=result.get("money_before"), money_after=result.get("money_after"))
        except Exception:
            app.logger.exception("free key coin pack")
            return jerr("Үнэгүй coin багц олгоход алдаа гарлаа. Дахин оролдоно уу.", 502)
    try:
        oid, url = new_checkout(u, "coin", pid, sale(p["price"], get_discount()), payload, "coin %s" % p["coins"])
    except Exception:
        app.logger.exception("checkout")
        return jerr("Төлбөрийн хуудас үүсгэж чадсангүй. Түр хүлээгээд дахин оролдоно уу.", 502)
    return jsonify(ok=True, order=oid, url=url, qpay=pay_of(oid))


@app.post("/api/service/buy")
@login_required
def api_service_buy(u):
    sid = str((request.get_json(silent=True) or {}).get("service", ""))
    if sid not in SVC or sid in KEY_ONLY:
        return jerr("Үйлчилгээ олдсонгүй.", 404)
    price = sale(price_of(sid), get_discount())
    if is_free(u) or price <= 0:
        return jerr("Энэ үйлчилгээ төлбөргүй.")
    payload, match = {}, None
    params = (request.get_json(silent=True) or {}).get("params")
    if params is not None:  # new flow: validate now, run automatically right after the payment is confirmed
        try:
            args = clean_params(sid, params, u["uid"])
        except ValueError as e:
            return jerr(str(e))
        h = hashlib.sha256(json.dumps(list(args), sort_keys=True, default=str).encode()).hexdigest()[:24]
        payload, match = {"run": seal({"args": list(args)}), "run_h": h}, "run_h"
    try:
        oid, url = new_checkout(u, "service", sid, price, payload, SVC[sid][1], match=match)
    except Exception:
        app.logger.exception("checkout")
        return jerr("Төлбөрийн хуудас үүсгэж чадсангүй. Түр хүлээгээд дахин оролдоно уу.", 502)
    return jsonify(ok=True, order=oid, url=url, qpay=pay_of(oid))


def apply_pack(o, payload):
    """Coin + money together with ONE CPM load and ONE CPM save (was 3 loads + 2 saves).
    Targets are stored in the order first, so a retry sets the same absolute values (idempotent)."""
    if payload.get("coin_done") and (not int(payload.get("money", 0)) or payload.get("money_done")):
        return payload
    nk = make_nuker()
    uid = o["uid"]

    async def run():
        if "coin_after" not in payload:
            if not await nk.load(uid, force=True):
                raise RuntimeError("Аккаунтын мэдээлэл авч чадсангүй. Дахин нэвтэрч ороод 'Дахин оролдох' дарна уу.")
            rec = nk.get_record(uid)
            if not rec or rec.get("Name") is None:
                raise RuntimeError("Аккаунтын мэдээлэл авч чадсангүй. Дахин нэвтэрч ороод 'Дахин оролдох' дарна уу.")
            cur, curm = int(rec.get("coin", 0)), int(rec.get("money", 0))
            payload.update(coin_before=cur, coin_after=min(cur + int(payload.get("coins", 0)), max_coin()))
            if int(payload.get("money", 0)):
                payload.update(money_before=curm, money_after=min(curm + int(payload["money"]), max_money()))
            db().x("UPDATE orders SET payload=%s WHERE id=%s", (json.dumps(payload, sort_keys=True), o["id"]))
        mods = {"coin": int(payload["coin_after"])}
        if "money_after" in payload:
            mods["money"] = int(payload["money_after"])
        return await nk._modify(uid, mods)

    try:
        r = asyncio.run(run())
    finally:
        # ClientSession/TCPConnector must be closed while its event loop is still alive.
        try:
            asyncio.run(nk.aclose())
        except Exception:
            app.logger.warning("aiohttp cleanup after coin fulfil failed", exc_info=True)
    if not (r and r.get("ok")):
        raise RuntimeError("Coin нэмж чадсангүй: %s" % (r or {}).get("message", "Unknown"))
    payload.update(coin_done=True, money_done=True)
    db().x("UPDATE orders SET payload=%s WHERE id=%s", (json.dumps(payload, sort_keys=True), o["id"]))
    return payload


def take_lease(oid):
    now = int(time.time())
    return db().x("UPDATE orders SET lease=%s WHERE id=%s AND status='paid' AND (lease IS NULL OR lease<%s)",
                  (now + 90, oid, now)) == 1


def run_paid_service(o, payload):
    """Runs the service the customer already filled in, exactly once, as soon as the payment is confirmed.
    If it cannot run, the paid use is kept as a credit so nothing is lost."""
    uid, sid = o["uid"], o["item"]
    if payload.get("started"):
        # an earlier attempt died mid-call: never repeat a game change blindly, keep the paid use instead
        credit_add(uid, sid)
        payload.update(run="", ran=True, ok=False, message="Үр дүн тодорхойгүй байна. Төлсөн эрх нэмэгдлээ, аккаунтаа шалгаад шаардлагатай бол дахин ажиллуулна уу.")
    else:
        args = unseal(payload["run"])["args"]
        payload["started"] = True
        db().x("UPDATE orders SET payload=%s WHERE id=%s", (json.dumps(payload, sort_keys=True), o["id"]))
        try:
            res = call_engine(uid, SVC[sid][2], *args)
        except Exception as e:
            app.logger.exception("paid service failed")
            res = {"ok": False, "message": "Алдаа: %s" % str(e)[:120]}
        account_invalidate(uid)
        ok = bool(res and res.get("ok"))
        msg = str((res or {}).get("message", ""))[:300]
        if ok and sid == "change_email":
            db().x("UPDATE users SET email=%s WHERE uid=%s", (args[0], uid))
        if not ok:
            credit_add(uid, sid)  # paid but not applied -> the customer keeps the use
        db().audit(uid, "service:" + sid, "paid-auto " + ("ok" if ok else msg or "fail"))
        payload.update(run="", ran=True, ok=ok, message=msg)
    db().x("UPDATE orders SET payload=%s,status='done',lease=NULL,error=NULL WHERE id=%s AND status='paid'",
           (json.dumps(payload, sort_keys=True), o["id"]))


def fulfil(o):
    """Idempotent: safe to call repeatedly; only one caller holds the lease."""
    if not take_lease(o["id"]):
        return
    account_invalidate(o["uid"])
    try:
        payload = json.loads(o["payload"] or "{}")
        if o["kind"] == "service" and payload.get("run"):
            run_paid_service(o, payload)
            return
        if o["kind"] == "service":
            with db().tx() as t:
                t.execute(CREDIT_SQL, (o["uid"], o["item"]))
                _, n = t.execute("UPDATE orders SET status='done',lease=NULL,error=NULL WHERE id=%s AND status='paid'",
                                 (o["id"],))
                if n != 1:
                    raise RuntimeError("order state changed")
            return
        if o["kind"] == "coin":
            # Apply coin/money pack once after a verified payment or a free-key order.
            payload = apply_pack(o, payload)
            db().x("UPDATE orders SET status='done',lease=NULL,error=NULL WHERE id=%s AND status='paid'", (o["id"],))
            db().audit(o["uid"], "coin", "%s coin" % payload.get("coins"))
            return
        raise RuntimeError("unknown order kind")
    except Exception as e:
        app.logger.exception("fulfil failed")
        db().x("UPDATE orders SET error=%s,lease=NULL WHERE id=%s", (str(e)[:300], o["id"]))


def settle(oid):
    o = get_order(oid)
    if not o:
        return None
    if o["status"] == "pending" and o["pi_id"]:
        if time.time() - o["created_at"] > 6 * 3600:
            db().x("UPDATE orders SET status='expired' WHERE id=%s AND status='pending'", (oid,))
            return get_order(oid)
        try:
            paid = payments.check_paid(o["pi_id"], o["amount"])
        except payments.Mismatch as e:
            db().x("UPDATE orders SET status='mismatch',error=%s WHERE id=%s AND status='pending'", (str(e)[:200], oid))
            db().audit(o["uid"], "mismatch", oid)
            return get_order(oid)
        except Exception as e:
            app.logger.exception("wire check")
            db().x("UPDATE orders SET error=%s WHERE id=%s AND status='pending'", (("check: " + str(e))[:200], oid))
            return o
        if paid:
            db().x("UPDATE orders SET status='paid',paid_at=%s WHERE id=%s AND status='pending'", (int(time.time()), oid))
        o = get_order(oid)
    if o["status"] == "paid":
        fulfil(o)
        o = get_order(oid)
    return o


def order_view(o):
    payload = json.loads(o["payload"] or "{}")
    return {"id": o["id"], "kind": o["kind"], "item": o["item"], "amount": int(o["amount"]),
            "status": o["status"], "error": o["error"], "url": (o["url"] or None) if o["status"] == "pending" else None,
            "qpay": pay_of(o["id"]) if o["status"] == "pending" else None,
            "coin_before": payload.get("coin_before"), "coin_after": payload.get("coin_after"),
            "money_before": payload.get("money_before"), "money_after": payload.get("money_after"),
            "ran": payload.get("ran"), "run_ok": payload.get("ok"), "run_msg": payload.get("message")}


@app.get("/api/order/<oid>")
@login_required
def api_order(u, oid):
    o = get_order(oid)
    if not o or o["uid"] != u["uid"]:
        return jerr("Захиалга олдсонгүй.", 404)
    return jsonify(order_view(settle(oid)))


@app.post("/api/order/<oid>/retry")
@login_required
def api_order_retry(u, oid):
    o = get_order(oid)
    if not o or o["uid"] != u["uid"]:
        return jerr("Захиалга олдсонгүй.", 404)
    return jsonify(order_view(settle(oid)))


@app.get("/webhooks/qpay/<oid>")
def qpay_webhook(oid):
    # QPay calls this after payment. Nothing in the request is trusted: settle() asks QPay itself.
    if get_order(oid):
        settle(oid)
    return "SUCCESS", 200


@app.post("/webhooks/wire")
def wire_webhook():
    raw = request.get_data(cache=False, as_text=False)
    if not payments.verify_signature(raw, request.headers.get("WirePayment-Signature", "")):
        return "bad signature", 400
    try:
        ev = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return "bad json", 400
    if ev.get("type") != "payment_intent.succeeded":
        return "", 200
    pi_id = (ev.get("data") or {}).get("id")
    o = db().q1("SELECT id FROM orders WHERE pi_id=%s", (pi_id,)) if pi_id else None
    if not o:
        return "order not found", 404
    settle(o["id"])
    return "", 200


# ---------------------------------------------------------------- admin
@app.post("/admin/api/login")
def admin_login():
    if too_many_attempts("admin"):
        return jerr("Хэт олон оролдлого.", 429)
    pw = str((request.get_json(silent=True) or {}).get("password", ""))
    if not ADMIN_PASSWORD or not safe_eq(pw, ADMIN_PASSWORD):
        record_attempt("admin")
        return jerr("Нууц үг буруу.", 401)
    session["admin"] = True
    session.permanent = True
    return jsonify(ok=True)


@app.post("/admin/api/logout")
def admin_logout():
    session.pop("admin", None)
    return jsonify(ok=True)


@app.get("/admin/api/state")
@admin_required
def admin_state():
    prices = all_prices()
    services = [{"id": s[0], "label": s[1], "price": prices.get(s[0], 0)} for s in SERVICES if s[0] not in KEY_ONLY]
    packs = [{"id": r["id"], "price": int(r["price"]), "coins": int(r["coins"]), "money": int(r["money"]),
              "active": int(r["active"])} for r in db().q("SELECT * FROM coin_packs ORDER BY sort")]
    keys = db().q("SELECT k.access_key,k.created_at,k.used_by,k.used_at,COALESCE(k.max_uses,1) AS max_uses,COALESCE(k.hours,0) AS hours,"
                  "(SELECT COUNT(*) FROM key_uses u WHERE u.access_key=k.access_key) AS uses "
                  "FROM access_keys k ORDER BY k.created_at DESC LIMIT 200")
    users = db().q("SELECT uid,email,name,free,banned,last_login FROM users ORDER BY last_login DESC LIMIT 300")
    for _u in users:
        _u["uid"] = str(_u["uid"])  # 56-bit ids lose precision as JS numbers
    orders = db().q("SELECT id,uid,kind,item,amount,status,error,created_at,payload FROM orders ORDER BY created_at DESC LIMIT 200")
    for _o in orders:  # surface what the auto-run of a paid service did, never the sealed inputs
        try:
            _p = json.loads(_o.pop("payload") or "{}")
        except ValueError:
            _p = {}
        if _p.get("ran"):
            _o["run_ok"], _o["run_msg"] = bool(_p.get("ok")), str(_p.get("message", ""))[:160]
    total = db().q1("SELECT COALESCE(SUM(amount),0) AS s, COUNT(*) AS n FROM orders WHERE status IN ('paid','done')")
    day = db().q1("SELECT COALESCE(SUM(amount),0) AS s FROM orders WHERE status IN ('paid','done') AND paid_at>%s",
                  (int(time.time()) - 86400,))
    cnt = db().q1("SELECT (SELECT COUNT(*) FROM users) AS u, "
                  "(SELECT COUNT(*) FROM orders WHERE status='paid') AS stuck, "
                  "(SELECT COUNT(*) FROM orders WHERE status='pending') AS pending, "
                  "(SELECT COUNT(*) FROM access_keys k WHERE COALESCE(k.max_uses,1)=0 OR "
                  "(SELECT COUNT(*) FROM key_uses u WHERE u.access_key=k.access_key)<COALESCE(k.max_uses,1)) AS keys_free")
    return jsonify(missing_env=MISSING_ENV, services=services, packs=packs, keys=keys, users=users, orders=orders,
                   revenue=int(total["s"]), paid_orders=int(total["n"]), revenue_24h=int(day["s"]),
                   users_total=int(cnt["u"]), stuck=int(cnt["stuck"]), pending=int(cnt["pending"]),
                   keys_free=int(cnt["keys_free"]), notice=get_notice(), contact=get_contact(), discount=get_discount() and dict(get_discount(), active=True) or {"active": False})


@app.post("/admin/api/prices")
@admin_required
def admin_prices():
    d = request.get_json(silent=True) or {}
    sid = str(d.get("service", ""))
    if sid not in SVC or sid in KEY_ONLY:
        return jerr("Үйлчилгээ олдсонгүй.", 404)
    try:
        p = int(d.get("price"))
        if p < 0 or p > 10_000_000:
            raise ValueError
    except (TypeError, ValueError):
        return jerr("Үнэ 0-10,000,000 хооронд байна.")
    db().x("INSERT INTO service_prices(service,price) VALUES(%s,%s) "
           "ON CONFLICT(service) DO UPDATE SET price=excluded.price", (sid, p))
    catalog_invalidate()
    return jsonify(ok=True)


@app.post("/admin/api/discount")
@admin_required
def admin_discount():
    d = request.get_json(silent=True) or {}
    try:
        pct = int(d.get("pct", 0))
        hours = float(d.get("hours", 0) or 0)
        if pct < 0 or pct > 90 or hours < 0 or hours > 24 * 365:
            raise ValueError
    except (TypeError, ValueError):
        return jerr("Хөнгөлөлт 0-90% байх ёстой, цаг 0 эсвэл түүнээс их байна.")
    until = int(time.time() + hours * 3600) if (pct > 0 and hours > 0) else 0
    label = str(d.get("label", "")).strip()[:40]
    ensure_disc_table()
    for k, v in (("disc_pct", str(pct)), ("disc_until", str(until)), ("disc_label", label)):
        db().x("INSERT INTO store_discount(k,v) VALUES(%s,%s) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, v))
    catalog_invalidate()
    db().audit(None, "discount", "%s%% until %s" % (pct, until))
    return jsonify(ok=True)


@app.get("/api/contact")
def api_contact():
    return jsonify(get_contact())


@app.post("/admin/api/contact")
@admin_required
def admin_contact():
    d = request.get_json(silent=True) or {}
    out = {}
    for kind, label in (("facebook", "Facebook"), ("instagram", "Instagram")):
        try:
            out[kind] = clean_social(kind, d.get(kind, ""))
        except ValueError:
            return jerr("%s холбоос буруу байна. %s хаяг эсвэл нэрийг бичнэ үү." % (label, label), 400)
    ensure_disc_table()
    for kind, url in out.items():
        db().x("INSERT INTO store_discount(k,v) VALUES(%s,%s) ON CONFLICT(k) DO UPDATE SET v=excluded.v", ("contact_" + kind, url))
    _contact_cache["t"] = 0.0
    db().audit(None, "contact", "%s | %s" % (out["facebook"][:40], out["instagram"][:40]))
    return jsonify(ok=True, contact=out)


@app.post("/admin/api/notice")
@admin_required
def admin_notice():
    t = str((request.get_json(silent=True) or {}).get("text", "")).strip()[:300]
    ensure_disc_table()
    db().x("INSERT INTO store_discount(k,v) VALUES('notice_text',%s) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (t,))
    db().audit(None, "notice", t[:60])
    return jsonify(ok=True)


@app.post("/admin/api/pack")
@admin_required
def admin_pack():
    d = request.get_json(silent=True) or {}
    pid = str(d.get("id", ""))
    try:
        price, coins, money = int(d["price"]), int(d["coins"]), int(d.get("money", 0))
        active = 1 if d.get("active", True) else 0
        if price < 1 or price > 10_000_000 or coins < 1 or coins > max_coin() or money < 0 or money > max_money():
            raise ValueError
    except (KeyError, TypeError, ValueError):
        return jerr("Утгууд буруу байна.")
    if db().q1("SELECT id FROM coin_packs WHERE id=%s", (pid,)):
        db().x("UPDATE coin_packs SET price=%s,coins=%s,money=%s,active=%s WHERE id=%s", (price, coins, money, active, pid))
    else:
        pid = "p" + secrets.token_hex(3)
        n = db().q1("SELECT COALESCE(MAX(sort),0) AS m FROM coin_packs")["m"]
        db().x("INSERT INTO coin_packs(id,sort,price,coins,money,active) VALUES(%s,%s,%s,%s,%s,%s)",
               (pid, int(n) + 1, price, coins, money, active))
    catalog_invalidate()
    return jsonify(ok=True)


@app.post("/admin/api/keys/create")
@admin_required
def admin_keys_create():
    d = request.get_json(silent=True) or {}
    try:
        n = max(1, min(50, int(d.get("count", 1))))
        uses = max(0, min(1000, int(d.get("uses", 1))))  # accounts per key, 0 = unlimited
        hours = max(0, min(24 * 365, int(d.get("hours", 0) or 0)))  # 0 = permanent key
    except (TypeError, ValueError):
        n, uses, hours = 1, 1, 0
    keys = []
    custom = str(d.get("custom", "")).strip().upper()
    if custom:
        if not re.fullmatch(r"[A-Z0-9@_\-]{4,60}", custom):
            return jerr("Key: 4-60 тэмдэгт, зөвхөн A-Z, 0-9, @ _ - ашиглана.")
        if db().q1("SELECT 1 AS x FROM access_keys WHERE access_key=%s", (custom,)):
            return jerr("Ийм key аль хэдийн байна.")
        db().x("INSERT INTO access_keys(access_key,created_at,max_uses,hours) VALUES(%s,%s,%s,%s)", (custom, int(time.time()), uses, hours))
        return jsonify(ok=True, keys=[custom])
    for _ in range(n):
        k = "ARHAT-" + secrets.token_hex(6).upper()
        db().x("INSERT INTO access_keys(access_key,created_at,max_uses,hours) VALUES(%s,%s,%s,%s)", (k, int(time.time()), uses, hours))
        keys.append(k)
    return jsonify(ok=True, keys=keys)


@app.post("/admin/api/keys/delete")
@admin_required
def admin_keys_delete():
    k = str((request.get_json(silent=True) or {}).get("key", "")).strip().upper()
    if db().q1("SELECT 1 AS x FROM key_uses WHERE access_key=%s", (k,)):
        return jerr("Ашиглагдсан key-г устгах боломжгүй.")
    n = db().x("DELETE FROM access_keys WHERE access_key=%s", (k,))
    return jsonify(ok=n == 1)


@app.post("/admin/api/keys/limit")
@admin_required
def admin_keys_limit():
    d = request.get_json(silent=True) or {}
    k = str(d.get("key", "")).strip().upper()
    try:
        m = int(d.get("max_uses"))
        if m < 0 or m > 1000:
            raise ValueError
    except (TypeError, ValueError):
        return jerr("Хязгаар 0-1000 (0 = хязгааргүй).")
    n = db().x("UPDATE access_keys SET max_uses=%s WHERE access_key=%s", (m, k))
    return jsonify(ok=n == 1)


@app.post("/admin/api/user")
@admin_required
def admin_user():
    d = request.get_json(silent=True) or {}
    try:
        uid = int(d["uid"])
    except (KeyError, TypeError, ValueError):
        return jerr("uid буруу.")
    if "free" in d:
        db().x("UPDATE users SET free=%s WHERE uid=%s", (1 if d["free"] else 0, uid))
    if "banned" in d:
        db().x("UPDATE users SET banned=%s WHERE uid=%s", (1 if d["banned"] else 0, uid))
    return jsonify(ok=True)


@app.post("/admin/api/user/revoke")
@admin_required
def admin_user_revoke():
    try:
        uid = int((request.get_json(silent=True) or {})["uid"])
    except (KeyError, TypeError, ValueError):
        return jerr("uid буруу.")
    # drop the stored CPM token/password and invalidate every browser session of this user
    db().x("DELETE FROM cpm_tokens WHERE uid=%s", (uid,))
    db().x("UPDATE users SET sess_after=%s WHERE uid=%s", (int(time.time()) + 1, uid))
    account_invalidate(uid)
    db().audit(uid, "admin_revoke", "token revoked")
    return jsonify(ok=True)


@app.post("/admin/api/user/delete")
@admin_required
def admin_user_delete():
    try:
        uid = int((request.get_json(silent=True) or {})["uid"])
    except (KeyError, TypeError, ValueError):
        return jerr("uid буруу.")
    # orders and audit rows are kept as payment records
    for sql in ("DELETE FROM cpm_tokens WHERE uid=%s", "DELETE FROM credits WHERE uid=%s", "DELETE FROM users WHERE uid=%s"):
        db().x(sql, (uid,))
    account_invalidate(uid)
    db().audit(uid, "admin_delete", "user deleted")
    return jsonify(ok=True)


@app.post("/admin/api/order/diag")
@admin_required
def admin_order_diag():
    """Ask the payment provider directly what it thinks of this order, then re-run settle()."""
    oid = str((request.get_json(silent=True) or {}).get("id", ""))
    o = get_order(oid)
    if not o:
        return jerr("Захиалга олдсонгүй.", 404)
    info = {"provider": (pay_of(oid) or {}).get("provider", "wire"), "pi_id": o["pi_id"]}
    try:
        if info["provider"] == "wire" and o["pi_id"]:
            pi = payments.wire("GET", "/payment_intents/%s" % o["pi_id"])
            for k in ("status", "amount", "currency", "last_payment_error", "cancellation_reason"):
                if k in pi:
                    info[k] = pi[k]
            info["keys"] = sorted(pi.keys())[:25]
            info["next_action"] = pi.get("next_action")
            info["selected_operator"] = pi.get("selected_operator")
    except Exception as e:
        info["error"] = str(e)[:300]
    o2 = settle(oid)
    return jsonify(ok=True, info=info, order=order_view(o2) if o2 else None)


@app.post("/admin/api/orders/sweep")
@admin_required
def admin_orders_sweep():
    """Re-check every unfinished order of the last 7 days in one go (max 10 per click)."""
    rows = db().q("SELECT id FROM orders WHERE status IN ('pending','paid') AND created_at>%s "
                  "ORDER BY created_at DESC LIMIT 10", (int(time.time()) - 7 * 86400,))
    done = failed = 0
    for r in rows:
        db().x("UPDATE orders SET lease=NULL WHERE id=%s AND status='paid'", (r["id"],))
        o = settle(r["id"])
        if o and o["status"] == "done":
            done += 1
        elif o and o["status"] in ("pending", "paid") and o.get("error"):
            failed += 1
    return jsonify(ok=True, checked=len(rows), done=done, failed=failed)


@app.post("/admin/api/order/retry")
@admin_required
def admin_order_retry():
    oid = str((request.get_json(silent=True) or {}).get("id", ""))
    db().x("UPDATE orders SET lease=NULL WHERE id=%s AND status='paid'", (oid,))
    o = settle(oid)
    return jsonify(ok=bool(o), order=order_view(o) if o else None)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
