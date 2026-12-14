import os, secrets, hashlib, hmac, json, time
import psycopg
from psycopg.rows import dict_row
from functools import wraps
from flask import Flask, request, redirect, url_for, session, flash, render_template_string, abort, jsonify
import requests

APP_SECRET = os.environ.get("APP_SECRET", "")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
BOT_USERNAME = os.environ.get("BOT_USERNAME", "").lstrip("@")
DATABASE_URL = os.environ.get("DATABASE_URL", "")
PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "").rstrip("/")
WIRE_API_KEY = os.environ.get("WIRE_API_KEY", "")
WIRE_WEBHOOK_SECRET = os.environ.get("WIRE_WEBHOOK_SECRET", "")
WIRE_API_BASE = "https://api.wire.mn/v1"

app = Flask(__name__)
app.secret_key = APP_SECRET or secrets.token_hex(32)

def db():
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL тохируулаагүй байна. Supabase PostgreSQL connection string шаардлагатай.")
    return psycopg.connect(DATABASE_URL, row_factory=dict_row, connect_timeout=15, sslmode="require")

def init_db():
    statements = [
        """CREATE TABLE IF NOT EXISTS products(
            id BIGSERIAL PRIMARY KEY, name TEXT NOT NULL,
            price BIGINT NOT NULL CHECK(price > 0), stock BIGINT NOT NULL DEFAULT -1,
            active INTEGER NOT NULL DEFAULT 1)""",
        """CREATE TABLE IF NOT EXISTS orders(
            id TEXT PRIMARY KEY, product_id BIGINT NOT NULL REFERENCES products(id),
            telegram_id BIGINT NOT NULL, amount BIGINT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending', provider TEXT NOT NULL,
            payment_intent_id TEXT UNIQUE, checkout_url TEXT, provider_ref TEXT,
            access_key TEXT UNIQUE, created_at BIGINT NOT NULL, paid_at BIGINT)""",
        """CREATE TABLE IF NOT EXISTS access_keys(
            access_key TEXT PRIMARY KEY, order_id TEXT UNIQUE NOT NULL REFERENCES orders(id),
            telegram_id BIGINT NOT NULL, used INTEGER NOT NULL DEFAULT 0,
            used_by BIGINT, created_at BIGINT NOT NULL)""",
        "CREATE TABLE IF NOT EXISTS webhook_events(event_id TEXT PRIMARY KEY, received_at BIGINT NOT NULL)"
    ]
    with db() as c:
        for statement in statements:
            c.execute(statement)
        c.execute("SELECT COUNT(*) AS n FROM products")
        if c.fetchone()["n"] == 0:
            c.execute("INSERT INTO products(name,price,stock,active) VALUES(%s,%s,%s,1)",
                      ("ARHAT CPM — Хугацаагүй эрх", 10000, -1))

if DATABASE_URL:
    init_db()

def admin_required(fn):
    @wraps(fn)
    def wrapped(*a, **kw):
        if not session.get("admin"):
            return redirect(url_for("login"))
        return fn(*a, **kw)
    return wrapped

def create_permanent_key(order_id, telegram_id):
    # The key is single-use, but once activated it is permanent (no expiry).
    key = "ARHAT-" + secrets.token_hex(6).upper()
    with db() as c:
        c.execute("INSERT INTO access_keys(access_key,order_id,telegram_id,created_at) VALUES(%s,%s,%s,%s)",
                  (key, order_id, telegram_id, int(time.time())))
        c.execute("UPDATE orders SET access_key=%s WHERE id=%s", (key, order_id))
    return key

def notify_bot(telegram_id, key):
    if not BOT_TOKEN:
        return False
    msg = (f"✅ Төлбөр баталгаажлаа!\n"
           f"Таны ARHAT CPM хугацаагүй эрхийн KEY:\n`{key}`\n\n"
           f"Bot руугаа орж Normal Key хэсэгт оруулна уу.")
    try:
        r = requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                          json={"chat_id": telegram_id, "text": msg, "parse_mode": "Markdown"},
                          timeout=12)
        return r.ok and r.json().get("ok", False)
    except requests.RequestException:
        return False

