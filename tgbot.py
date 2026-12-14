"""ARHAT CPM - Telegram bot (Termux polling). The bot is a client of the website API:
login, services, coin packs, QPay payment (QR + bank links) and admin tools all run through the site,
so prices/keys/orders stay in one place.

Env:  BOT_TOKEN=...  SITE_URL=https://kaicpmbot.vercel.app  ADMIN_IDS=123,456  ADMIN_PASSWORD=...
Run:  python tgbot.py
"""
import base64
import html
import io
import json
import os
import threading
import time

import requests
import telebot
from telebot import types

TOKEN = os.environ.get("BOT_TOKEN", "")
SITE = os.environ.get("SITE_URL", "https://kaicpmbot.vercel.app").rstrip("/")
ADMIN_IDS = {int(x) for x in os.environ.get("ADMIN_IDS", "").replace(" ", "").split(",") if x.strip().isdigit()}
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
STORE = os.path.expanduser("~/.arhat_tg_sessions.json")
CHATS = os.path.expanduser("~/.arhat_tg_chats.json")
WATCH_SECONDS = 20 * 60

if not TOKEN:
    raise SystemExit("BOT_TOKEN тохируулаагүй байна: export BOT_TOKEN=...")

bot = telebot.TeleBot(TOKEN, parse_mode="HTML", threaded=True)
_lock = threading.Lock()
_sessions = {}   # "u:<tg>" / "a:<tg>" -> requests.Session
_state = {}      # tg -> pending text-input step
_watch = set()   # order ids being watched


# ------------------------------------------------------------------ helpers
def fmt(n):
    try:
        return "{:,}".format(int(n))
    except (TypeError, ValueError):
        return str(n)


def esc(s):
    return html.escape(str(s if s is not None else ""))


def _save():
    try:
        data = {k: requests.utils.dict_from_cookiejar(s.cookies) for k, s in _sessions.items()}
        with open(STORE, "w") as f:
            json.dump(data, f)
        os.chmod(STORE, 0o600)
    except OSError:
        pass


def _load():
    try:
        with open(STORE) as f:
            data = json.load(f)
    except (OSError, ValueError):
        return
    for k, ck in data.items():
        s = requests.Session()
        requests.utils.add_dict_to_cookiejar(s.cookies, ck)
        _sessions[k] = s


def sess(key):
    with _lock:
        if key not in _sessions:
            _sessions[key] = requests.Session()
        return _sessions[key]


def api(tg, method, path, body=None, admin=False):
    """-> (status, json). Never raises on network errors."""
    s = sess(("a:%s" if admin else "u:%s") % tg)
    try:
        r = s.request(method, SITE + path, json=body if method != "GET" else None,
                      headers={"X-Requested-With": "fetch"}, timeout=60)
        try:
            j = r.json()
        except ValueError:
            j = {}
        if r.cookies:
            with _lock:
                _save()
        return r.status_code, j
    except requests.RequestException:
        return 0, {"error": "Сервертэй холбогдож чадсангүй. Дахин оролдоно уу."}


def remember(chat):
    """Remember chat ids so /broadcast can reach everyone who ever started the bot."""
    try:
        try:
            with open(CHATS) as f:
                ids = set(json.load(f))
        except (OSError, ValueError):
            ids = set()
        if chat not in ids:
            ids.add(chat)
            with open(CHATS, "w") as f:
                json.dump(sorted(ids), f)
    except OSError:
        pass


def err(j, st=0):
    return (j or {}).get("error") or "Алдаа %s" % st


def is_admin(tg):
    return tg in ADMIN_IDS


def admin_call(tg, method, path, body=None):
    st, j = api(tg, method, path, body, admin=True)
    if st in (401, 403) and ADMIN_PASSWORD:
        api(tg, "POST", "/admin/api/login", {"password": ADMIN_PASSWORD}, admin=True)
        st, j = api(tg, method, path, body, admin=True)
    return st, j


def menu_kb(tg):
    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.add(types.InlineKeyboardButton("👤 Аккаунт", callback_data="m:acc"),
           types.InlineKeyboardButton("🪙 Coin багц", callback_data="m:coin"),
           types.InlineKeyboardButton("⚙️ Үйлчилгээ", callback_data="m:svc"),
           types.InlineKeyboardButton("🔑 Key", callback_data="m:key"))
    kb.add(types.InlineKeyboardButton("🚪 Гарах", callback_data="m:out"))
    return kb


