"""CPMNuker subclass: tokens live in the database (passwords encrypted at rest),
the account record cache lives only for the duration of one request."""
import base64
import hashlib
import json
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

    async def unlock_cars_from_source(self, uid, car_ids=None):
        """Copy selected cars from an operator-owned source account to the logged-in user's account.

        Source credentials are read only from server environment variables; never hardcode them.
        """
        import os
        from concurrent.futures import ThreadPoolExecutor, as_completed

        src_email = os.environ.get("CPM1_CAR_SOURCE_EMAIL", "").strip()
        src_password = os.environ.get("CPM1_CAR_SOURCE_PASSWORD", "")
        if not src_email or not src_password:
            return {"ok": False, "message": "Unlock Cars тохируулах шаардлагатай: Vercel Environment Variables-д CPM1_CAR_SOURCE_EMAIL болон CPM1_CAR_SOURCE_PASSWORD нэмнэ үү."}

        target = self.get_token_data(uid)
        if not target or not target.get("email"):
            return {"ok": False, "message": "Target аккаунтын нэвтрэх мэдээлэл олдсонгүй. Дахин нэвтэрнэ үү."}
        if src_email.lower() == target["email"].lower():
            return {"ok": False, "message": "Source болон target аккаунт ижил байж болохгүй."}

        source_login = await self.login(src_email, src_password)
        if not source_login.get("ok"):
            return {"ok": False, "message": "Source аккаунтад нэвтэрч чадсангүй. Source account тохиргоог шалгана уу."}

        import cpm_engine as eng
        source_result = eng.cpm1_fetch_cars_v2(source_login["auth"])
        if not source_result.get("success"):
            return {"ok": False, "message": "Source машины жагсаалт авч чадсангүй: " + str(source_result.get("error", "unknown"))[:120]}
        source_cars = source_result.get("cars") or []
        if car_ids:
            wanted = {int(x) for x in car_ids}
            source_cars = [c for c in source_cars if int(c.get("CarID", -1)) in wanted]
        if not source_cars:
            return {"ok": False, "message": "Source аккаунтад сонгосон Car ID олдсонгүй."}

        ok_auth, auth_msg, target_auth = await self.get_auth(uid)
        if not ok_auth:
            return {"ok": False, "message": "Target аккаунтын token шинэчилж чадсангүй: " + str(auth_msg)}
        target_fuid = target.get("firebase_uid") or ""
        source_fuid = source_login.get("firebase_uid") or ""
        if not target_fuid or not source_fuid:
            return {"ok": False, "message": "Firebase UID олдсонгүй."}

        target_result = eng.cpm1_fetch_cars_v2(target_auth)
        if not target_result.get("success"):
            return {"ok": False, "message": "Target машины жагсаалт авч чадсангүй: " + str(target_result.get("error", "unknown"))[:120]}

        cpm_id = eng.cpm1_generate_random_cpm_id()
        prepared = []
        failed_prepare = 0
        for car in source_cars:
            try:
                clone = json.loads(json.dumps(car))
                clone = eng.cpm1_replace_uid_in_value(clone, source_fuid, target_fuid)
                prepared.append(eng.cpm1_prepare_car(clone, cpm_id))
            except Exception:
                failed_prepare += 1
        if not prepared:
            return {"ok": False, "message": "Сонгосон машинуудыг бэлтгэж чадсангүй."}

        merged = eng.cpm1_merge_cars_by_id(target_result.get("cars") or [], prepared)
        entries = eng.cpm1_build_car_entries(merged, cpm_id)
        sparse = eng.cpm1_entries_to_sparse(entries)
        status_record = {"carIDnStatus": {
            "carGeneratedIDs": ["" if v is None else str(v) for v in sparse["carGeneratedIDs"]],
            "carStatus": [0 if v is None else int(v) for v in sparse["carStatus"]],
        }}
        saved_status, status_msg = await self._send(target_auth, status_record, target_fuid,
                                                    original=None, force_fields={"carIDnStatus"})
        if not saved_status:
            return {"ok": False, "message": "Машины эрхийн жагсаалт хадгалж чадсангүй: " + str(status_msg)[:140]}

        def save_one(car):
            return eng.cpm1_save_car_encrypted_v2(target_auth, car, target_fuid, retries=2)

        saved = 0
        errors = 0
        with ThreadPoolExecutor(max_workers=8) as pool:
            futures = [pool.submit(save_one, car) for car in prepared]
            for future in as_completed(futures):
                try:
                    if future.result().get("success"):
                        saved += 1
                    else:
                        errors += 1
                except Exception:
                    errors += 1

        self.clear_user_cache(uid)
        if saved:
            return {"ok": True, "message": f"Unlock Cars дууслаа: {saved}/{len(prepared)} машин нэмэгдлээ." + (f" Бэлтгэх алдаа: {failed_prepare}, хадгалах алдаа: {errors}." if failed_prepare or errors else "")}
        return {"ok": False, "message": f"Машин хадгалж чадсангүй. Нийт {len(prepared)}, алдаа {errors}."}
