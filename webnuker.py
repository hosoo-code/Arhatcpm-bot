"""CPMNuker subclass: tokens live in the database (passwords encrypted at rest),
the account record cache lives only for the duration of one request."""
import asyncio
import base64
import hashlib
import json
import time
from copy import deepcopy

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

    # ------------------------------------------------------------------ Cpmzone extended features
    @staticmethod
    def _decode_car_ints(val):
        if isinstance(val, list):
            out = []
            for x in val:
                try:
                    out.append(int(x))
                except Exception:
                    out.append(0)
            return out
        if not val or not isinstance(val, str):
            return []
        import base64 as _b64, brotli as _br, struct as _st, zlib as _zl
        try:
            raw = _b64.b64decode(val)
        except Exception:
            return []
        buf = None
        try:
            buf = _br.decompress(raw)
        except Exception:
            try:
                buf = _zl.decompress(raw, _zl.MAX_WBITS | 16)
            except Exception:
                buf = raw
        if not buf or len(buf) < 4:
            return []
        count = _st.unpack_from("<i", buf, 0)[0]
        if count <= 0 or count > 20000:
            return []
        out = []
        pos = 4
        for _ in range(count):
            if pos + 4 > len(buf):
                break
            out.append(_st.unpack_from("<i", buf, pos)[0])
            pos += 4
        return out

    @staticmethod
    def _decode_car_floats(val):
        if isinstance(val, list):
            out = []
            for x in val:
                try:
                    out.append(float(x))
                except Exception:
                    out.append(0.0)
            return out
        if not val or not isinstance(val, str):
            return []
        import base64 as _b64, brotli as _br, struct as _st, zlib as _zl
        try:
            raw = _b64.b64decode(val)
        except Exception:
            return []
        try:
            buf = _br.decompress(raw)
        except Exception:
            try:
                buf = _zl.decompress(raw, _zl.MAX_WBITS | 16)
            except Exception:
                buf = raw
        if not buf or len(buf) < 4:
            return []
        count = _st.unpack_from("<i", buf, 0)[0]
        if count <= 0 or count > 20000:
            return []
        out = []
        pos = 4
        for _ in range(count):
            if pos + 4 > len(buf):
                break
            out.append(_st.unpack_from("<f", buf, pos)[0])
            pos += 4
        return out

    @staticmethod
    def _rainbow_tag(raw_text, upper=False):
        colors = ("FF0000", "FF7F00", "FFFF00", "00FF00", "00BFFF", "4B0082", "FF00FF")
        clean = "".join(ch for ch in str(raw_text or "").strip() if ch.isprintable() and ch not in "[]")
        if upper:
            clean = clean.upper()
        if not clean:
            return None, "Текстээ оруулна уу."
        if len(clean) > 20:
            return None, "Хамгийн ихдээ 20 тэмдэгт байна."
        return "".join("[%s]%s" % (colors[i % len(colors)], ch) for i, ch in enumerate(clean)), None

    async def set_rainbow_name(self, uid, text):
        tagged, err = self._rainbow_tag(text, upper=False)
        if err:
            return {"ok": False, "message": err}
        await self.load(uid, force=True)
        data = deepcopy(self.get_record(uid))
        if not data or data.get("Name") is None:
            return {"ok": False, "message": "Аккаунтын мэдээлэл ачаалж чадсангүй."}
        data["Name"] = tagged
        res = await self._save(uid, data, force_fields={"Name"})
        if res.get("ok"):
            return {"ok": True, "message": "Солонгон нэр амжилттай солигдлоо!"}
        return res

    async def set_rainbow_id(self, uid, text):
        tagged, err = self._rainbow_tag(text, upper=True)
        if err:
            return {"ok": False, "message": err}
        await self.load(uid, force=True)
        data = deepcopy(self.get_record(uid))
        if not data or data.get("Name") is None:
            return {"ok": False, "message": "Аккаунтын мэдээлэл ачаалж чадсангүй."}
        data["localID"] = tagged
        res = await self._save(uid, data, force_fields={"localID"})
        if res.get("ok"):
            return {"ok": True, "message": "Солонгон ID амжилттай солигдлоо!"}
        return res

    async def unlock_all_clothes(self, uid):
        import json as _json
        from pathlib import Path as _Path
        cat_path = _Path(__file__).resolve().parent / "clothes.json"
        if not cat_path.exists():
            return {"ok": False, "message": "clothes.json олдсонгүй."}
        try:
            catalog = _json.loads(cat_path.read_text(encoding="utf-8"))
        except Exception as e:
            return {"ok": False, "message": "clothes.json алдаа: %s" % str(e)[:80]}
        slots = ["hair", "face", "beard", "cap", "mask", "top", "gloves", "bag", "pants", "shoes", "glasses"]
        await self.load(uid, force=True)
        data = deepcopy(self.get_record(uid))
        if not data or data.get("Name") is None:
            return {"ok": False, "message": "Аккаунтын мэдээлэл ачаалж чадсангүй."}

        def _merge_eq(existing, cat_part, gender):
            existing = existing if isinstance(existing, dict) else {}
            cat_part = cat_part if isinstance(cat_part, dict) else {}
            raw_sel = existing.get("SelectedEquipments") if isinstance(existing.get("SelectedEquipments"), list) else []
            sel = []
            for x in raw_sel[:11]:
                try:
                    sel.append(int(x))
                except Exception:
                    sel.append(-1)
            while len(sel) < 11:
                sel.append(-1)
            eq = {"Gender": gender, "SelectedEquipments": sel[:11]}
            count = 0
            for s in slots:
                cur_vals = existing.get(s) if isinstance(existing.get(s), list) else []
                add_vals = cat_part.get(s) if isinstance(cat_part.get(s), list) else []
                out_set = set()
                for x in (list(cur_vals) + list(add_vals)):
                    try:
                        iv = int(x)
                    except Exception:
                        continue
                    if iv >= 0:
                        out_set.add(iv)
                merged = sorted(out_set)
                eq[s] = merged
                count += len(merged)
            return eq, count

        eq_m, cnt_m = _merge_eq(data.get("personEquipmentsMale"), catalog.get("male") or catalog.get("personEquipmentsMale"), 0)
        eq_f, cnt_f = _merge_eq(data.get("personEquipmentsFemale"), catalog.get("female") or catalog.get("personEquipmentsFemale"), 1)
        data["personEquipmentsMale"] = eq_m
        data["personEquipmentsFemale"] = eq_f
        res = await self._save(uid, data, force_fields={"personEquipmentsMale", "personEquipmentsFemale"})
        if res.get("ok"):
            return {"ok": True, "message": "Бүх хувцас нээгдлээ (эрэгтэй ~%s, эмэгтэй ~%s). Тоглоомоо дахин нээнэ үү." % (cnt_m, cnt_f)}
        return res

    async def inject_plates(self, uid):
        import json as _json
        from pathlib import Path as _Path
        p_path = _Path(__file__).resolve().parent / "plates.json"
        if not p_path.exists():
            return {"ok": False, "message": "plates.json олдсонгүй."}
        try:
            raw = _json.loads(p_path.read_text(encoding="utf-8"))
        except Exception as e:
            return {"ok": False, "message": "plates.json алдаа: %s" % str(e)[:80]}
        src_plates = raw if isinstance(raw, list) else (raw.get("allPlates") or [] if isinstance(raw, dict) else [])
        norm = []
        for p in src_plates:
            if not isinstance(p, dict):
                continue
            vinyls = []
            for v in p.get("vinyls") or []:
                if not isinstance(v, dict):
                    continue
                vinyls.append({
                    "vectors": v.get("vectors") or [],
                    "v": v.get("v") or [],
                    "floats": v.get("floats") or [],
                    "text": str(v.get("text") or ""),
                })
            norm.append({
                "plateId": int(p.get("plateId") or 0),
                "frontCarId": int(p.get("frontCarId") or 0),
                "rearCarId": int(p.get("rearCarId") or 0),
                "vinyls": vinyls,
            })
        if not norm:
            return {"ok": False, "message": "plates.json хоосон байна."}
        await self.load(uid, force=True)
        data = deepcopy(self.get_record(uid))
        if not data or data.get("Name") is None:
            return {"ok": False, "message": "Аккаунтын мэдээлэл ачаалж чадсангүй."}
        existing = (data.get("platesData") or {}).get("allPlates") or []
        by_id = {}
        for p in list(existing) + norm:
            if isinstance(p, dict):
                by_id[int(p.get("plateId") or 0)] = p
        data["platesData"] = {"allPlates": [by_id[k] for k in sorted(by_id.keys())]}
        res = await self._save(uid, data, force_fields={"platesData"})
        if res.get("ok"):
            return {"ok": True, "message": "%s дугаар (plates) амжилттай нэмэгдлээ!" % len(norm)}
        return res

    async def unlock_siren(self, uid, car_id=None):
        import asyncio as _asyncio
        from concurrent.futures import ThreadPoolExecutor, as_completed
        ok, msg, auth = await self.get_auth(uid)
        if not ok:
            return {"ok": False, "message": msg}
        td = self.get_token_data(uid) or {}
        fuid = td.get("firebase_uid", "")
        if not fuid:
            return {"ok": False, "message": "Firebase UID олдсонгүй."}
        fr = await _asyncio.to_thread(eng.cpm1_fetch_cars_v2, auth)
        if not fr.get("success"):
            return {"ok": False, "message": "Машины жагсаалт авч чадсангүй: %s" % fr.get("error", "")}
        cars = fr.get("cars") or []
        if car_id is not None:
            cars = [c for c in cars if int(c.get("CarID", -1)) == int(car_id)]
        if not cars:
            return {"ok": False, "message": "Тохирох машин олдсонгүй."}

        modified = []
        for car in cars:
            c = deepcopy(car)
            floats = self._decode_car_floats(c.get("floats"))
            while len(floats) < 1:
                floats.append(0.0)
            floats[0] = 1.0
            c["floats"] = floats
            modified.append(c)

        def _save_one(c):
            return eng.cpm1_save_car_encrypted_v2(auth, c, fuid, retries=2)

        def _save_all():
            ok_cnt = 0
            with ThreadPoolExecutor(max_workers=8) as ex:
                futs = [ex.submit(_save_one, c) for c in modified]
                for fut in as_completed(futs):
                    r = fut.result()
                    if r.get("success"):
                        ok_cnt += 1
            return ok_cnt

        done = await _asyncio.to_thread(_save_all)
        return {"ok": done > 0, "message": "Siren нээгдлээ: %s/%s машин" % (done, len(modified))}

    async def remove_bumpers(self, uid, car_id=None, side="both"):
        import asyncio as _asyncio
        from concurrent.futures import ThreadPoolExecutor, as_completed
        front = side in ("both", "front")
        rear = side in ("both", "rear")
        ok, msg, auth = await self.get_auth(uid)
        if not ok:
            return {"ok": False, "message": msg}
        td = self.get_token_data(uid) or {}
        fuid = td.get("firebase_uid", "")
        if not fuid:
            return {"ok": False, "message": "Firebase UID олдсонгүй."}
        fr = await _asyncio.to_thread(eng.cpm1_fetch_cars_v2, auth)
        if not fr.get("success"):
            return {"ok": False, "message": "Машины жагсаалт авч чадсангүй: %s" % fr.get("error", "")}
        cars = fr.get("cars") or []
        if car_id is not None:
            cars = [c for c in cars if int(c.get("CarID", -1)) == int(car_id)]
        if not cars:
            return {"ok": False, "message": "Тохирох машин олдсонгүй."}

        modified = []
        for car in cars:
            c = deepcopy(car)
            tti = self._decode_car_ints(c.get("typeToInstall"))
            while len(tti) < 5:
                tti.append(-2)
            if front:
                tti[3] = -1
            if rear:
                tti[4] = -1
            c["typeToInstall"] = tti
            modified.append(c)

        def _save_one(c):
            return eng.cpm1_save_car_encrypted_v2(auth, c, fuid, retries=2)

        def _save_all():
            ok_cnt = 0
            with ThreadPoolExecutor(max_workers=8) as ex:
                futs = [ex.submit(_save_one, c) for c in modified]
                for fut in as_completed(futs):
                    r = fut.result()
                    if r.get("success"):
                        ok_cnt += 1
            return ok_cnt

        done = await _asyncio.to_thread(_save_all)
        lbl = {"both": "урд+хойд", "front": "урд", "rear": "хойд"}.get(side, side)
        return {"ok": done > 0, "message": "Бампер (%s) авагдлаа: %s/%s машин" % (lbl, done, len(modified))}

    async def transfer_vinyl(self, uid, source_email, source_password, car_id=None):
        import asyncio as _asyncio
        from concurrent.futures import ThreadPoolExecutor, as_completed
        ok, msg, tgt_auth = await self.get_auth(uid)
        if not ok:
            return {"ok": False, "message": msg}
        td = self.get_token_data(uid) or {}
        tgt_fuid = td.get("firebase_uid", "")
        if not tgt_fuid:
            return {"ok": False, "message": "Target Firebase UID олдсонгүй."}
        src_lr = await self.login(source_email, source_password)
        if not src_lr.get("ok"):
            return {"ok": False, "message": "Source аккаунт руу нэвтэрч чадсангүй."}
        src_auth = src_lr["auth"]
        src_fr = await _asyncio.to_thread(eng.cpm1_fetch_cars_v2, src_auth)
        tgt_fr = await _asyncio.to_thread(eng.cpm1_fetch_cars_v2, tgt_auth)
        if not src_fr.get("success") or not tgt_fr.get("success"):
            return {"ok": False, "message": "Машины жагсаалт авч чадсангүй."}
        src_by = {int(c.get("CarID", -1)): c for c in (src_fr.get("cars") or []) if isinstance(c, dict)}
        tgt_by = {int(c.get("CarID", -1)): c for c in (tgt_fr.get("cars") or []) if isinstance(c, dict)}

        if car_id is not None:
            want = [int(car_id)] if (int(car_id) in src_by and int(car_id) in tgt_by) else []
        else:
            want = sorted(set(src_by.keys()) & set(tgt_by.keys()))
        want = [cid for cid in want if cid >= 0]
        if not want:
            return {"ok": False, "message": "Ижил CarID-тай машин олдсонгүй."}

        prepared = []
        for cid in want:
            sc = src_by[cid]
            tc = deepcopy(tgt_by[cid])
            for key in ("Vynils", "WindowVinyls", "vynils", "windowVinyls", "vectors", "Vectors"):
                if key in sc and sc[key] is not None:
                    tc[key] = deepcopy(sc[key])
            if "Vynils" not in tc and "vynils" in tc:
                tc["Vynils"] = tc.pop("vynils")
            if "WindowVinyls" not in tc and "windowVinyls" in tc:
                tc["WindowVinyls"] = tc.pop("windowVinyls")
            for k in ("CarID", "carGeneratedID", "UniqueID", "uniqueId"):
                if k in tgt_by[cid]:
                    tc[k] = tgt_by[cid][k]
            prepared.append(eng.cpm1_normalize_car_physics(tc))

        def _save_one(c):
            return eng.cpm1_save_car_encrypted_v2(tgt_auth, c, tgt_fuid, retries=2)

        def _save_all():
            ok_cnt = 0
            with ThreadPoolExecutor(max_workers=8) as ex:
                futs = [ex.submit(_save_one, c) for c in prepared]
                for fut in as_completed(futs):
                    r = fut.result()
                    if r.get("success"):
                        ok_cnt += 1
            return ok_cnt

        done = await _asyncio.to_thread(_save_all)
        return {"ok": done > 0, "message": "Vinyl хуулагдлаа: %s/%s машин" % (done, len(prepared))}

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