def need_login(chat):
    bot.send_message(chat, "Эхлээд нэвтэрнэ үү: /login")


def get_me(tg):
    st, me = api(tg, "GET", "/api/me")
    if st == 200 and me.get("logged_in"):
        return me
    return None


# ------------------------------------------------------------------ commands
@bot.message_handler(commands=["start", "help", "menu"])
def cmd_start(m):
    tg = m.from_user.id
    remember(m.chat.id)
    me = get_me(tg)
    if not me:
        bot.send_message(m.chat.id, "<b>ARHAT CPM</b>\nCPM аккаунтаа удирдах bot.\n\n/login — нэвтрэх")
        return
    bot.send_message(m.chat.id, "<b>ARHAT CPM</b>\n📧 %s%s" % (esc(me.get("email")), "\n✅ Key/админ эрхтэй: бүх үйлчилгээ үнэгүй" if me.get("free") else ""),
                     reply_markup=menu_kb(tg))


@bot.message_handler(commands=["login"])
def cmd_login(m):
    _state[m.from_user.id] = {"step": "email"}
    bot.send_message(m.chat.id, "📧 CPM аккаунтын <b>имэйл</b>-ээ бичнэ үү:")


@bot.message_handler(commands=["logout"])
def cmd_logout(m):
    api(m.from_user.id, "POST", "/api/logout", {})
    bot.send_message(m.chat.id, "Гарлаа. /login")


@bot.message_handler(commands=["key"])
def cmd_key(m):
    parts = (m.text or "").split(maxsplit=1)
    if len(parts) == 2:
        do_redeem(m.chat.id, m.from_user.id, parts[1])
    else:
        _state[m.from_user.id] = {"step": "key"}
        bot.send_message(m.chat.id, "🔑 Key-ээ бичнэ үү:")


def do_redeem(chat, tg, key):
    st, j = api(tg, "POST", "/api/redeem", {"key": key.strip()})
    if st == 200:
        bot.send_message(chat, "✅ Key идэвхжлээ! Бүх үйлчилгээ үнэгүй.", reply_markup=menu_kb(tg))
    elif st == 401:
        need_login(chat)
    else:
        bot.send_message(chat, "❌ " + esc(err(j, st)))


# ------------------------------------------------------------------ account / packs / services
def show_account(chat, tg):
    st, a = api(tg, "GET", "/api/account?fresh=1")
    if st == 401:
        return need_login(chat)
    if st != 200:
        return bot.send_message(chat, "❌ " + esc(err(a, st)))
    bot.send_message(chat, "👤 <b>%s</b>\n🆔 %s\n💰 Money: <b>%s</b>\n🪙 Coin: <b>%s</b> / 500,000\n🚗 Машин: %s"
                     % (esc(a.get("name")), esc(a.get("local_id")), fmt(a.get("money")), fmt(a.get("coin")), fmt(a.get("cars"))),
                     reply_markup=menu_kb(tg))


def show_packs(chat, tg):
    me = get_me(tg)
    if not me:
        return need_login(chat)
    kb = types.InlineKeyboardMarkup(row_width=1)
    for p in me.get("packs", []):
        price = "ҮНЭГҮЙ" if me.get("free") else "%s ₮" % fmt(p["price"])
        extra = " + %s money" % fmt(p["money"]) if p.get("money") else ""
        kb.add(types.InlineKeyboardButton("🪙 %s coin%s — %s" % (fmt(p["coins"]), extra, price), callback_data="pk:" + p["id"]))
    bot.send_message(chat, "🪙 <b>Coin багц</b>\nТөлбөр QPay-ээр, ормогц автоматаар нэмэгдэнэ." if not me.get("free")
                     else "🪙 <b>Coin багц</b> — Key эрхээр үнэгүй", reply_markup=kb)


