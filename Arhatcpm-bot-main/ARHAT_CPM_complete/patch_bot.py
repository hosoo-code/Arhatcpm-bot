"""Create a patched copy of kadircpm.py with the store KEY adapter."""
from pathlib import Path
import sys
path = Path(sys.argv[1] if len(sys.argv) > 1 else "kadircpm.py")
src = path.read_text(encoding="utf-8")
if "from bot_access_adapter import use_store_key" not in src:
    anchor = "from telebot import types"
    if anchor not in src:
        raise SystemExit("Could not find import location; original was not changed.")
    src = src.replace(anchor, anchor + "\nfrom bot_access_adapter import use_store_key", 1)
src = src.replace('BOT_TOKEN = ""', 'BOT_TOKEN = os.environ.get("BOT_TOKEN", "")', 1)
old = """def check_key(message):
    chat_id = message.chat.id
    key = (message.text or "").strip().upper()
    success, msg = use_normal_key(key, chat_id)"""
new = """def check_key(message):
    chat_id = message.chat.id
    key = (message.text or "").strip().upper()
    try:
        store_ok, store_msg = use_store_key(key, chat_id)
    except Exception:
        store_ok, store_msg = False, "Store key service is temporarily unavailable"
    if store_ok:
        user_sessions[chat_id] = {"logged_in": True, "is_paid_store_key": True}
        add_log(chat_id, "Store permanent key activated")
        bot.send_message(chat_id, "Permanent access activated!", parse_mode=None)
        menu_command(message)
        return
    if store_msg != "Not a store key":
        bot.send_message(chat_id, store_msg, parse_mode=None)
        start(message)
        return
    success, msg = use_normal_key(key, chat_id)"""
if old not in src:
    raise SystemExit("Could not find check_key block; original was not changed.")
src = src.replace(old, new, 1)
out = path.with_name(path.stem + "_arhat_store.py")
out.write_text(src, encoding="utf-8")
print(f"Created {out}; original file unchanged.")
