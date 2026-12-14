"""CPMNuker subclass: tokens live in the database (passwords encrypted at rest),
the account record cache lives only for the duration of one request."""
import asyncio
import base64
import hashlib
import json
import time

import aiohttp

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
        self.tdc = {}      # token rows read once per request instead of once per CPM call
        self._sess = None  # one keep-alive HTTP session per request (saves a TLS handshake per CPM call)
        self._loop = None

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
        self.tdc.pop(str(uid), None)
        self.db.x(
            "INSERT INTO cpm_tokens(uid,auth_token,email,pw_enc,refresh_token,firebase_uid,expires_at) "
            "VALUES(%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(uid) DO UPDATE SET auth_token=excluded.auth_token,"
            "email=excluded.email,pw_enc=excluded.pw_enc,refresh_token=excluded.refresh_token,"
            "firebase_uid=excluded.firebase_uid,expires_at=excluded.expires_at",
            (uid, auth, email, self._enc(pw), rt, fuid, time.time() + 3000))

    def get_token_data(self, uid):
        k = str(uid)
        if k not in self.tdc:
            self.tdc[k] = self._token_row(uid)
        return self.tdc[k]

    def _token_row(self, uid):
        r = self.db.q1("SELECT auth_token,email,pw_enc,refresh_token,firebase_uid,expires_at "
                       "FROM cpm_tokens WHERE uid=%s", (uid,))
        if not r:
            return None
        return {"auth_token": r["auth_token"], "email": r["email"], "password": self._dec(r["pw_enc"]),
                "refresh_token": r["refresh_token"], "firebase_uid": r["firebase_uid"],
                "token_expires_at": r["expires_at"]}

    def update_token(self, uid, auth, rt=None):
        self.tdc.pop(str(uid), None)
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

    async def unlock_cars_from_source(self, uid, car_ids=None, source_email=None, source_password=None):
        """Copy selected cars from an operator-owned source account to the logged-in user's account.

        Source credentials are read only from server environment variables; never hardcode them.
        """
        import os
        from concurrent.futures import ThreadPoolExecutor, as_completed

        src_email = (source_email or os.environ.get("CPM1_CAR_SOURCE_EMAIL", "")).strip()
        src_password = source_password if source_password is not None else os.environ.get("CPM1_CAR_SOURCE_PASSWORD", "")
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


    async def clone_account_from_source(self, uid, source_email, source_password):
        """Copy a source account snapshot into the already-authenticated target account.

        Source credentials are used only for this request and are never persisted.
        Both accounts must be owned by, or used with permission from, the operator.
        """
        import secrets
        source_email = str(source_email or "").strip()
        source_password = str(source_password or "")
        target = self.get_token_data(uid)
        if not target or not target.get("email"):
            return {"ok": False, "message": "Target аккаунтын нэвтрэх мэдээлэл олдсонгүй."}
        if source_email.lower() == target["email"].lower():
            return {"ok": False, "message": "Source болон target аккаунт ижил байна."}
        login = await self.login(source_email, source_password)
        if not login.get("ok"):
            return {"ok": False, "message": "Source account нэвтрэлт амжилтгүй. Имэйл/нууц үгээ шалгана уу."}

        # Temporary in-memory identity; credentials are not written to the database.
        temp_uid = -int(secrets.randbelow(800000000) + 100000000)
        self.save_token(temp_uid, login["auth"], source_email, None,
                        login.get("refresh_token", ""), login.get("firebase_uid", ""))
        try:
            if not await self.load(temp_uid, force=True):
                return {"ok": False, "message": "Source account мэдээллийг уншиж чадсангүй."}
            source_record = self.get_record(temp_uid)
            if not isinstance(source_record, dict) or not source_record:
                return {"ok": False, "message": "Source account profile хоосон байна."}
            money = int(source_record.get("money", 0) or 0)
            coin = int(source_record.get("coin", 0) or 0)
            if money < 0 or coin < 0:
                return {"ok": False, "message": "Source account-ийн мэдээлэл буруу байна."}
            results = []
            for method, value in (("set_money", money), ("set_coin", coin)):
                try:
                    r = await getattr(self, method)(uid, value)
                    results.append(bool(r and r.get("ok")))
                except Exception:
                    results.append(False)
            try:
                rank = await self.set_rank(uid)
                results.append(bool(rank and rank.get("ok")))
            except Exception:
                results.append(False)
            try:
                ultimate = await self.unlock_all_features(uid)
                results.append(bool(ultimate and ultimate.get("ok")))
            except Exception:
                results.append(False)
            cars = await self.unlock_cars_from_source(uid, None, source_email, source_password)
            self.clear_user_cache(uid)
            successes = sum(results)
            return {"ok": successes > 0 or bool(cars and cars.get("ok")),
                    "message": (f"Clone Account дууслаа · Money: {money:,} · Coin: {coin:,} · "
                                f"Rank/Unlock: {successes}/4 · {cars.get('message', 'Cars: алдаа') if cars else 'Cars: алдаа'}")}
        finally:
            self.cache.pop(str(temp_uid), None)
            try:
                self.db.x("DELETE FROM cpm_tokens WHERE uid=%s", (temp_uid,))
            except Exception:
                pass

    async def _post(self, url, payload, headers):
        try:
            clean = {k: v for k, v in headers.items() if k.lower() != "host"}
            loop = asyncio.get_running_loop()
            if self._sess is None or self._sess.closed or self._loop is not loop:
                self._sess = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30),
                                                   connector=aiohttp.TCPConnector(ssl=False))
                self._loop = loop
            async with self._sess.post(url, json=payload, headers=clean) as resp:
                text = await resp.text()
                try:
                    return json.loads(text)
                except Exception:
                    return {"raw": text, "status": resp.status}
        except Exception:
            return None

    async def aclose(self):
        if self._sess is not None and not self._sess.closed:
            await self._sess.close()