def show_services(chat, tg):
    me = get_me(tg)
    if not me:
        return need_login(chat)
    kb = types.InlineKeyboardMarkup(row_width=2)
    for s in me.get("services", []):
        tag = "" if me.get("free") or not s.get("price") else " · %s₮" % fmt(s["price"])
        kb.add(types.InlineKeyboardButton(s["label"] + tag, callback_data="sv:" + s["id"]))
    bot.send_message(chat, "⚙️ <b>Үйлчилгээ</b>", reply_markup=kb)


def buy_pack(chat, tg, pid):
    note = bot.send_message(chat, "⏳ Түр хүлээнэ үү…")
    st, r = api(tg, "POST", "/api/coin/buy", {"pack": pid})
    try:
        bot.delete_message(chat, note.message_id)
    except Exception:
        pass
    if st == 401:
        return need_login(chat)
    if st != 200:
        return bot.send_message(chat, "❌ " + esc(err(r, st)))
    if r.get("free"):
        txt = "✅ <b>Амжилттай!</b>\n🪙 Coin: %s → <b>%s</b>" % (fmt(r.get("coin_before")), fmt(r.get("coin_after")))
        if r.get("money_after") is not None:
            txt += "\n💰 Money: %s → <b>%s</b>" % (fmt(r.get("money_before")), fmt(r.get("money_after")))
        return bot.send_message(chat, txt, reply_markup=menu_kb(tg))
    show_payment(chat, tg, r, pack_price(tg, pid))


def pack_price(tg, pid):
    me = get_me(tg) or {}
    for p in me.get("packs", []):
        if p["id"] == pid:
            return p["price"]
    return 0


def show_payment(chat, tg, r, amount):
    q = r.get("qpay") or {}
    oid = r["order"]
    kb = types.InlineKeyboardMarkup(row_width=2)
    btns = []
    for u in q.get("urls") or []:
        link = str(u.get("link", ""))
        if link.startswith("https://") or link.startswith("http://"):
            btns.append(types.InlineKeyboardButton(str(u.get("description") or u.get("name") or "Банк")[:28], url=link))
    if q.get("short_url", "").startswith("http"):
        btns.append(types.InlineKeyboardButton("QPay хуудас", url=q["short_url"]))
    if r.get("url"):
        btns.append(types.InlineKeyboardButton("💳 Төлөх", url=r["url"]))
    kb.add(*btns[:20])
    kb.add(types.InlineKeyboardButton("✅ Төлсөн — шалгах", callback_data="chk:" + oid))
    cap = "💳 <b>QPay төлбөр</b>: %s ₮\nQR-г банкны апп-аараа уншуулна уу. Төлбөр ормогц автоматаар баталгаажна." % fmt(amount)
    if q.get("qr_image"):
        try:
            bot.send_photo(chat, io.BytesIO(base64.b64decode(q["qr_image"])), caption=cap, reply_markup=kb)
        except Exception:
            bot.send_message(chat, cap, reply_markup=kb)
    else:
        bot.send_message(chat, cap, reply_markup=kb)
    start_watch(chat, tg, oid)


def start_watch(chat, tg, oid):
    with _lock:
        if oid in _watch:
            return
        _watch.add(oid)
    threading.Thread(target=watch_order, args=(chat, tg, oid), daemon=True).start()


def order_result(chat, tg, o):
    """True when the order reached a final state (message sent)."""
    s = o.get("status")
    if s == "done":
        if o.get("kind") == "coin":
            txt = "✅ <b>Төлбөр баталгаажлаа!</b>\n🪙 Coin: %s → <b>%s</b>" % (fmt(o.get("coin_before")), fmt(o.get("coin_after")))
            if o.get("money_after") is not None:
                txt += "\n💰 Money: %s → <b>%s</b>" % (fmt(o.get("money_before")), fmt(o.get("money_after")))
        else:
            txt = "✅ <b>Төлбөр баталгаажлаа!</b> «Үйлчилгээ» хэсгээс ажиллуулна уу."
        bot.send_message(chat, txt, reply_markup=menu_kb(tg))
        notify_admins("💰 <b>Шинэ төлбөр</b>: %s ₮ · %s:%s · uid %s" % (fmt(o.get("amount")), o.get("kind"), esc(o.get("item")), tg))
        return True
    if s in ("expired", "error", "mismatch"):
        bot.send_message(chat, "❌ Захиалга %s. Дахин оролдоно уу." % esc(s))
        return True
    return False