def wire_request(method, path, payload=None, idem=None):
    if not WIRE_API_KEY:
        raise RuntimeError("WIRE_API_KEY тохируулаагүй байна")
    headers = {"Authorization": f"Bearer {WIRE_API_KEY}", "Content-Type": "application/json"}
    if idem:
        headers["Idempotency-Key"] = idem
    r = requests.request(method, WIRE_API_BASE + path, json=payload, headers=headers, timeout=25)
    try:
        body = r.json()
    except ValueError:
        body = {"message": r.text[:300]}
    if not r.ok:
        raise RuntimeError(f"Wire API {r.status_code}: {body}")
    return body

def create_wire_checkout(order_id, amount):
    # Wire official flow: PaymentIntent then hosted checkout session.
    pi = wire_request(
        "POST", "/payment_intents",
        {"amount": int(amount), "currency": "MNT",
         "description": f"ARHAT CPM order {order_id}",
         "metadata": {"order_id": order_id}},
        idem=f"{order_id}-payment-intent"
    )
    pi_id = pi.get("id")
    if not pi_id:
        raise RuntimeError("Wire PaymentIntent ID буцаасангүй")
    checkout = wire_request(
        "POST", "/checkout/sessions",
        {"payment_intent": pi_id,
         "success_url": f"{PUBLIC_BASE_URL}/order/{order_id}",
         "cancel_url": f"{PUBLIC_BASE_URL}/order/{order_id}"},
        idem=f"{order_id}-checkout"
    )
    checkout_url = checkout.get("url", "")
    if not checkout_url.startswith("https://"):
        raise RuntimeError("Wire checkout URL буруу байна")
    with db() as c:
        c.execute("UPDATE orders SET payment_intent_id=%s, checkout_url=%s WHERE id=%s",
                  (pi_id, checkout_url, order_id))
    return checkout_url

def verify_wire_signature(raw_body, signature_header):
    if not WIRE_WEBHOOK_SECRET or not signature_header:
        return False
    parts = {}
    for item in signature_header.split(","):
        if "=" in item:
            k, v = item.strip().split("=", 1)
            parts[k] = v
    ts, received = parts.get("t"), parts.get("v1")
    if not ts or not received or not ts.isdigit():
        return False
    if abs(int(time.time()) - int(ts)) > 300:
        return False
    expected = hmac.new(
        WIRE_WEBHOOK_SECRET.encode(),
        ts.encode() + b"." + raw_body,
        hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, received)

def fulfil_paid_order(order_id, event_id, provider_ref=""):
    # One order can issue one permanent key, even if Wire retries its webhook.
    con = db()
    try:
        
        if event_id and con.execute("SELECT 1 FROM webhook_events WHERE event_id=%s", (event_id,)).fetchone():
            con.commit()
            return None
        row = con.execute("SELECT * FROM orders WHERE id=%s FOR UPDATE", (order_id,)).fetchone()
        if not row:
            raise ValueError("Order not found")
        if row["status"] == "paid":
            if event_id:
                con.execute("INSERT INTO webhook_events(event_id,received_at) VALUES(%s,%s) ON CONFLICT(event_id) DO NOTHING", (event_id, int(time.time())))
            con.commit()
            return row["access_key"]
        product = con.execute("SELECT stock FROM products WHERE id=%s", (row["product_id"],)).fetchone()
        if not product or product["stock"] == 0:
            raise ValueError("Product unavailable")
        key = "ARHAT-" + secrets.token_hex(6).upper()
        now = int(time.time())
        con.execute("INSERT INTO access_keys(access_key,order_id,telegram_id,created_at) VALUES(%s,%s,%s,%s)",
                    (key, order_id, row["telegram_id"], now))
        con.execute("UPDATE orders SET status='paid',provider_ref=%s,access_key=%s,paid_at=%s WHERE id=%s",
                    (provider_ref, key, now, order_id))
        if product["stock"] > 0:
            con.execute("UPDATE products SET stock=stock-1 WHERE id=%s", (row["product_id"],))
        if event_id:
            con.execute("INSERT INTO webhook_events(event_id,received_at) VALUES(%s,%s) ON CONFLICT(event_id) DO NOTHING", (event_id, now))
        con.commit()
        return key
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()

