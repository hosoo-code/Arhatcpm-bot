"""PostgreSQL adapter: one-time key activation, permanent access, Telegram-ID bound."""
import os
import psycopg
from psycopg.rows import tuple_row

DATABASE_URL = os.environ.get("DATABASE_URL", "")

def use_store_key(key: str, telegram_id: int):
    key = (key or "").strip().upper()
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL тохируулаагүй байна")
    with psycopg.connect(DATABASE_URL, row_factory=tuple_row, connect_timeout=15, sslmode="require") as con:
        with con.cursor() as cur:
            cur.execute("SELECT telegram_id, used, used_by FROM access_keys WHERE access_key=%s FOR UPDATE", (key,))
            row = cur.fetchone()
            if not row:
                return False, "Not a store key"
            owner_id, used, used_by = row
            if int(owner_id) != int(telegram_id):
                return False, "This key belongs to a different Telegram account"
            if used and int(used_by or 0) != int(telegram_id):
                return False, "This key has already been used"
            if not used:
                cur.execute("UPDATE access_keys SET used=1, used_by=%s WHERE access_key=%s AND used=0",
                            (int(telegram_id), key))
            return True, "Permanent access activated"