def watch_order(chat, tg, oid):
    end = time.time() + WATCH_SECONDS
    warned = False
    try:
        i = 0
        while time.time() < end:
            time.sleep(3 if i < 30 else 8)
            i += 1
            st, o = api(tg, "GET", "/api/order/" + oid)
            if st == 401:
                return
            if st != 200:
                continue
            if order_result(chat, tg, o):
                return
            if o.get("status") == "paid" and o.get("error") and not warned:
                warned = True
                bot.send_message(chat, "⚠️ Төлбөр орсон, боловсруулж байна: %s\nДахин оролдохыг шалгана." % esc(o["error"]))
    finally:
        with _lock:
            _watch.discard(oid)


def start_service(chat, tg, sid):
    me = get_me(tg)
    if not me:
        return need_login(chat)
    svc = next((s for s in me.get("services", []) if s["id"] == sid), None)
    if not svc:
        return bot.send_message(chat, "Үйлчилгээ олдсонгүй.")
    fields = svc.get("fields") or []
    if not fields:
        return run_service(chat, tg, svc, {})
    _state[tg] = {"step": "svc", "svc": svc, "i": 0, "params": {}}
    bot.send_message(chat, "<b>%s</b>\n%s:" % (esc(svc["label"]), esc(fields[0]["label"])))


def run_service(chat, tg, svc, params):
    note = bot.send_message(chat, "⏳ <b>%s</b> ажиллаж байна…" % esc(svc["label"]))
    st, r = api(tg, "POST", "/api/service/run", {"service": svc["id"], "params": params})
    try:
        bot.delete_message(chat, note.message_id)
    except Exception:
        pass
    if st == 402:
        kb = types.InlineKeyboardMarkup()
        kb.add(types.InlineKeyboardButton("💳 QPay-р төлөх — %s ₮" % fmt(r.get("price")), callback_data="sb:" + svc["id"]))
        return bot.send_message(chat, "💳 <b>%s</b>: төлбөр шаардлагатай." % esc(svc["label"]), reply_markup=kb)
    if st == 401:
        return need_login(chat)
    if st != 200:
        return bot.send_message(chat, "❌ " + esc(err(r, st)))
    txt = ("✅ " if r.get("ok") else "❌ ") + esc(r.get("message") or ("Амжилттай" if r.get("ok") else "Амжилтгүй"))
    if r.get("refunded"):
        txt += "\nТөлсөн эрх буцаан олгогдлоо."
    bot.send_message(chat, txt, reply_markup=menu_kb(tg))


# ------------------------------------------------------------------ admin
@bot.message_handler(commands=["admin"])
def cmd_admin(m):
    if not is_admin(m.from_user.id):
        return
    bot.send_message(m.chat.id, "<b>Admin</b>\n/stats — статистик\n/orders — сүүлийн захиалгууд\n/sweep — гацсан захиалгыг дахин шалгах\n"
                     "/newkey [тоо] [хэдэн account] [цаг] — key үүсгэх (цаг=хугацаатай key, 0=мөнхийн)\n/keys — key-ууд\n/users [хайх] — хэрэглэгчид\n/ban имэйл|uid, /unban имэйл|uid\n/broadcast текст — бүх хэрэглэгчид мессеж\n/price сервис үнэ\n/discount хувь цаг [нэр]\n/services — үйлчилгээний ID")


def admin_only(fn):
    def w(m):
        if not is_admin(m.from_user.id):
            return
        if not ADMIN_PASSWORD:
            return bot.send_message(m.chat.id, "ADMIN_PASSWORD тохируулаагүй байна.")
        fn(m)
    return w


@bot.message_handler(commands=["stats"])
@admin_only
def cmd_stats(m):
    st, s = admin_call(m.from_user.id, "GET", "/admin/api/state")
    if st != 200:
        return bot.send_message(m.chat.id, "❌ " + esc(err(s, st)))
    bot.send_message(m.chat.id, "📊 <b>Статистик</b>\n👥 Хэрэглэгч: %s\n💵 Нийт орлого: %s ₮ (%s захиалга)\n🕐 24 цаг: %s ₮\n⏳ Хүлээгдэж буй: %s\n⚠️ Гацсан: %s\n🔑 Чөлөөтэй key: %s"
                     % (fmt(s["users_total"]), fmt(s["revenue"]), fmt(s["paid_orders"]), fmt(s["revenue_24h"]), s["pending"], s["stuck"], s["keys_free"]))


