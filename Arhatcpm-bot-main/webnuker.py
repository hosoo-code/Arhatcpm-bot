"""CPMNuker subclass: tokens live in the database (passwords encrypted at rest),
the account record cache lives only for the duration of one request."""
import base64
import hashlib
import time

from cryptography.fernet import Fernet, InvalidToken

import cpm_engine as eng


def make_fernet(secret):
    key = base64.urlsafe_b64encode(hashlib.sha256(("arhat-cpm-pw|" + secret).encode()).digest())
    return Fernet(key)


class WebNuker(eng.CPMNuker):
    def __init__(self, db, fernet):
        # Deliberately NOT calling the parent __init__ (it creates a local sqlite file).
        self.db = db
        self.f = fernet
        self.cache = {}

    def clear_user_cache(self, uid):
        self.cache.pop(str(uid), None)

    def _enc(self, pw):
        return self.f.encrypt(pw.encode("utf-8")).decode("ascii") if pw else None

    def _dec(self, token):
        if not token:
            return None
        try:
            return self.f.decrypt(token.encode("ascii")).decode("utf-8")
        except (InvalidToken, ValueError):
            return None

    def save_token(self, uid, auth, email, pw=None, rt=None, fuid=None):
        self.db.x(
            "INSERT INTO cpm_tokens(uid,auth_token,email,pw_enc,refresh_token,firebase_uid,expires_at) "
            "VALUES(%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(uid) DO UPDATE SET auth_token=excluded.auth_token,"
            "email=excluded.email,pw_enc=excluded.pw_enc,refresh_token=excluded.refresh_token,"
            "firebase_uid=excluded.firebase_uid,expires_at=excluded.expires_at",
            (uid, auth, email, self._enc(pw), rt, fuid, time.time() + 3000))

    def get_token_data(self, uid):
        r = self.db.q1("SELECT auth_token,email,pw_enc,refresh_token,firebase_uid,expires_at "
                       "FROM cpm_tokens WHERE uid=%s", (uid,))
        if not r:
            return None
        return {"auth_token": r["auth_token"], "email": r["email"], "password": self._dec(r["pw_enc"]),
                "refresh_token": r["refresh_token"], "firebase_uid": r["firebase_uid"],
                "token_expires_at": r["expires_at"]}

    def update_token(self, uid, auth, rt=None):
        if rt:
            self.db.x("UPDATE cpm_tokens SET auth_token=%s,refresh_token=%s,expires_at=%s WHERE uid=%s",
                      (auth, rt, time.time() + 3000, uid))
        else:
            self.db.x("UPDATE cpm_tokens SET auth_token=%s,expires_at=%s WHERE uid=%s",
                      (auth, time.time() + 3000, uid))

    def get_record(self, uid, email=None):
        return self.cache.get(str(uid), {})

    def set_record(self, uid, data, email=None):
        self.cache[str(uid)] = data