def mark_order_paid(order_id, provider_ref=""):
    # Manual confirmation is disabled in production; this helper is retained for tests only.
    key = fulfil_paid_order(order_id, "manual-" + order_id, provider_ref)
    with db() as c:
        row = c.execute("SELECT telegram_id FROM orders WHERE id=%s", (order_id,)).fetchone()
    if key and row:
        notify_bot(row["telegram_id"], key)
    return key

@app.get("/")
def shop():
    with db() as c:
        products = c.execute("SELECT * FROM products WHERE active=1 ORDER BY id").fetchall()
    return render_template_string(PAGE, products=products, bot_username=BOT_USERNAME)

@app.post("/order")
def create_order():
    if not PUBLIC_BASE_URL.startswith("https://"):
        abort(503, "PUBLIC_BASE_URL HTTPS хаягаар тохируулаагүй байна.")
    if not WIRE_API_KEY:
        abort(503, "Wire API key тохируулаагүй байна.")
    try:
        product_id = int(request.form["product_id"])
        telegram_id = int(request.form["telegram_id"])
        if telegram_id <= 0:
            raise ValueError()
    except (ValueError, KeyError):
        abort(400, "Telegram ID болон бүтээгдэхүүний сонголтоо шалгана уу.")
    with db() as c:
        p = c.execute("SELECT * FROM products WHERE id=%s AND active=1", (product_id,)).fetchone()
        if not p or p["stock"] == 0:
            abort(404, "Бүтээгдэхүүн олдсонгүй эсвэл дууссан байна.")
        order_id = secrets.token_urlsafe(18)
        c.execute(
            "INSERT INTO orders(id,product_id,telegram_id,amount,status,provider,created_at) VALUES(%s,%s,%s,%s,%s,%s,%s)",
            (order_id, product_id, telegram_id, p["price"], "pending", "wire", int(time.time()))
        )
    try:
        checkout_url = create_wire_checkout(order_id, p["price"])
        return redirect(checkout_url, code=303)
    except Exception:
        with db() as c:
            c.execute("UPDATE orders SET status='payment_error' WHERE id=%s", (order_id,))
        app.logger.exception("Wire checkout creation failed")
        return render_template_string(
            PENDING_PAGE, order_id=order_id, amount=p["price"],
            provider="Wire.mn", error="Төлбөрийн хуудас үүссэнгүй. Дахин оролдоно уу."
        ), 502

@app.post("/webhooks/wire")
def wire_webhook():
    raw = request.get_data(cache=False, as_text=False)
    if not verify_wire_signature(raw, request.headers.get("WirePayment-Signature", "")):
        return "bad signature", 400
    try:
        event = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return "bad json", 400
    if event.get("type") == "endpoint.verification":
        return "", 200
    if event.get("type") != "payment_intent.succeeded":
        return "", 200
    data = event.get("data") or {}
    pi_id = data.get("id")
    if not pi_id or data.get("status") != "succeeded" or data.get("currency") != "MNT":
        return "invalid payment event", 400
    with db() as c:
        order = c.execute("SELECT * FROM orders WHERE payment_intent_id=%s", (pi_id,)).fetchone()
    if not order:
        return "order not found", 404
    if int(data.get("amount", -1)) != int(order["amount"]):
        return "amount mismatch", 400
    # Verify the PaymentIntent directly with Wire before issuing a KEY.
    try:
        confirmed = wire_request("GET", f"/payment_intents/{pi_id}")
    except Exception:
        app.logger.exception("Wire status verification unavailable")
        return "temporary verification error", 503
    if (confirmed.get("status") != "succeeded"
        or int(confirmed.get("amount", -1)) != int(order["amount"])
        or confirmed.get("currency") != "MNT"):
        return "payment not confirmed", 400
    try:
        key = fulfil_paid_order(order["id"], event.get("id", ""), data.get("charge", ""))
    except Exception:
        app.logger.exception("Order fulfilment failed")
        return "fulfilment failed", 500
    if key:
        notify_bot(order["telegram_id"], key)
    return "", 200