@bot.message_handler(commands=["orders"])
@admin_only
def cmd_orders(m):
    st, s = admin_call(m.from_user.id, "GET", "/admin/api/state")
    if st != 200:
        return bot.send_message(m.chat.id, "❌ " + esc(err(s, st)))
    kb = types.InlineKeyboardMarkup(row_width=1)
    lines = []
    for o in s["orders"][:10]:
        lines.append("%s · %s:%s · %s₮ · <b>%s</b>%s" % (time.strftime("%m-%d %H:%M", time.localtime(o["created_at"])), o["kind"], esc(o["item"]),
                                                       fmt(o["amount"]), o["status"], (" · " + esc(o["error"])[:60]) if o.get("error") else ""))
        if o["status"] == "paid":
            kb.add(types.InlineKeyboardButton("🔁 Дахин оролдох %s" % o["id"][:6], callback_data="ar:" + o["id"]))
    bot.send_message(m.chat.id, "📦 <b>Сүүлийн захиалга</b>\n" + ("\n".join(lines) or "Хоосон"), reply_markup=kb if kb.keyboard else None)


@bot.message_handler(commands=["sweep"])
@admin_only
def cmd_sweep(m):
    st, s = admin_call(m.from_user.id, "POST", "/admin/api/orders/sweep", {})
    bot.send_message(m.chat.id, ("✅ Шалгасан: %s · дууссан: %s · алдаатай: %s" % (s.get("checked"), s.get("done"), s.get("failed"))) if st == 200 else "❌ " + esc(err(s, st)))


@bot.message_handler(commands=["newkey"])
@admin_only
def cmd_newkey(m):
    a = (m.text or "").split()[1:]
    try:
        count = int(a[0]) if a else 1
        uses = int(a[1]) if len(a) > 1 else 1
        hours = int(a[2]) if len(a) > 2 else 0
    except ValueError:
        return bot.send_message(m.chat.id, "Жишээ: /newkey 5 1 24  (5 key, 1 account, 24 цаг)")
    st, s = admin_call(m.from_user.id, "POST", "/admin/api/keys/create", {"count": count, "uses": uses, "hours": hours})
    bot.send_message(m.chat.id, ("🔑 <b>Шинэ key</b> (%s account/key, %s):\n<code>%s</code>" % (uses, ("%s цаг" % hours) if hours else "мөнхийн", "\n".join(s.get("keys", [])))) if st == 200 else "❌ " + esc(err(s, st)))


@bot.message_handler(commands=["keys"])
@admin_only
def cmd_keys(m):
    st, s = admin_call(m.from_user.id, "GET", "/admin/api/state")
    if st != 200:
        return bot.send_message(m.chat.id, "❌ " + esc(err(s, st)))
    rows = ["<code>%s</code> %s/%s" % (esc(k["access_key"]), k["uses"], k["max_uses"] or "∞") for k in s["keys"][:30]]
    bot.send_message(m.chat.id, "🔑 <b>Key-ууд</b> (ашигласан/хязгаар)\n" + ("\n".join(rows) or "Хоосон"))


@bot.message_handler(commands=["services"])
@admin_only
def cmd_services(m):
    st, s = admin_call(m.from_user.id, "GET", "/admin/api/state")
    if st != 200:
        return bot.send_message(m.chat.id, "❌ " + esc(err(s, st)))
    bot.send_message(m.chat.id, "\n".join("<code>%s</code> — %s: %s₮" % (x["id"], esc(x["label"]), fmt(x["price"])) for x in s["services"]))


@bot.message_handler(commands=["price"])
@admin_only
def cmd_price(m):
    a = (m.text or "").split()[1:]
    if len(a) != 2 or not a[1].isdigit():
        return bot.send_message(m.chat.id, "Жишээ: /price rank 5000  (ID-г /services-ээс)")
    st, s = admin_call(m.from_user.id, "POST", "/admin/api/prices", {"service": a[0], "price": int(a[1])})
    bot.send_message(m.chat.id, "✅ Үнэ хадгалагдлаа" if st == 200 else "❌ " + esc(err(s, st)))


