"""Minimal Telegram webhook for ARHAT store-key activation on Vercel.
Does not load the legacy polling bot or its account-operation features.
"""
import os
import hmac
import requests
from flask import request, jsonify
from bot_access_adapter import use_store_key

BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
WEBHOOK_SECRET = os.environ.get("TELEGRAM_WEBHOOK_SECRET", "")
API = f"https://api.telegram.org/bot{BOT_TOKEN}"

def _send(chat_id, text):
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN is not configured")
    r = requests.post(API + "/sendMessage", json={"chat_id": chat_id, "text": text}, timeout=12)
    r.raise_for_status()
    return r.json()

def register_telegram_routes(app):
    @app.post("/api/telegram/webhook")
    def telegram_webhook():
        if WEBHOOK_SECRET:
            supplied = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
            if not hmac.compare_digest(supplied, WEBHOOK_SECRET):
                return jsonify({"ok": False}), 403
        update = request.get_json(silent=True) or {}
        msg = update.get("message") or update.get("edited_message") or {}
        chat = msg.get("chat") or {}
        chat_id = chat.get("id")
        text = (msg.get("text") or "").strip()
        if not chat_id or not text:
            return jsonify({"ok": True})
        try:
            if text.startswith("/start") or text.startswith("/help"):
                _send(chat_id, "Сайн байна уу! ARHAT CPM дэлгүүрийн эрхээ идэвхжүүлэх бол /key ТАНЫ_KEY гэж илгээнэ үү. Жишээ: /key ARHAT-XXXXXXXXXXXX")
            elif text.startswith("/key "):
                key = text.split(maxsplit=1)[1].strip()
                ok, result = use_store_key(key, int(chat_id))
                _send(chat_id, "✅ Хугацаагүй эрхийн KEY амжилттай идэвхжлээ." if ok else "❌ " + result)
            else:
                _send(chat_id, "Тусламж: /start эсвэл /key ТАНЫ_KEY")
        except Exception:
            # Avoid returning database or secret details to Telegram users.
            try:
                _send(chat_id, "Үйлчилгээ түр боломжгүй байна. Дараа дахин оролдоно уу.")
            except Exception:
                pass
        return jsonify({"ok": True})