@app.get("/order/<order_id>")
def order_status(order_id):
    with db() as c:
        o = c.execute("SELECT id,amount,status,access_key FROM orders WHERE id=%s", (order_id,)).fetchone()
    if not o:
        abort(404)
    return render_template_string(STATUS_PAGE, order=o)

@app.get("/admin/login")
def login():
    return render_template_string(LOGIN_PAGE)

@app.post("/admin/login")
def login_post():
    if not ADMIN_PASSWORD or not hmac.compare_digest(request.form.get("password",""), ADMIN_PASSWORD):
        flash("Нууц үг буруу эсвэл ADMIN_PASSWORD тохируулаагүй байна.")
        return redirect(url_for("login"))
    session["admin"] = True
    return redirect(url_for("admin"))

@app.post("/admin/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.get("/admin")
@admin_required
def admin():
    with db() as c:
        products = c.execute("SELECT * FROM products ORDER BY id DESC").fetchall()
        orders = c.execute("SELECT * FROM orders ORDER BY created_at DESC LIMIT 100").fetchall()
    return render_template_string(ADMIN_PAGE, products=products, orders=orders)

@app.post("/admin/product")
@admin_required
def save_product():
    try:
        pid = request.form.get("id")
        name = request.form["name"].strip()
        price = int(request.form["price"])
        stock = int(request.form["stock"]) # -1 = unlimited stock
        active = 1 if request.form.get("active") else 0
        if not name or price <= 0 or stock < -1:
            raise ValueError()
    except (ValueError, KeyError):
        abort(400, "Мэдээллээ шалгана уу.")
    with db() as c:
        if pid:
            c.execute("UPDATE products SET name=%s,price=%s,stock=%s,active=%s WHERE id=%s",
                      (name,price,stock,active,int(pid)))
        else:
            c.execute("INSERT INTO products(name,price,stock,active) VALUES(%s,%s,%s,%s)",
                      (name,price,stock,active))
    return redirect(url_for("admin"))

@app.post("/admin/order/<order_id>/confirm")
@admin_required
def manual_confirm(order_id):
    # Temporary manual confirmation for sandbox/testing only.
    # Production must use verified provider webhooks, never this route.
    if os.environ.get("ALLOW_MANUAL_CONFIRM") != "1":
        abort(403)
    mark_order_paid(order_id, "manual-test")
    return redirect(url_for("admin"))

STATUS_PAGE = """
<!doctype html><html lang="mn"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>body{background:#090b10;color:white;font:16px Arial;padding:8vh 8vw}.card{max-width:600px;margin:auto;background:#141923;padding:25px;border-radius:16px}code{overflow-wrap:anywhere}</style>
<section class="card"><h2>Захиалгын төлөв</h2><p>Захиалга: <code>{{order.id}}</code></p><p>Дүн: {{ "{:,}".format(order.amount) }} ₮</p><p>Төлөв: <b>{{order.status}}</b></p>
{% if order.status == "paid" %}<p>Төлбөр баталгаажлаа. Таны хугацаагүй KEY:</p><h3><code>{{order.access_key}}</code></h3><p>Захиалгад оруулсан Telegram ID-аар идэвхжүүлнэ.</p>{% else %}<p>Төлбөрийн баталгаажуулалтыг хүлээж байна. Дараа дахин нээгээрэй.</p>{% endif %}<a href="/">Дэлгүүр рүү буцах</a></section></html>
"""
PAGE = """
<!doctype html><html lang="mn"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ARHAT CPM</title><style>
*{box-sizing:border-box}body{margin:0;background:#090b10;color:#f4f5f7;font:16px Arial}
main{max-width:900px;margin:8vh auto;padding:24px}.muted{color:#9ba3b4}.card{background:#141923;border:1px solid #252d3b;border-radius:18px;padding:22px;margin:16px 0}
h1{font-size:38px;letter-spacing:-1px}.price{font-size:28px;font-weight:700;margin:12px 0}
input,button{width:100%;padding:14px;border-radius:10px;border:1px solid #354052;background:#0d121b;color:white;margin:8px 0}
button{background:#f4f5f7;color:#090b10;font-weight:700;border:0;cursor:pointer}
</style><main><p class="muted">ARHAT CPM / OFFICIAL STORE</p><h1>Хугацаагүй эрхээ аваарай.</h1>
<p class="muted">Нэг худалдан авалт = нэг удаа идэвхжүүлэх, хугацаагүй KEY.</p>
{% for p in products %}<section class="card"><h2>{{p.name}}</h2><div class="price">{{"{:,}".format(p.price)}} ₮</div>
<p class="muted">{% if p.stock < 0 %}Үлдэгдэл: хязгааргүй{% else %}Үлдэгдэл: {{p.stock}}{% endif %}</p>
<form method="post" action="/order"><input type="hidden" name="product_id" value="{{p.id}}">
<label>Telegram ID</label><input name="telegram_id" type="number" min="1" required placeholder="Жишээ: 123456789">
<button>Wire.mn / QPay-р төлөх</button></form></section>{% endfor %}
<p class="muted">Bot: {% if bot_username %}@{{bot_username}}{% else %}Telegram bot{% endif %}</p>
<a style="color:#aeb9cb" href="/admin/login">Admin</a></main></html>
"""
PENDING_STATUS_PAGE = """
<!doctype html><html lang="mn"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>body{background:#090b10;color:white;font:16px Arial;padding:8vh 8vw}.card{max-width:600px;margin:auto;background:#141923;padding:25px;border-radius:16px}code{overflow-wrap:anywhere}</style>
<section class="card"><h2>Захиалгын төлөв</h2><p>Захиалга: <code>{{order.id}}</code></p><p>Дүн: {{ "{:,}".format(order.amount) }} ₮</p><p>Төлөв: <b>{{order.status}}</b></p>
{% if order.status == "paid" %}<p>Төлбөр баталгаажлаа. Таны хугацаагүй KEY:</p><h3><code>{{order.access_key}}</code></h3><p>Захиалгад оруулсан Telegram ID-аар идэвхжүүлнэ.</p>{% else %}<p>Төлбөрийн баталгаажуулалтыг хүлээж байна. Дараа дахин нээгээрэй.</p>{% endif %}<a href="/">Дэлгүүр рүү буцах</a></section></html>
"""
PAGE = """
<!doctype html><html lang="mn"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>body{background:#090b10;color:white;font:16px Arial;padding:8vh 8vw}section{max-width:600px;margin:auto;background:#141923;padding:25px;border-radius:16px}</style>
<section><h2>Захиалга бүртгэгдлээ</h2><p>Захиалгын дугаар: <b>{{order_id}}</b></p><p>Дүн: <b>{{"{:,}".format(amount)}} ₮</b></p>
<p>Төлбөрийн provider: {{provider}}</p><p>{{error or "Төлбөрийн checkout үүсгэж байна."}}</p>
<a href="/">Буцах</a></section></html>
"""
LOGIN_STATUS_PAGE = """
<!doctype html><html lang="mn"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>body{background:#090b10;color:white;font:16px Arial;padding:8vh 8vw}.card{max-width:600px;margin:auto;background:#141923;padding:25px;border-radius:16px}code{overflow-wrap:anywhere}</style>
<section class="card"><h2>Захиалгын төлөв</h2><p>Захиалга: <code>{{order.id}}</code></p><p>Дүн: {{ "{:,}".format(order.amount) }} ₮</p><p>Төлөв: <b>{{order.status}}</b></p>
{% if order.status == "paid" %}<p>Төлбөр баталгаажлаа. Таны хугацаагүй KEY:</p><h3><code>{{order.access_key}}</code></h3><p>Захиалгад оруулсан Telegram ID-аар идэвхжүүлнэ.</p>{% else %}<p>Төлбөрийн баталгаажуулалтыг хүлээж байна. Дараа дахин нээгээрэй.</p>{% endif %}<a href="/">Дэлгүүр рүү буцах</a></section></html>
"""
PAGE = """
<!doctype html><html lang="mn"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>body{background:#090b10;color:white;font:16px Arial;padding:10vh 8vw}form{max-width:400px;margin:auto}input,button{padding:14px;width:100%;margin:8px 0;border-radius:9px}</style>
<form method="post"><h2>ARHAT CPM Admin</h2><input type="password" name="password" placeholder="Admin password" required><button>Нэвтрэх</button>
{% with messages=get_flashed_messages() %}{% for m in messages %}<p>{{m}}</p>{% endfor %}{% endwith %}</form></html>
"""
ADMIN_STATUS_PAGE = """
<!doctype html><html lang="mn"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>body{background:#090b10;color:white;font:16px Arial;padding:8vh 8vw}.card{max-width:600px;margin:auto;background:#141923;padding:25px;border-radius:16px}code{overflow-wrap:anywhere}</style>
<section class="card"><h2>Захиалгын төлөв</h2><p>Захиалга: <code>{{order.id}}</code></p><p>Дүн: {{ "{:,}".format(order.amount) }} ₮</p><p>Төлөв: <b>{{order.status}}</b></p>
{% if order.status == "paid" %}<p>Төлбөр баталгаажлаа. Таны хугацаагүй KEY:</p><h3><code>{{order.access_key}}</code></h3><p>Захиалгад оруулсан Telegram ID-аар идэвхжүүлнэ.</p>{% else %}<p>Төлбөрийн баталгаажуулалтыг хүлээж байна. Дараа дахин нээгээрэй.</p>{% endif %}<a href="/">Дэлгүүр рүү буцах</a></section></html>
"""
PAGE = """
<!doctype html><html lang="mn"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>
body{background:#090b10;color:#f4f5f7;font:15px Arial;padding:24px}main{max-width:1100px;margin:auto}
.card{background:#141923;border:1px solid #293244;border-radius:14px;padding:18px;margin:16px 0}
input{padding:11px;background:#0b111a;color:white;border:1px solid #384357;border-radius:8px;margin:5px}
button{padding:11px 15px;border:0;border-radius:8px;cursor:pointer}table{width:100%;border-collapse:collapse}td,th{text-align:left;padding:10px;border-bottom:1px solid #30394a;word-break:break-word}
</style><main><h1>Admin Panel</h1><form method="post" action="/admin/logout"><button>Гарах</button></form>
<section class="card"><h2>Бүтээгдэхүүн / Үнэ / Үлдэгдэл</h2><form method="post" action="/admin/product">
<input name="name" placeholder="Бүтээгдэхүүний нэр" required><input name="price" type="number" min="1" placeholder="Үнэ ₮" required>
<input name="stock" type="number" value="-1" placeholder="-1 = хязгааргүй"><label><input type="checkbox" name="active" checked> Идэвхтэй</label><button>Нэмэх</button></form>
{% for p in products %}<form method="post" action="/admin/product" class="card"><input type="hidden" name="id" value="{{p.id}}">
<input name="name" value="{{p.name}}" required><input name="price" type="number" value="{{p.price}}" min="1" required>
<input name="stock" type="number" value="{{p.stock}}"><label><input type="checkbox" name="active" {% if p.active %}checked{% endif %}> Идэвхтэй</label><button>Хадгалах</button></form>{% endfor %}</section>
<section class="card"><h2>Сүүлийн захиалгууд</h2><table><tr><th>ID</th><th>Telegram ID</th><th>Дүн</th><th>Төлөв</th><th>KEY</th></tr>
{% for o in orders %}<tr><td>{{o.id}}</td><td>{{o.telegram_id}}</td><td>{{o.amount}} ₮</td><td>{{o.status}}</td><td>{{o.access_key or "—"}}</td></tr>{% endfor %}</table></section></main></html>
"""

if __name__ == "__main__":
    if not ADMIN_PASSWORD:
        raise SystemExit("Set ADMIN_PASSWORD in environment before starting.")
    init_db()
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