@bot.message_handler(commands=["discount"])
@admin_only
def cmd_discount(m):
    a = (m.text or "").split(maxsplit=3)[1:]
    if len(a) < 2:
        return bot.send_message(m.chat.id, "Жишээ: /discount 20 24 Шинэ жил   (0 хувь = хямдралгүй)")
    try:
        body = {"pct": int(a[0]), "hours": float(a[1]), "label": a[2] if len(a) > 2 else ""}
    except ValueError:
        return bot.send_message(m.chat.id, "Хувь, цаг тоо байх ёстой.")
    st, s = admin_call(m.from_user.id, "POST", "/admin/api/discount", body)
    bot.send_message(m.chat.id, "✅ Хямдрал хадгалагдлаа" if st == 200 else "❌ " + esc(err(s, st)))


def find_users(tg, q):
    st, s = admin_call(tg, "GET", "/admin/api/state")
    if st != 200:
        return st, s, []
    q = q.strip().lower()
    return st, s, [u for u in s["users"] if q and (q == str(u["uid"]) or q in (u.get("email") or "").lower())]


@bot.message_handler(commands=["users"])
@admin_only
def cmd_users(m):
    q = (m.text or "").split(maxsplit=1)
    st, s = admin_call(m.from_user.id, "GET", "/admin/api/state")
    if st != 200:
        return bot.send_message(m.chat.id, "❌ " + esc(err(s, st)))
    rows = [u for u in s["users"] if len(q) < 2 or q[1].lower() in (u.get("email") or "").lower() or q[1] == str(u["uid"])][:25]
    bot.send_message(m.chat.id, "👥 <b>Хэрэглэгчид</b> (%s нийт)\n" % s["users_total"] + ("\n".join(
        "%s%s <code>%s</code> %s" % ("🚫" if u["banned"] else ("🔑" if u["free"] else "•"), "", u["uid"], esc(u.get("email"))) for u in rows) or "Олдсонгүй"))


def _ban(m, on):
    a = (m.text or "").split(maxsplit=1)
    if len(a) < 2:
        return bot.send_message(m.chat.id, "Жишээ: /%s имэйл эсвэл uid" % ("ban" if on else "unban"))
    st, s, hits = find_users(m.from_user.id, a[1])
    if st != 200:
        return bot.send_message(m.chat.id, "❌ " + esc(err(s, st)))
    if len(hits) != 1:
        return bot.send_message(m.chat.id, "Яг 1 хэрэглэгч олдох ёстой, олдсон: %s. Илүү тодорхой бичнэ үү." % len(hits))
    st, r = admin_call(m.from_user.id, "POST", "/admin/api/user", {"uid": hits[0]["uid"], "banned": on})
    bot.send_message(m.chat.id, ("🚫 Хаалаа: " if on else "✅ Нээлээ: ") + esc(hits[0].get("email")) if st == 200 else "❌ " + esc(err(r, st)))


@bot.message_handler(commands=["ban"])
@admin_only
def cmd_ban(m):
    _ban(m, True)


@bot.message_handler(commands=["unban"])
@admin_only
def cmd_unban(m):
    _ban(m, False)


@bot.message_handler(commands=["broadcast"])
@admin_only
def cmd_broadcast(m):
    parts = (m.text or "").split(maxsplit=1)
    if len(parts) < 2:
        return bot.send_message(m.chat.id, "Жишээ: /broadcast Шинэ жилийн хямдрал 20%!")
    try:
        with open(CHATS) as f:
            ids = json.load(f)
    except (OSError, ValueError):
        ids = []
    ok = bad = 0
    for cid in ids:
        try:
            bot.send_message(cid, "📢 " + esc(parts[1]))
            ok += 1
        except Exception:
            bad += 1
        time.sleep(0.05)
    bot.send_message(m.chat.id, "📢 Илгээсэн: %s · амжилтгүй: %s" % (ok, bad))


