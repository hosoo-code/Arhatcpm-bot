"""Tiny portable DB layer: PostgreSQL (psycopg 3) in production, SQLite for local tests.
All SQL uses %s placeholders; they are converted for SQLite."""
import os
import sqlite3
import threading
import time
from contextlib import contextmanager

try:
    import psycopg
    from psycopg.rows import dict_row
except ImportError:  # local tests without psycopg
    psycopg = None
    dict_row = None

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS users(
        uid BIGINT PRIMARY KEY, email TEXT, firebase_uid TEXT, name TEXT,
        free INTEGER NOT NULL DEFAULT 0, banned INTEGER NOT NULL DEFAULT 0,
        created_at BIGINT NOT NULL, last_login BIGINT, sess_after BIGINT NOT NULL DEFAULT 0)""",
    """CREATE TABLE IF NOT EXISTS cpm_tokens(
        uid BIGINT PRIMARY KEY, auth_token TEXT, email TEXT, pw_enc TEXT,
        refresh_token TEXT, firebase_uid TEXT, expires_at DOUBLE PRECISION)""",
    """CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS service_prices(service TEXT PRIMARY KEY, price BIGINT NOT NULL DEFAULT 0)""",
    """CREATE TABLE IF NOT EXISTS coin_packs(
        id TEXT PRIMARY KEY, sort INTEGER NOT NULL, price BIGINT NOT NULL,
        coins BIGINT NOT NULL, money BIGINT NOT NULL DEFAULT 0, active INTEGER NOT NULL DEFAULT 1)""",
    """CREATE TABLE IF NOT EXISTS credits(
        uid BIGINT NOT NULL, service TEXT NOT NULL, n INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY(uid, service))""",
    """CREATE TABLE IF NOT EXISTS access_keys(
        access_key TEXT PRIMARY KEY, created_at BIGINT NOT NULL,
        used_by BIGINT, used_at BIGINT, max_uses INTEGER DEFAULT 1)""",
    """CREATE TABLE IF NOT EXISTS key_uses(
        access_key TEXT NOT NULL, uid BIGINT NOT NULL, ts BIGINT NOT NULL,
        PRIMARY KEY(access_key, uid))""",
    """CREATE TABLE IF NOT EXISTS orders(
        id TEXT PRIMARY KEY, uid BIGINT NOT NULL, kind TEXT NOT NULL, item TEXT NOT NULL,
        amount BIGINT NOT NULL, status TEXT NOT NULL, pi_id TEXT, url TEXT,
        payload TEXT NOT NULL DEFAULT '{}', error TEXT, lease BIGINT,
        created_at BIGINT NOT NULL, paid_at BIGINT, pay_data TEXT)""",
    """CREATE TABLE IF NOT EXISTS webhook_events(event_id TEXT PRIMARY KEY, received_at BIGINT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS attempts(ip TEXT NOT NULL, ts BIGINT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS audit(ts BIGINT NOT NULL, uid BIGINT, action TEXT NOT NULL, detail TEXT)""",
]

# Indexes for the hot lookups (rate limiting, order polling, webhook, admin lists).
INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_attempts_ip_ts ON attempts(ip, ts)",
    "CREATE INDEX IF NOT EXISTS idx_orders_uid ON orders(uid, created_at)",
    "CREATE INDEX IF NOT EXISTS idx_orders_pi ON orders(pi_id)",
    "CREATE INDEX IF NOT EXISTS idx_orders_created ON orders(created_at)",
    "CREATE INDEX IF NOT EXISTS idx_users_login ON users(last_login)",
]

# Bump when SCHEMA / migrations change. init() is skipped entirely when the DB already has this version,
# which removes ~20 DDL / information_schema round trips from every serverless cold start.
SCHEMA_VERSION = "3"
IDLE_PING_AFTER = 20  # seconds; idle pooled connections are verified before reuse

DEFAULT_PACKS = [
    ("p01", 1, 4500, 10000, 0),
    ("p02", 2, 6500, 20000, 0),
    ("p03", 3, 8500, 30000, 0),
    ("p04", 4, 10000, 40000, 0),
    ("p05", 5, 12000, 60000, 0),
    ("p06", 6, 14000, 200000, 0),
    ("p07", 7, 16000, 300000, 0),
    ("p08", 8, 18000, 400000, 0),
    ("p09", 9, 20000, 500000, 50000000),
]


class Conn:
    def __init__(self, raw, is_sqlite):
        self.raw = raw
        self.is_sqlite = is_sqlite

    def execute(self, sql, params=()):
        if self.is_sqlite:
            sql = sql.replace("%s", "?")
        cur = self.raw.execute(sql, tuple(params))
        rows = [dict(r) for r in cur.fetchall()] if cur.description else []
        return rows, cur.rowcount


class DB:
    def __init__(self, url):
        self.url = url
        self._local = threading.local()
        self.is_sqlite = url.startswith("sqlite:")
        if not self.is_sqlite and psycopg is None:
            raise RuntimeError("psycopg is not installed")

    def _connect(self):
        if self.is_sqlite:
            path = self.url.split("sqlite:///", 1)[1] or ":memory:"
            raw = sqlite3.connect(path, timeout=20, isolation_level=None)
            raw.row_factory = sqlite3.Row
            return Conn(raw, True)
        raw = psycopg.connect(self.url, autocommit=True, row_factory=dict_row, connect_timeout=15,
                             prepare_threshold=None)  # safe behind pgbouncer/pooler
        return Conn(raw, False)

    def _pooled(self):
        """One long-lived connection per thread (warm serverless instance / gunicorn worker).
        Opening a TLS connection to Postgres for *every* query was the biggest latency cost."""
        c = getattr(self._local, "c", None)
        now = time.time()
        if c is not None:
            if c.raw.closed or c.raw.info.transaction_status != 0:
                self._drop(c)
                c = None
            elif now - self._local.last > IDLE_PING_AFTER:
                try:  # cheap liveness check instead of blindly retrying a possibly non-idempotent statement
                    c.raw.execute("SELECT 1")
                except Exception:
                    self._drop(c)
                    c = None
        if c is None:
            c = self._connect()
            self._local.c = c
        self._local.last = now
        return c

    def _drop(self, c):
        self._local.c = None
        try:
            c.raw.close()
        except Exception:
            pass

    @contextmanager
    def conn(self):
        """Connection for plain statements. SQLite stays per-call; Postgres is reused."""
        if self.is_sqlite:
            c = self._connect()
            try:
                yield c
            finally:
                c.raw.close()
            return
        c = self._pooled()
        try:
            yield c
        except Exception as e:
            if psycopg is not None and isinstance(e, (psycopg.OperationalError, psycopg.InterfaceError)):
                self._drop(c)
            raise

    @contextmanager
    def fresh(self):
        """Dedicated connection (used for explicit transactions)."""
        c = self._connect()
        try:
            yield c
        finally:
            c.raw.close()

    def q(self, sql, params=()):
        with self.conn() as c:
            return c.execute(sql, params)[0]

    def q1(self, sql, params=()):
        rows = self.q(sql, params)
        return rows[0] if rows else None

    def x(self, sql, params=()):
        with self.conn() as c:
            return c.execute(sql, params)[1]

    @contextmanager
    def tx(self):
        with self.fresh() as c:
            c.execute("BEGIN IMMEDIATE" if c.is_sqlite else "BEGIN")
            try:
                yield c
            except BaseException:
                c.execute("ROLLBACK")
                raise
            else:
                c.execute("COMMIT")

    def _schema_current(self):
        try:
            r = self.q1("SELECT v FROM schema_meta WHERE k='schema_v'")
            return bool(r) and r["v"] == SCHEMA_VERSION
        except Exception:
            return False

    def init(self):
        if self._schema_current():
            return
        with self.fresh() as c:
            for s in SCHEMA:
                c.execute(s)
            c.execute("CREATE TABLE IF NOT EXISTS schema_meta(k TEXT PRIMARY KEY, v TEXT NOT NULL)")
            if not self.is_sqlite:
                c.execute("ALTER TABLE access_keys ADD COLUMN IF NOT EXISTS used_at BIGINT")
                c.execute("ALTER TABLE access_keys ADD COLUMN IF NOT EXISTS max_uses INTEGER DEFAULT 1")
                c.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS free INTEGER NOT NULL DEFAULT 0")
                c.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS banned INTEGER NOT NULL DEFAULT 0")
                c.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS last_login BIGINT")
                c.execute("ALTER TABLE orders ADD COLUMN IF NOT EXISTS uid BIGINT")
                c.execute("ALTER TABLE orders ADD COLUMN IF NOT EXISTS kind TEXT")
                c.execute("ALTER TABLE orders ADD COLUMN IF NOT EXISTS item TEXT")
                c.execute("ALTER TABLE orders ADD COLUMN IF NOT EXISTS amount BIGINT")
                c.execute("ALTER TABLE orders ADD COLUMN IF NOT EXISTS status TEXT")
                c.execute("ALTER TABLE orders ADD COLUMN IF NOT EXISTS pi_id TEXT")
                c.execute("ALTER TABLE orders ADD COLUMN IF NOT EXISTS url TEXT")
                c.execute("ALTER TABLE orders ADD COLUMN IF NOT EXISTS payload TEXT NOT NULL DEFAULT '{}'")
                c.execute("ALTER TABLE orders ADD COLUMN IF NOT EXISTS error TEXT")
                c.execute("ALTER TABLE orders ADD COLUMN IF NOT EXISTS lease BIGINT")
                c.execute("ALTER TABLE orders ADD COLUMN IF NOT EXISTS created_at BIGINT")
                c.execute("ALTER TABLE orders ADD COLUMN IF NOT EXISTS paid_at BIGINT")
                c.execute("ALTER TABLE orders ADD COLUMN IF NOT EXISTS pay_data TEXT")
                c.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS sess_after BIGINT NOT NULL DEFAULT 0")
                nn_rows, _ = c.execute(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_schema = 'public' AND table_name = 'access_keys' "
                    "AND is_nullable = 'NO' AND column_name <> 'access_key'"
                )
                for tbl, keep_cols in [
                    ("access_keys", ("access_key",)),
                    ("orders", ("id",)),
                    ("users", ("uid",)),
                ]:
                    nn_rows, _ = c.execute(
                        "SELECT column_name FROM information_schema.columns "
                        f"WHERE table_schema = 'public' AND table_name = '{tbl}' "
                        "AND is_nullable = 'NO'"
                    )
                    for row in nn_rows:
                        col = str(row["column_name"])
                        if col in keep_cols:
                            continue
                        safe_col = col.replace('"', '""')
                        c.execute(f'ALTER TABLE "{tbl}" ALTER COLUMN "{safe_col}" DROP NOT NULL')
            n = c.execute("SELECT COUNT(*) AS n FROM coin_packs")[0][0]["n"]
            if int(n) == 0:
                for pid, sort, price, coins, money in DEFAULT_PACKS:
                    c.execute("INSERT INTO coin_packs(id,sort,price,coins,money,active) VALUES(%s,%s,%s,%s,%s,1) "
                              "ON CONFLICT(id) DO NOTHING", (pid, sort, price, coins, money))
            # keys redeemed before multi-account support count as one use by their original account
            c.execute("INSERT INTO key_uses(access_key,uid,ts) SELECT access_key,used_by,COALESCE(used_at,0) "
                      "FROM access_keys WHERE used_by IS NOT NULL ON CONFLICT DO NOTHING")
            for ix in INDEXES:
                try:  # an old table with a different layout must never break startup
                    c.execute(ix)
                except Exception:
                    pass
            try:
                c.execute("INSERT INTO schema_meta(k,v) VALUES('schema_v',%s) ON CONFLICT(k) DO UPDATE SET v=excluded.v",
                          (SCHEMA_VERSION,))
            except Exception:
                pass

    def audit(self, uid, action, detail=""):
        try:
            self.x("INSERT INTO audit(ts,uid,action,detail) VALUES(%s,%s,%s,%s)",
                   (int(time.time()), uid, action, str(detail)[:400]))
        except Exception:
            pass