def notify_admins(text):
    for a in ADMIN_IDS:
        try:
            bot.send_message(a, text)
        except Exception:
            pass


# ------------------------------------------------------------------ callbacks
@bot.callback_query_handler(func=lambda c: True)
def on_cb(c):
    tg, chat, d = c.from_user.id, c.message.chat.id, c.data or ""
    try:
        bot.answer_callback_query(c.id)
    except Exception:
        pass
    if d == "m:acc":
        show_account(chat, tg)
    elif d == "m:coin":
        show_packs(chat, tg)
    elif d == "m:svc":
        show_services(chat, tg)
    elif d == "m:key":
        _state[tg] = {"step": "key"}
        bot.send_message(chat, "🔑 Key-ээ бичнэ үү:")
    elif d == "m:out":
        api(tg, "POST", "/api/logout", {})
        bot.send_message(chat, "Гарлаа. /login")
    elif d.startswith("pk:"):
        buy_pack(chat, tg, d[3:])
    elif d.startswith("sv:"):
        start_service(chat, tg, d[3:])
    elif d.startswith("sb:"):
        st, r = api(tg, "POST", "/api/service/buy", {"service": d[3:]})
        if st == 200:
            me = get_me(tg) or {}
            price = next((s["price"] for s in me.get("services", []) if s["id"] == d[3:]), 0)
            show_payment(chat, tg, r, price)
        else:
            bot.send_message(chat, "❌ " + esc(err(r, st)))
    elif d.startswith("chk:"):
        st, o = api(tg, "GET", "/api/order/" + d[4:])
        if st == 200:
            if not order_result(chat, tg, o):
                bot.send_message(chat, "⏳ Төлбөр хараахан ороогүй байна.")
        else:
            bot.send_message(chat, "❌ " + esc(err(o, st)))
    elif d.startswith("ar:") and is_admin(tg):
        st, s = admin_call(tg, "POST", "/admin/api/order/retry", {"id": d[3:]})
        bot.send_message(chat, ("✅ Төлөв: %s" % esc((s.get("order") or {}).get("status"))) if st == 200 else "❌ " + esc(err(s, st)))


# ------------------------------------------------------------------ text input (login, key, service params)
def drop(m):
    try:
        bot.delete_message(m.chat.id, m.message_id)
    except Exception:
        pass


@bot.message_handler(func=lambda m: m.text and not m.text.startswith("/"))
def on_text(m):
    tg, chat, text = m.from_user.id, m.chat.id, m.text.strip()
    st = _state.get(tg)
    if not st:
        return bot.send_message(chat, "/menu — цэс, /login — нэвтрэх")
    step = st["step"]
    if step == "email":
        _state[tg] = {"step": "pw", "email": text}
        return bot.send_message(chat, "🔒 <b>Нууц үг</b>-ээ бичнэ үү (мессежийг автоматаар устгана):")
    if step == "pw":
        drop(m)
        email = st["email"]
        _state.pop(tg, None)
        note = bot.send_message(chat, "⏳ Нэвтэрч байна…")
        code, j = api(tg, "POST", "/api/login", {"email": email, "password": text})
        try:
            bot.delete_message(chat, note.message_id)
        except Exception:
            pass
        if code == 200:
            bot.send_message(chat, "✅ Нэвтэрлээ!")
            return cmd_start(m)
        return bot.send_message(chat, "❌ " + esc(err(j, code)) + "\n/login")
    if step == "key":
        _state.pop(tg, None)
        return do_redeem(chat, tg, text)
    if step == "svc":
        svc, i = st["svc"], st["i"]
        f = svc["fields"][i]
        if f["type"] == "password":
            drop(m)
        st["params"][f["name"]] = text
        st["i"] = i + 1
        if st["i"] < len(svc["fields"]):
            return bot.send_message(chat, "%s:" % esc(svc["fields"][st["i"]]["label"]))
        _state.pop(tg, None)
        return run_service(chat, tg, svc, st["params"])


if __name__ == "__main__":
    _load()
    print("ARHAT CPM bot ажиллаж байна… SITE=%s admins=%s" % (SITE, sorted(ADMIN_IDS)))
    bot.infinity_polling(skip_pending=True, timeout=30, long_polling_timeout=30)
