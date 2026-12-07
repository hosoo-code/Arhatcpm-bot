# -*- coding: utf-8 -*-

"""
☠️☠️☠️ ARHATcpm MONGOLIAN - CPM1 + CPM2 ULTIMATE ☠️☠️☠️
MERGED & UPGRADED - High-speed multi-threaded cloning, car unlocking, and account automation.
"""

import requests
import time
import json
import telebot
import random
import base64
import sys
import os
import string
import struct
import brotli
import hashlib
import zlib
import sqlite3
import asyncio
import aiohttp
import threading
import re
import math
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from copy import deepcopy
from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime, timedelta
from telebot import types
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ═══════════════════════════════════════════════════════════
# 🌐 FLASK WEB SERVER FOR RENDER DEPLOYMENT
# ═══════════════════════════════════════════════════════════

from flask import Flask, jsonify
app = Flask(__name__)

@app.route('/')
def home():
    return jsonify({
        "status": "online",
        "bot": "Arhat cpm bot Mongolia 🇲🇳",
        "version": "2.0.0",
        "uptime": "running"
    })

@app.route('/health')
def health():
    return jsonify({"status": "healthy"})

# ═══════════════════════════════════════════════════════════
# 🔑 TOKENS & CONFIGURATION
# ═══════════════════════════════════════════════════════════
BOT_TOKEN = "9055161759:AAHx1DrjAxxZYMS2WNnLbpXz-fiXs-Jd2nk"
bot = telebot.TeleBot(BOT_TOKEN, threaded=True, num_threads=12)
OWNER_ID = 7069407872

ADMIN_IDS = [7069407872]
NORMAL_KEYS = {
    "HOSOO0625@853305112010": {"used": False, "user_id": None},
}
CHANNEL_ID = "@ar_legendscpm_pakistan"
CHANNEL_LINK = "https://t.me/ar_legendscpm_pakistan"
GROUP_ID = "@ar_legendscpm_official"
GROUP_LINK = "https://t.me/ar_legendscpm_official"

SOURCE_ACCOUNT = ("cpm_vcbqouhp1623@arlegends.com", "qXLLZffGLOu")

DOMAIN_NAME = "@arlegends.com"
EMAIL_PREFIX = "cpm_"
COOLDOWN_SECONDS = 30 * 60

# ═══════════════════════════════════════════════════════════
# 📡 API SETTINGS & ENDPOINTS
# ═══════════════════════════════════════════════════════════

FK = "AIzaSyBW1ZbMiUeDZHYUO2bY8Bfnf5rRgrQGPTM"
LOAD_URL = "https://europe-west1-cp-multiplayer.cloudfunctions.net/GetPlayerRecords3"
SAVE_URL = "https://europe-west1-cp-multiplayer.cloudfunctions.net/SavePlayerRecordsPartially8"
RANK_URL = "https://us-central1-cp-multiplayer.cloudfunctions.net/SetUserRating5"

CPM_CARS_FETCH_URL = "https://europe-west1-cp-multiplayer.cloudfunctions.net/GetAllCars2"
CPM_CARS_SAVE_URL = "https://europe-west1-cp-multiplayer.cloudfunctions.net/SaveCarsPartially8"

MAX_MONEY = 50_000_000
MAX_COIN = 500_000

GAME_HEADERS = {
    "Accept": "*/*",
    "Accept-Encoding": "gzip",
    "Content-Type": "application/json",
    "User-Agent": "UnityPlayer/2022.3.62f2 (UnityWebRequest/1.0, libcurl/8.10.1-DEV)",
    "X-Unity-Version": "2022.3.62f2",
}

http_session = requests.Session()
adapter = requests.adapters.HTTPAdapter(pool_connections=50, pool_maxsize=50, max_retries=3)
http_session.mount("https://", adapter)

CPM2_API_KEY = 'AIzaSyCQDz9rgjgmvmFkvVfmvr2-7fT4tfrzRRQ'
CPM2_OG_KEY = '320b93f3e7f4410aa52ce24da363ad04'
CPM2_USER_AGENT = 'UnityPlayer/2022.3.62f2 (UnityWebRequest/1.0, libcurl/8.10.1-DEV)'
CPM2_OG_BASE = 'https://cpm-2.ogames.kz/api'
CPM2_KEY_ADD = '12345678'
CPM2_IV_ADD = '01234567'

HAS_CRYPTO = True
HAS_BROTLI = True

CPM_FIELD_NAMES = {
    1: 'CarID', 2: 'dataVersion', 3: 'vectors', 4: 'floats', 5: 'gears',
    6: 'typeToInstall', 7: 'BoughtParts', 8: 'texts', 9: 'flagID',
    10: 'fsoData', 11: 'installedPoliceLights', 12: 'Vynils', 13: 'WindowVinyls',
}

# ═══════════════════════════════════════════════════════════
# 🔑 TRACKING & STATE STORAGE
# ═══════════════════════════════════════════════════════════

KEY_USAGE = {}
KEY_USAGE_COUNT = {}
KEY_USERS_DETAILS = {}
TIME_KEYS = {}
TRIAL_KEYS = {}
FREE_TRIAL_USERS = {}

user_sessions = {}
user_states = {}
banned_users = set()
user_logs = []
total_users = set()
saved_accounts = {}
user_cpm_version = {}

# ═══════════════════════════════════════════════════════════
# 🔐 ENCRYPTION & CORE CRYPTO FUNCTIONS
# ═══════════════════════════════════════════════════════════

def make_xor_key(uid: str) -> bytes:
    chars = list(str(uid or ""))
    if len(chars) >= 9:
        chars[1], chars[8] = chars[8], chars[1]
    if len(chars) >= 3:
        chars.pop(2)
    if len(chars) >= 5:
        chars.append(chars[4])
    key = "".join(chars).encode("utf-8")
    return key or b"0"

def xor_bytes(data: bytes, key: bytes) -> bytes:
    return bytes(data[i] ^ key[i % len(key)] for i in range(len(data)))

def decompress(data: bytes):
    if HAS_BROTLI:
        try:
            return brotli.decompress(data)
        except Exception:
            pass
    for args in ((zlib.MAX_WBITS | 16,), tuple()):
        try:
            return zlib.decompress(data, *args)
        except Exception:
            pass
    return None

def decrypt_aes(data: bytes, key: bytes):
    if not HAS_CRYPTO:
        return None
    try:
        cipher = AES.new(key[:16], AES.MODE_CBC, b"\x00" * 16)
        return unpad(cipher.decrypt(data), 16)
    except Exception:
        return None

def _md5(text: str) -> bytes:
    return hashlib.md5(str(text).encode()).digest()

def _sha1(text: str) -> bytes:
    return hashlib.sha1(str(text).encode()).digest()[:16]

def build_aes_keys(uid: str, password: str = None, email: str = None) -> list:
    keys = [_md5("olzhas_carparking")]
    if password:
        keys.extend([_md5(password), _sha1(password)])
    if uid:
        keys.extend([_md5(uid), _sha1(uid)])
    if email:
        keys.append(_md5(email))
    return keys

class Reader:
    def __init__(self, data: bytes):
        self.buf = data
        self.pos = 0

    def has_bytes(self, n: int) -> bool:
        return self.pos + n <= len(self.buf)

    def read_byte(self) -> int:
        if not self.has_bytes(1):
            return 0
        value = self.buf[self.pos]
        self.pos += 1
        return value

    def read_int(self) -> int:
        if not self.has_bytes(4):
            self.pos = len(self.buf)
            return 0
        value = struct.unpack_from("<i", self.buf, self.pos)[0]
        self.pos += 4
        return value

    def read_float(self) -> float:
        if not self.has_bytes(4):
            self.pos = len(self.buf)
            return 0.0
        value = struct.unpack_from("<f", self.buf, self.pos)[0]
        self.pos += 4
        return value

    def read_string(self) -> str:
        marker = self.read_int()
        if marker in (0, -1):
            return ""
        length = (-marker) - 1 if marker < -1 else marker
        if marker < -1:
            self.read_int()
        length = max(0, min(length, 1000000))
        if not self.has_bytes(length):
            return ""
        text = self.buf[self.pos:self.pos + length].decode("utf-8", errors="replace")
        self.pos += length
        return text.replace("\x00", "").strip()

    def read_list(self, item_fn):
        count = self.read_int()
        if count <= 0 or count > 1000000:
            return []
        result = []
        for _ in range(count):
            if self.pos >= len(self.buf):
                break
            value = item_fn()
            if value is not None:
                result.append(value)
        return result

    def read_dict(self) -> dict:
        count = self.read_int()
        if count <= 0 or count > 1000000:
            return {}
        result = {}
        for _ in range(count):
            if self.pos >= len(self.buf):
                break
            result[self.read_int()] = self.read_int()
        return result

    def read_equipment(self):
        if self.read_byte() == 0:
            return None
        return {
            "hair": self.read_list(self.read_int),
            "face": self.read_list(self.read_int),
            "beard": self.read_list(self.read_int),
            "cap": self.read_list(self.read_int),
            "mask": self.read_list(self.read_int),
            "top": self.read_list(self.read_int),
            "gloves": self.read_list(self.read_int),
            "bag": self.read_list(self.read_int),
            "pants": self.read_list(self.read_int),
            "shoes": self.read_list(self.read_int),
            "glasses": self.read_list(self.read_int),
            "SelectedEquipments": self.read_list(self.read_int),
            "Gender": self.read_int(),
        }

def parse_player(buf: bytes) -> dict:
    r = Reader(buf)
    if r.read_byte() == 0:
        return None
    player = {}
    player["Name"] = r.read_string()
    player["money"] = r.read_int()
    player["coin"] = r.read_int()
    player["localID"] = r.read_string()
    player["boughtFsos"] = r.read_list(r.read_int)

    def read_friend():
        r.read_byte()
        return {"id": r.read_string(), "Name": r.read_string(), "accountID": r.read_string()}

    player["FriendsID"] = r.read_list(read_friend)
    player["LevelsDoneTime"] = r.read_list(r.read_float)
    player["floats"] = r.read_list(r.read_float)
    player["integers"] = r.read_list(r.read_int)
    player["fcar"] = r.read_list(r.read_int)
    player["favouriteWheels"] = r.read_list(r.read_int)
    player["favouriteVinyls"] = r.read_list(r.read_int)
    player["favouriteEmojis"] = r.read_list(r.read_int)
    player["personEquipmentsMale"] = r.read_equipment()
    player["personEquipmentsFemale"] = r.read_equipment()

    if r.read_byte() == 0:
        player["platesData"] = None
    else:
        def read_vinyl():
            r.read_byte()
            def rv():
                return {"x": r.read_float(), "y": r.read_float(), "z": r.read_float()}
            return {"vectors": r.read_list(rv), "v": r.read_list(r.read_string),
                    "floats": r.read_list(r.read_float), "text": r.read_string()}
        def read_plate():
            r.read_byte()
            return {"plateId": r.read_int(), "frontCarId": r.read_int(),
                    "rearCarId": r.read_int(), "vinyls": r.read_list(read_vinyl)}
        player["platesData"] = {"allPlates": r.read_list(read_plate)}

    if r.read_byte() == 0:
        player["carIDnStatus"] = None
    else:
        player["carIDnStatus"] = {
            "carGeneratedIDs": r.read_list(r.read_string),
            "carStatus": r.read_list(r.read_int),
        }
    player["allData"] = r.read_string()
    player["flags"] = r.read_dict()
    player["animations"] = r.read_list(r.read_int)
    player["emojiPacks"] = r.read_list(r.read_int)
    player["wheels"] = r.read_list(r.read_int)
    player["boughtPoliceLights"] = r.read_list(r.read_int)
    player["boughtPoliceSirens"] = r.read_list(r.read_int)
    return player

def try_parse(buf: bytes) -> dict:
    candidates = [buf]
    first = decompress(buf)
    if first:
        candidates.append(first)
        second = decompress(first)
        if second:
            candidates.append(second)
    for candidate in candidates:
        if not candidate:
            continue
        if candidate and candidate[0] in (17, 23, 24):
            try:
                parsed = parse_player(candidate)
                if parsed and parsed.get("Name") is not None:
                    return parsed
            except Exception:
                pass
        try:
            clean = candidate[3:] if len(candidate) >= 3 and candidate[:2] == b"\xef\xbb" else candidate
            if clean and clean[0] == 123:
                return json.loads(clean.decode("utf-8"))
        except Exception:
            pass
    return None

def decrypt_player_record(base64_text: str, uid: str, password: str = None, email: str = None) -> dict:
    try:
        buf = base64.b64decode(base64_text)
    except Exception:
        return {"success": False, "message": "Bad base64"}
    if len(buf) < 10:
        return {"success": False, "message": "Too small"}

    direct = try_parse(buf)
    if direct:
        return {"success": True, "record": direct}

    if uid:
        try:
            decoded = decompress(xor_bytes(buf, make_xor_key(uid)))
            if decoded:
                parsed = try_parse(decoded)
                if parsed:
                    return {"success": True, "record": parsed}
        except Exception:
            pass

    for key in build_aes_keys(uid or "", password, email):
        plain = decrypt_aes(buf, key)
        if not plain:
            continue
        parsed = try_parse(plain)
        if parsed:
            return {"success": True, "record": parsed}
    return {"success": False, "message": "Could not decrypt"}

class Writer:
    def __init__(self):
        self._p: List[bytes] = []

    def write_byte(self, v):
        self._p.append(bytes([int(v or 0) & 0xFF]))

    def write_int(self, v):
        self._p.append(struct.pack("<i", int(v or 0)))

    def write_float(self, v):
        self._p.append(struct.pack("<f", float(v or 0.0)))

    def write_string(self, s):
        if s is None:
            self._p.append(struct.pack("<i", -1))
            return
        s = str(s)
        if s == "":
            self._p.append(struct.pack("<i", 0))
            return
        enc = s.encode("utf-8")
        self._p.append(struct.pack("<ii", -(len(enc)) - 1, len(s)) + enc)

    def write_list(self, lst, fn):
        if lst is None:
            self._p.append(struct.pack("<i", -1))
            return
        self._p.append(struct.pack("<i", len(lst)))
        for item in lst:
            fn(item)

    def write_equipment(self, data):
        if not data:
            self.write_byte(0)
            return
        self.write_byte(13)
        for key in ["hair", "face", "beard", "cap", "mask", "top", "gloves", "bag", "pants", "shoes", "glasses", "SelectedEquipments"]:
            self.write_list(data.get(key, []), self.write_int)
        self.write_int(data.get("Gender", 0))

    def write_plates(self, data):
        if not data:
            self.write_byte(0)
            return
        self.write_byte(1)
        plates = data.get("allPlates", [])
        self._p.append(struct.pack("<i", len(plates)))
        for plate in plates:
            self.write_byte(4)
            self.write_int(plate.get("plateId", 0))
            self.write_int(plate.get("frontCarId", 0))
            self.write_int(plate.get("rearCarId", 0))
            vinyls = plate.get("vinyls", [])
            self._p.append(struct.pack("<i", len(vinyls)))
            for vinyl in vinyls:
                self.write_byte(4)
                vecs = vinyl.get("vectors", [])
                self._p.append(struct.pack("<i", len(vecs)))
                for vec in vecs:
                    self._p.append(struct.pack("<fff", vec.get("x", 0), vec.get("y", 0), vec.get("z", 0)))
                self.write_list(vinyl.get("v", []), self.write_string)
                self.write_list(vinyl.get("floats", []), self.write_float)
                self.write_string(vinyl.get("text", ""))

    def write_car_id_status(self, data):
        if not data:
            self.write_byte(0)
            return
        self.write_byte(2)
        self.write_list(data.get("carGeneratedIDs", []), self.write_string)
        self.write_list(data.get("carStatus", []), self.write_int)

    def to_bytes(self):
        return b"".join(self._p)

FIELD_MAPPING = [
    (1, "localID"), (2, "money"), (3, "Name"), (4, "coin"), (5, "allData"),
    (6, "boughtFsos"), (7, "boughtPoliceLights"), (8, "boughtPoliceSirens"),
    (9, "FriendsID"), (10, "LevelsDoneTime"), (11, "floats"), (12, "integers"),
    (13, "fcar"), (14, "favouriteWheels"), (15, "favouriteVinyls"),
    (16, "favouriteEmojis"), (18, "emojiPacks"),
    (41, "personEquipmentsMale"), (42, "personEquipmentsFemale"),
    (43, "platesData"), (44, "carIDnStatus"), (45, "flags"),
    (46, "animations"), (48, "wheels"),
]
INT_LIST_FIELDS = {6, 7, 8, 12, 13, 14, 15, 16, 18, 46, 48}
FLOAT_LIST_FIELDS = {10, 11}
ALWAYS_SEND = {"allData"}

def _field_modified(new_value, old_value) -> bool:
    if new_value is None and old_value is None:
        return False
    if new_value is None or old_value is None:
        return True
    if type(new_value) != type(old_value):
        return True
    if isinstance(new_value, (dict, list)):
        return json.dumps(new_value, sort_keys=True) != json.dumps(old_value, sort_keys=True)
    return new_value != old_value

def serialize_field(fid: int, value: Any) -> Optional[bytes]:
    w = Writer()
    if fid in (1, 3, 5):
        w.write_string(value)
        return w.to_bytes()
    if fid in (2, 4):
        w.write_int(value or 0)
        return w.to_bytes()
    if fid == 9:
        friends = value or []
        w._p.append(struct.pack("<i", len(friends)))
        for friend in friends:
            friend = friend or {}
            w.write_byte(3)
            w.write_string(friend.get("id", ""))
            w.write_string(friend.get("Name", ""))
            w.write_string(friend.get("accountID", ""))
        return w.to_bytes()
    if fid in INT_LIST_FIELDS:
        w.write_list(value or [], w.write_int)
        return w.to_bytes()
    if fid in FLOAT_LIST_FIELDS:
        w.write_list(value or [], w.write_float)
        return w.to_bytes()
    if fid in (41, 42):
        w.write_equipment(value)
        return w.to_bytes()
    if fid == 43:
        w.write_plates(value)
        return w.to_bytes()
    if fid == 44:
        w.write_car_id_status(value)
        return w.to_bytes()
    if fid == 45:
        flags = value or {}
        w._p.append(struct.pack("<i", len(flags)))
        for key, val in flags.items():
            w.write_int(int(key))
            w.write_int(int(val))
        return w.to_bytes()
    return None

def build_payload(record: Dict[str, Any], uid: str, original: Optional[Dict[str, Any]] = None,
                  force_fields: Optional[set] = None) -> str:
    force_fields = set(force_fields or [])
    fields = []
    for fid, key in FIELD_MAPPING:
        value = record.get(key)
        if value is None:
            continue
        if key in ALWAYS_SEND:
            should_send = isinstance(value, str) and len(value) > 0
        elif key in force_fields:
            should_send = True
        elif original is not None:
            should_send = _field_modified(value, original.get(key))
        else:
            should_send = True
        if not should_send:
            continue
        raw = serialize_field(fid, value)
        if raw is not None:
            fields.append((fid, raw))

    parts = [struct.pack("<i", len(fields))]
    for fid, raw in fields:
        parts.append(struct.pack("<hi", fid, len(raw)))
        parts.append(raw)
    combined = b"".join(parts)
    compressed = brotli.compress(combined) if HAS_BROTLI else zlib.compress(combined)
    encrypted = xor_bytes(compressed, make_xor_key(uid))
    return base64.b64encode(encrypted).decode("ascii")

# ═══════════════════════════════════════════════════════════
# 📦 ADVANCED CPM CAR CLONING & HELPERS
# ═══════════════════════════════════════════════════════════

def cpm1_ios_headers(token):
    return {
        'accept': '*/*',
        'authorization': f'Bearer {token}',
        'content-type': 'application/json; charset=utf-8',
        'user-agent': 'CarParking/265 CFNetwork/3860.600.12 Darwin/25.5.0',
        'x-client-platform': 'IOS',
        'x-client-version': '4.9.10',
        'x-client-deviceid': str(uuid.uuid4()).upper(),
        'x-request-nonce': str(uuid.uuid4()),
        'x-unity-version': '2022.3.62f2',
        'accept-encoding': 'gzip',
        'connection': 'Keep-Alive',
    }

def cpm1_write_memorypack_string(s):
    if s is None or s == "": return struct.pack("<i", 0)
    sb = str(s).encode("utf-8")
    return struct.pack("<ii", -len(sb) - 1, len(sb)) + sb

def cpm1_looks_like_base64(val):
    if not isinstance(val, str): return False
    if len(val) < 4 or len(val) % 4 != 0: return False
    return bool(re.match(r'^[A-Za-z0-9+/]+={0,2}$', val))

def cpm1_deserialize_string_list(b64):
    if not b64 or not isinstance(b64, str): return []
    try: compressed = base64.b64decode(b64)
    except: return []
    try: decompressed = brotli.decompress(compressed)
    except:
        try: decompressed = zlib.decompress(compressed, zlib.MAX_WBITS | 16)
        except: decompressed = compressed
    if not decompressed or len(decompressed) < 4: return []
    out = []
    pos = 4
    count = struct.unpack_from("<i", decompressed, 0)[0]
    if count <= 0 or count > 100000: return []
    for _ in range(count):
        if pos + 4 > len(decompressed): break
        marker = struct.unpack_from("<i", decompressed, pos)[0]
        pos += 4
        if marker == 0:
            out.append("")
            continue
        if marker == -1: break
        if marker < -1:
            byte_len = -marker - 1
            if pos + 4 > len(decompressed): break
            pos += 4
        else:
            byte_len = marker
        if pos + byte_len > len(decompressed): break
        s = decompressed[pos:pos+byte_len].decode("utf-8", errors="replace")
        pos += byte_len
        out.append(s.replace("\x00", "").strip())
    return out

def cpm1_is_readonly_cpm_id(v):
    if not isinstance(v, str): return False
    x = v.strip().upper()
    return len(x) == 8 and bool(re.match(r'^[A-Z]{2}\d{6}$', x))

def cpm1_generate_random_cpm_id():
    return ''.join(random.choice(string.ascii_uppercase) for _ in range(2)) + ''.join(random.choice(string.digits) for _ in range(6))

def cpm1_resolve_cpm_id(record):
    val = (record or {}).get("localID")
    if not val or not cpm1_is_readonly_cpm_id(val): val = cpm1_generate_random_cpm_id()
    return str(val).strip().upper()

def cpm1_generated_id_from_car(car):
    for k in ("generatedID", "generatedId", "carGeneratedID", "carGeneratedId"):
        v = car.get(k)
        if v and isinstance(v, str): return v
    texts = car.get("texts")
    if isinstance(texts, str):
        try: texts = cpm1_deserialize_string_list(texts)
        except: texts = []
    if isinstance(texts, list):
        for v in texts:
            if v and isinstance(v, str) and '_' in v and re.search(r'\d', v): return v
    return None

def cpm1_merge_cars_by_id(*car_lists):
    merged = {}
    for lst in car_lists:
        if not isinstance(lst, list): continue
        for car in lst:
            if not isinstance(car, dict): continue
            try: cid = int(car.get("CarID"))
            except: continue
            if cid < 0: continue
            merged[cid] = car
    return [merged[k] for k in sorted(merged.keys())]

def cpm1_replace_uid_in_value(value, src_uid, tgt_uid):
    if not src_uid or src_uid == tgt_uid: return value
    if isinstance(value, str):
        if cpm1_looks_like_base64(value): return value
        return value.replace(str(src_uid), str(tgt_uid))
    if isinstance(value, list): return [cpm1_replace_uid_in_value(v, src_uid, tgt_uid) for v in value]
    if isinstance(value, dict): return {k: cpm1_replace_uid_in_value(v, src_uid, tgt_uid) for k, v in value.items()}
    return value

def cpm1_normalize_car_physics(car):
    if not isinstance(car, dict): return car
    floats = car.get("floats")
    if isinstance(floats, list):
        out = []
        for v in floats:
            try: f = float(v)
            except Exception: f = 0.0
            if math.isnan(f) or math.isinf(f): f = 0.0
            if abs(f) > 1e4: f = max(-1e4, min(1e4, f))
            out.append(f)
        for idx in (5, 6, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 35, 36, 37, 38, 39, 43):
            if idx < len(out):
                if abs(out[idx]) > 80: out[idx] = max(-20.0, min(20.0, out[idx]))
        if len(out) > 19 and abs(out[19]) > 1e6: out[19] = 0.0
        car["floats"] = out

    gears = car.get("gears")
    if isinstance(gears, list):
        gout = []
        for v in gears:
            try: f = float(v)
            except Exception: f = -10.0
            if math.isnan(f) or math.isinf(f): f = -10.0
            if abs(f) > 50: f = max(-50.0, min(50.0, f))
            gout.append(f)
        car["gears"] = gout

    vectors = car.get("vectors")
    if isinstance(vectors, list):
        vout = []
        for idx, vec in enumerate(vectors):
            if not isinstance(vec, dict):
                vout.append({"x": 0.0, "y": 0.0, "z": 0.0})
                continue
            try: x = float(vec.get("x") or 0)
            except Exception: x = 0.0
            try: y = float(vec.get("y") or 0)
            except Exception: y = 0.0
            try: z = float(vec.get("z") or 0)
            except Exception: z = 0.0
            if any(math.isnan(a) or math.isinf(a) for a in (x, y, z)): x = y = z = 0.0
            def soft(v):
                if abs(v) <= 5.0: return v
                if abs(v) > 200: return max(-30.0, min(30.0, v))
                if abs(v) > 50: return max(-15.0, min(15.0, v))
                return v
            if idx <= 2 and abs(y) > 10: y = max(-2.0, min(2.0, y))
            vout.append({"x": soft(x), "y": soft(y), "z": soft(z)})
        car["vectors"] = vout

    vyn = car.get("Vynils")
    if isinstance(vyn, dict) and isinstance(vyn.get("allVynils"), list):
        fixed = []
        for vinyl in vyn["allVynils"]:
            if not isinstance(vinyl, dict): continue
            nv = dict(vinyl)
            for fn in ("position", "scaleRotation", "iconPosition"):
                vec = nv.get(fn)
                if not isinstance(vec, dict): continue
                try:
                    x = float(vec.get("x") or 0)
                    y = float(vec.get("y") or 0)
                    z = float(vec.get("z") or 0)
                except Exception: x = y = z = 0.0
                if any(math.isnan(a) or math.isinf(a) for a in (x, y, z)): x = y = z = 0.0
                if abs(x) > 500: x = max(-100.0, min(100.0, x))
                if abs(y) > 500: y = max(-100.0, min(100.0, y))
                if abs(z) > 1e6: z = max(-3600.0, min(3600.0, z))
                nv[fn] = {"x": x, "y": y, "z": z}
        try:
            pass
        except Exception:
                nv["color"] = 0
                try:
                    if "packedData" in nv and nv["packedData"] is not None: nv["packedData"] = int(nv["packedData"])
                except Exception:
                    pass
        vyn = dict(vyn)
        vyn["allVynils"] = fixed
        try: vyn["CarID"] = int(car.get("CarID") or vyn.get("CarID") or 0)
        except Exception: pass
        car["Vynils"] = vyn

    for junk in ("source_slot", "sourceSlot", "one_car"): car.pop(junk, None)
    return car

def cpm1_prepare_car(stock_car, cpm_id):
    car_copy = json.loads(json.dumps(stock_car))
    car_id = int(car_copy.get("CarID") or 0)
    for junk in ("source_slot", "sourceSlot", "one_car", "car_id"):
        car_copy.pop(junk, None)
    if isinstance(car_copy.get("Vynils"), dict):
        car_copy["Vynils"]["CarID"] = car_id
    texts = car_copy.get("texts")
    if isinstance(texts, str):
        try: texts = cpm1_deserialize_string_list(texts)
        except: texts = []
    if not isinstance(texts, list): texts = []
    while len(texts) < 4: texts.append('')
    orig = texts[2]
    if isinstance(orig, str) and '_' in orig:
        parts = orig.split('_')
        texts[2] = f"{cpm_id}_" + "_".join(parts[1:])
    else:
        texts[2] = f"{cpm_id}_{car_id}XX000"
    car_copy["texts"] = texts
    return cpm1_normalize_car_physics(car_copy)

def cpm1_build_car_entries(cars, cpm_id):
    entries = []
    for car in cars:
        try: cid = int(car.get("CarID"))
        except: continue
        if cid < 0: continue
        gen = cpm1_generated_id_from_car(car) or f"{cpm_id}_{cid}XX000"
        entries.append([cid, gen])
    return entries

def cpm1_entries_to_sparse(car_entries):
    if not car_entries: return {"carGeneratedIDs": [], "carStatus": []}
    ids = []
    for e in car_entries:
        try:
            cid = int(e[0])
            if cid >= 0: ids.append(cid)
        except: pass
    if not ids: return {"carGeneratedIDs": [], "carStatus": []}
    max_id = max(ids)
    gen_ids = [''] * (max_id + 1)
    statuses = [0] * (max_id + 1)
    for e in car_entries:
        try: cid = int(e[0])
        except: continue
        if 0 <= cid <= max_id:
            gen_ids[cid] = str(e[1]) if e[1] is not None else ''
            statuses[cid] = 1
    return {"carGeneratedIDs": gen_ids, "carStatus": statuses}

def cpm1_sanitize_car_for_encoding(car):
    clean = {}
    for key, value in car.items():
        if isinstance(value, str) and cpm1_looks_like_base64(value):
            clean[key] = value
            continue
        if key == 'floats':
            arr = value if isinstance(value, list) else []
            out = [float(v or 0.0) for v in arr]
            while len(out) < 48: out.append(0.0)
            clean[key] = out
        elif key == 'gears':
            arr = value if isinstance(value, list) else []
            clean[key] = [float(v if v is not None else -10.0) for v in arr]
        elif key == 'vectors':
            arr = value if isinstance(value, list) else []
            out = []
            for vec in arr:
                if isinstance(vec, dict):
                    out.append({'x': float(vec.get('x') or 0), 'y': float(vec.get('y') or 0), 'z': float(vec.get('z') or 0)})
                else:
                    out.append({'x': 0.0, 'y': 0.0, 'z': 0.0})
            clean[key] = out
        elif key in ('typeToInstall', 'BoughtParts', 'fsoData', 'installedPoliceLights'):
            arr = value if isinstance(value, list) else []
            clean[key] = [int(v or 0) for v in arr]
        elif key == 'texts':
            arr = value if isinstance(value, list) else []
            clean[key] = [str(v) if v is not None else '' for v in arr]
        elif key == 'Vynils':
            if isinstance(value, dict) and isinstance(value.get('allVynils'), list):
                fc = max(2, int(value.get('_fieldCount', 2) or 2))
                nv = {'_fieldCount': fc, 'allVynils': [], 'CarID': int(car.get('CarID', 0) or 0)}
                if isinstance(value.get('_remainingHex'), str): nv['_remainingHex'] = value['_remainingHex']
                for vinyl in value['allVynils']:
                    if not isinstance(vinyl, dict): continue
                    cv = {'_fieldCount': int(vinyl.get('_fieldCount', 6) or 6)}
                    for fn in ('position', 'scaleRotation', 'iconPosition'):
                        vec = vinyl.get(fn) if isinstance(vinyl.get(fn), dict) else {}
                        cv[fn] = {'x': float(vec.get('x') or 0), 'y': float(vec.get('y') or 0), 'z': float(vec.get('z') or 0)}
                    cv['text'] = str(vinyl.get('text', '') or '')
                    cv['color'] = int(vinyl['color']) & 0xFFFFFFFF if vinyl.get('color') is not None else 0
                    cv['packedData'] = int(vinyl['packedData']) if vinyl.get('packedData') is not None else 0
                    nv['allVynils'].append(cv)
                clean[key] = nv
            else:
                clean[key] = value
        elif key == 'WindowVinyls':
            if isinstance(value, list):
                out = []
                for vinyl in value:
                    if not isinstance(vinyl, dict): continue
                    cv = {'_fieldCount': int(vinyl.get('_fieldCount', 6) or 6)}
                    for fn in ('position', 'scaleRotation', 'iconPosition'):
                        vec = vinyl.get(fn) if isinstance(vinyl.get(fn), dict) else {}
                        cv[fn] = {'x': float(vec.get('x') or 0), 'y': float(vec.get('y') or 0), 'z': float(vec.get('z') or 0)}
                    cv['text'] = str(vinyl.get('text', '') or '')
                    cv['color'] = int(vinyl['color']) & 0xFFFFFFFF if vinyl.get('color') is not None else 0
                    cv['packedData'] = int(vinyl['packedData']) if vinyl.get('packedData') is not None else 0
                    out.append(cv)
                clean[key] = out
            else:
                clean[key] = value
        elif key in ('CarID', 'dataVersion', 'flagID'):
            clean[key] = int(value or 0)
        else:
            clean[key] = value
    return clean

def cpm1_encode_field_value_binary(name, value):
    if name == 'vectors':
        if not isinstance(value, list): value = []
        buf = struct.pack("<i", len(value))
        for vec in value:
            x = float(vec.get('x') or 0) if isinstance(vec, dict) else 0.0
            y = float(vec.get('y') or 0) if isinstance(vec, dict) else 0.0
            z = float(vec.get('z') or 0) if isinstance(vec, dict) else 0.0
            buf += struct.pack("<fff", x, y, z)
        return buf
    if name in ('floats', 'gears'):
        if not isinstance(value, list): value = []
        buf = struct.pack("<i", len(value))
        for v in value:
            buf += struct.pack("<f", float(v or 0.0))
        return buf
    if name in ('typeToInstall', 'BoughtParts', 'fsoData', 'installedPoliceLights'):
        if not isinstance(value, list): value = []
        buf = struct.pack("<i", len(value))
        for v in value:
            buf += struct.pack("<i", int(v or 0))
        return buf
    if name == 'texts':
        if not isinstance(value, list): value = []
        buf = struct.pack("<i", len(value))
        for v in value:
            buf += cpm1_write_memorypack_string(str(v) if v is not None else '')
        return buf
    if name == 'Vynils':
        if not isinstance(value, dict) or not isinstance(value.get('allVynils'), list): return b""
        fc = int(value.get('_fieldCount', 2) or 2)
        parts = [bytes([fc & 0xFF])]
        if fc == 0: return b"".join(parts)
        parts.append(struct.pack("<i", len(value['allVynils'])))
        for vinyl in value['allVynils']:
            if not isinstance(vinyl, dict):
                parts.append(bytes([0]))
                continue
            vfc = int(vinyl.get('_fieldCount', 6) or 6)
            parts.append(bytes([vfc & 0xFF]))
            if vfc == 0: continue
            for fn in ('position', 'scaleRotation', 'iconPosition'):
                vec = vinyl.get(fn) if isinstance(vinyl.get(fn), dict) else {}
                parts.append(struct.pack("<fff", float(vec.get('x') or 0), float(vec.get('y') or 0), float(vec.get('z') or 0)))
            parts.append(cpm1_write_memorypack_string(str(vinyl.get('text', '') or '')))
            parts.append(struct.pack("<I", int(vinyl.get('color', 0) or 0) & 0xFFFFFFFF))
            parts.append(struct.pack("<q", int(vinyl.get('packedData', 0) or 0)))
        if fc >= 2:
            carid = int(value.get('CarID') or 0)
            parts.append(struct.pack("<i", carid))
        return b"".join(parts)
    if name == 'WindowVinyls':
        if not isinstance(value, list): value = []
        parts = [struct.pack("<i", len(value))]
        for vinyl in value:
            if not isinstance(vinyl, dict):
                parts.append(bytes([0]))
                continue
            vfc = int(vinyl.get('_fieldCount', 6) or 6)
            parts.append(bytes([vfc & 0xFF]))
            if vfc == 0: continue
            for fn in ('position', 'scaleRotation', 'iconPosition'):
                vec = vinyl.get(fn) if isinstance(vinyl.get(fn), dict) else {}
                parts.append(struct.pack("<fff", float(vec.get('x') or 0), float(vec.get('y') or 0), float(vec.get('z') or 0)))
            parts.append(cpm1_write_memorypack_string(str(vinyl.get('text', '') or '')))
            parts.append(struct.pack("<I", int(vinyl.get('color', 0) or 0) & 0xFFFFFFFF))
            parts.append(struct.pack("<q", int(vinyl.get('packedData', 0) or 0)))
        return b"".join(parts)
    return b""

def cpm1_encode_car_to_memorypack(car):
    fields = [(fid, name, car[name]) for fid, name in CPM_FIELD_NAMES.items() if name in car and car[name] is not None]
    fields.sort(key=lambda x: x[0])
    parts = [struct.pack("<i", len(fields))]
    for fid, name, value in fields:
        parts.append(struct.pack("<h", fid))
        if name in ('CarID', 'dataVersion', 'flagID'):
            parts.append(cpm1_write_memorypack_string(str(int(value or 0))))
        elif isinstance(value, str) and cpm1_looks_like_base64(value):
            parts.append(cpm1_write_memorypack_string(value))
        else:
            binv = cpm1_encode_field_value_binary(name, value)
            compressed = brotli.compress(binv, quality=4)
            parts.append(cpm1_write_memorypack_string(base64.b64encode(compressed).decode('ascii')))
    return b"".join(parts)

def cpm1_encrypt_car_for_save(car, uid):
    car = cpm1_normalize_car_physics(car)
    clean = cpm1_sanitize_car_for_encoding(car)
    key = make_xor_key(uid)
    mp = cpm1_encode_car_to_memorypack(clean)
    compressed = brotli.compress(mp, quality=4)
    encrypted = xor_bytes(compressed, key)
    return "__ver1__" + base64.b64encode(encrypted).decode('ascii')

def cpm1_fetch_cars_v2(token):
    try:
        resp = http_session.post(CPM_CARS_FETCH_URL, json={"data": ""}, headers=cpm1_ios_headers(token), timeout=20)
        if resp.status_code < 200 or resp.status_code >= 300:
            return {"success": False, "error": f"HTTP {resp.status_code}", "status": resp.status_code, "cars": []}
        parsed = resp.json() if resp.text else {}
        if isinstance(parsed, str):
            try: parsed = json.loads(parsed)
            except: pass
        raw_result = None
        if isinstance(parsed, dict):
            if parsed.get("result") is not None: raw_result = parsed["result"]
            elif isinstance(parsed.get("data"), dict) and parsed["data"].get("result") is not None: raw_result = parsed["data"]["result"]
        if raw_result is None: return {"success": True, "cars": []}
        cars = []
        try: cars = json.loads(raw_result)
        except:
            m = re.search(r'\[\s*\{[\s\S]*\}\s*\]', str(raw_result))
            if m:
                try: cars = json.loads(m.group(0))
                except: pass
        return {"success": True, "cars": cars if isinstance(cars, list) else []}
    except Exception as e:
        return {"success": False, "error": str(e), "cars": []}

def cpm1_save_car_encrypted_v2(token, car, uid, retries=2):
    try: payload = cpm1_encrypt_car_for_save(car, uid)
    except Exception as e: return {"success": False, "error": f"encode:{str(e)[:80]}"}
    headers = cpm1_ios_headers(token)
    last = {"success": False, "error": "max_retries"}
    for attempt in range(1, retries + 1):
        try:
            resp = http_session.post(CPM_CARS_SAVE_URL, json={"data": payload}, headers=headers, timeout=20)
            if resp.status_code < 300: return {"success": True, "status": resp.status_code, "data": resp.text}
            if resp.status_code in (401, 403): return {"success": False, "auth": True, "status": resp.status_code, "error": f"HTTP {resp.status_code}"}
            last = {"success": False, "status": resp.status_code, "error": f"HTTP {resp.status_code}"}
        except Exception as e:
            last = {"success": False, "error": str(e)[:120]}
        if attempt < retries: time.sleep(0.5)
    return last

# ═══════════════════════════════════════════════════════════
# 📦 CPMNuker Class
# ═══════════════════════════════════════════════════════════

class CPMNuker:
    def __init__(self, db_path: str = "cpm_tokens.db"):
        self.db_path = db_path
        self.cache: Dict[str, Dict[str, Any]] = {}
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as c:
            c.execute("""CREATE TABLE IF NOT EXISTS tokens (
                user_id INTEGER PRIMARY KEY,
                auth_token TEXT,
                email TEXT,
                password TEXT,
                refresh_token TEXT,
                firebase_uid TEXT,
                token_expires_at REAL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )""")
            c.execute("""CREATE TABLE IF NOT EXISTS user_data (
                cache_key TEXT PRIMARY KEY,
                email TEXT,
                data_json TEXT,
                saved_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )""")
            c.commit()

    def _ck(self, uid: int, email: Optional[str] = None) -> str:
        return str(uid)

    def clear_user_cache(self, uid: int):
        ck = self._ck(uid)
        self.cache.pop(ck, None)
        try:
            with sqlite3.connect(self.db_path) as c:
                c.execute("DELETE FROM user_data WHERE cache_key=?", (ck,))
                c.commit()
        except Exception:
            pass

    def save_token(self, uid: int, auth: str, email: str, pw: Optional[str] = None,
                   rt: Optional[str] = None, fuid: Optional[str] = None):
        with sqlite3.connect(self.db_path) as c:
            c.execute("""INSERT OR REPLACE INTO tokens
                (user_id, auth_token, email, password, refresh_token, firebase_uid, token_expires_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (uid, auth, email, pw, rt, fuid, time.time() + 3600))
            c.commit()

    def get_token_data(self, uid: int) -> Optional[Dict[str, Any]]:
        with sqlite3.connect(self.db_path) as c:
            row = c.execute("""SELECT auth_token, email, password, refresh_token, firebase_uid, token_expires_at
                               FROM tokens WHERE user_id=?""", (uid,)).fetchone()
        if not row:
            return None
        return {
            "auth_token": row[0], "email": row[1], "password": row[2],
            "refresh_token": row[3], "firebase_uid": row[4], "token_expires_at": row[5]
        }

    def update_token(self, uid: int, auth: str, rt: Optional[str] = None):
        with sqlite3.connect(self.db_path) as c:
            if rt:
                c.execute("UPDATE tokens SET auth_token=?, refresh_token=?, token_expires_at=? WHERE user_id=?",
                          (auth, rt, time.time() + 3600, uid))
            else:
                c.execute("UPDATE tokens SET auth_token=?, token_expires_at=? WHERE user_id=?",
                          (auth, time.time() + 3600, uid))
            c.commit()

    def is_expired(self, uid: int) -> bool:
        td = self.get_token_data(uid)
        return not td or not td.get("token_expires_at") or td["token_expires_at"] < time.time()

    def get_record(self, uid: int, email: Optional[str] = None) -> Dict[str, Any]:
        ck = self._ck(uid)
        if ck not in self.cache:
            with sqlite3.connect(self.db_path) as c:
                row = c.execute("SELECT data_json FROM user_data WHERE cache_key=?", (ck,)).fetchone()
            if row:
                try:
                    self.cache[ck] = json.loads(row[0])
                except Exception:
                    pass
        return self.cache.get(ck, {})

    def set_record(self, uid: int, data: Dict[str, Any], email: Optional[str] = None):
        ck = self._ck(uid)
        self.cache[ck] = data
        with sqlite3.connect(self.db_path) as c:
            c.execute("INSERT OR REPLACE INTO user_data (cache_key, email, data_json) VALUES (?, ?, ?)",
                      (ck, email, json.dumps(data)))
            c.commit()

    async def _post(self, url: str, payload: Dict[str, Any], headers: Dict[str, str]) -> Optional[Dict[str, Any]]:
        try:
            clean_headers = {k: v for k, v in headers.items() if k.lower() != "host"}
            timeout = aiohttp.ClientTimeout(total=30)
            async with aiohttp.ClientSession(timeout=timeout, connector=aiohttp.TCPConnector(ssl=False)) as s:
                async with s.post(url, json=payload, headers=clean_headers) as resp:
                    text = await resp.text()
                    try:
                        return json.loads(text)
                    except Exception:
                        return {"raw": text, "status": resp.status}
        except Exception:
            return None

    async def login(self, email: str, password: str) -> Dict[str, Any]:
        url = f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={FK}"
        headers = {
            "Accept": "*/*",
            "Accept-Encoding": "gzip",
            "Content-Type": "application/json",
            "User-Agent": "UnityPlayer/2022.3.62f2 (UnityWebRequest/1.0, libcurl/8.10.1-DEV)",
            "X-Unity-Version": "2022.3.62f2",
        }
        payload = {"email": email, "password": password, "returnSecureToken": True, "clientType": "CLIENT_TYPE_ANDROID"}
        result = await self._post(url, payload, headers)
        if not result:
            return {"ok": False, "message": "NETWORK_ERROR"}
        if "idToken" in result:
            return {
                "ok": True,
                "message": "OK",
                "auth": result["idToken"],
                "refresh_token": result.get("refreshToken", ""),
                "firebase_uid": result.get("localId", ""),
            }
        err = str(result.get("error", {}).get("message", "")).upper()
        return {"ok": False, "message": f"LOGIN_FAILED: {err[:80]}"}

    async def account_login(self, email: str, password: str) -> Dict[str, Any]:
        return await self.login(email, password)

    async def _refresh(self, uid: int) -> Tuple[bool, str]:
        td = self.get_token_data(uid)
        if not td:
            return False, "NO_TOKEN"
        rt, em, pw = td.get("refresh_token"), td.get("email"), td.get("password")
        if rt:
            try:
                result = await self._post(
                    f"https://securetoken.googleapis.com/v1/token?key={FK}",
                    {"grant_type": "refresh_token", "refresh_token": rt},
                    {"Content-Type": "application/json"},
                )
                if result and result.get("id_token"):
                    self.update_token(uid, result["id_token"], result.get("refresh_token", rt))
                    return True, "OK"
            except Exception:
                pass
        if em and pw:
            result = await self.login(em, pw)
            if result.get("ok"):
                self.save_token(uid, result["auth"], em, pw, result.get("refresh_token", ""), result.get("firebase_uid", ""))
                return True, "OK"
        return False, "REFRESH_FAILED"

    async def get_auth(self, uid: int) -> Tuple[bool, str, str]:
        if self.is_expired(uid):
            ok, msg = await self._refresh(uid)
            if not ok:
                return False, msg, ""
        td = self.get_token_data(uid)
        if td and td.get("auth_token"):
            return True, "OK", td["auth_token"]
        return False, "NO_TOKEN", ""

    async def load(self, uid: int, force: bool = False) -> bool:
        td = self.get_token_data(uid)
        if not td:
            return False
        ck = self._ck(uid)
        if not force and ck in self.cache:
            return True
        ok, msg, auth = await self.get_auth(uid)
        if not ok:
            return False
        result = await self._post(LOAD_URL, {"data": None}, {**GAME_HEADERS, "Authorization": f"Bearer {auth}"})
        if not result or not result.get("result"):
            return False
        decoded = decrypt_player_record(result["result"], td.get("firebase_uid", ""), td.get("password", ""), td.get("email", ""))
        if decoded.get("success") and decoded.get("record"):
            self.set_record(uid, decoded["record"], td.get("email", ""))
            return True
        return False

    async def load_account(self, uid: int, force: bool = False) -> bool:
        return await self.load(uid, force)

    def _ok(self, value: Any) -> bool:
        if value in (1, True):
            return True
        if value in (0, False, None):
            return False
        if isinstance(value, str):
            text = value.strip()
            if text == "1": return True
            if text == "0": return False
            try: return self._ok(json.loads(text))
            except Exception: return False
        if isinstance(value, dict):
            for key in ("result", "ok", "success"):
                if key in value:
                    return self._ok(value[key])
        return False

    async def _send(self, auth: str, record: Dict[str, Any], fuid: str,
                    original: Optional[Dict[str, Any]] = None,
                    force_fields: Optional[set] = None) -> Tuple[bool, str]:
        if not fuid:
            return False, "NO_FIREBASE_UID"
        try:
            payload = build_payload(record, fuid, original, force_fields=force_fields)
            result = await self._post(
                SAVE_URL,
                {"data": {"data": payload, "deviceId": fuid[:8]}},
                {**GAME_HEADERS, "Authorization": f"Bearer {auth}", "Connection": "Keep-Alive",
                 "User-Agent": "Dalvik/2.1.0 (Linux; U; Android 12; Pixel 6 Build/SD1A.210817.036)"},
            )
            if result and self._ok(result):
                return True, "OK"
            return False, f"SAVE_FAILED: {str(result)[:160]}"
        except Exception as exc:
            return False, str(exc)

    async def _save(self, uid: int, data: Dict[str, Any], force_fields: Optional[set] = None) -> Dict[str, Any]:
        ok, msg, auth = await self.get_auth(uid)
        if not ok:
            return {"ok": False, "message": msg}
        td = self.get_token_data(uid)
        fuid = td.get("firebase_uid", "") if td else ""
        email = td.get("email", "") if td else ""
        original = self.get_record(uid) or None
        ok2, msg2 = await self._send(auth, data, fuid, original, force_fields=force_fields)
        if ok2:
            self.set_record(uid, data, email)
            return {"ok": True, "message": "OK"}
        return {"ok": False, "message": msg2}

    async def _modify(self, uid: int, mods: Dict[str, Any], force_fields: Optional[set] = None) -> Dict[str, Any]:
        await self.load(uid)
        data = deepcopy(self.get_record(uid))
        if not data or data.get("Name") is None:
            return {"ok": False, "message": "Could not load account data."}
        for key, value in mods.items():
            if key == "money": value = min(int(value), MAX_MONEY)
            if key == "coin": value = min(int(value), MAX_COIN)
            data[key] = value
        forced = set(force_fields or mods.keys())
        return await self._save(uid, data, force_fields=forced)

    async def _set_floats(self, uid: int, indices_values: List[Tuple[int, float]]) -> Dict[str, Any]:
        await self.load(uid)
        data = deepcopy(self.get_record(uid))
        if not data or data.get("Name") is None:
            return {"ok": False, "message": "Could not load account data."}
        floats = data.get("floats", [])
        max_idx = max(idx for idx, _ in indices_values)
        while len(floats) <= max_idx: floats.append(0.0)
        for idx, value in indices_values: floats[idx] = float(value)
        data["floats"] = floats
        return await self._save(uid, data, force_fields={"floats"})

    async def _set_integers(self, uid: int, indices_values: List[Tuple[int, int]]) -> Dict[str, Any]:
        await self.load(uid)
        data = deepcopy(self.get_record(uid))
        if not data or data.get("Name") is None:
            return {"ok": False, "message": "Could not load account data."}
        integers = data.get("integers", [])
        max_idx = max(idx for idx, _ in indices_values)
        while len(integers) <= max_idx: integers.append(0)
        for idx, value in indices_values: integers[idx] = int(value)
        data["integers"] = integers
        return await self._save(uid, data, force_fields={"integers"})

    async def set_money(self, uid: int, amount: int) -> Dict[str, Any]:
        return await self._modify(uid, {"money": min(int(amount), MAX_MONEY)}, force_fields={"money"})

    async def set_coin(self, uid: int, amount: int) -> Dict[str, Any]:
        return await self._modify(uid, {"coin": min(int(amount), MAX_COIN)}, force_fields={"coin"})

    async def change_player_id(self, uid: int, new_id: str) -> Dict[str, Any]:
        await self.load(uid, force=True)
        data = deepcopy(self.get_record(uid))
        if not data or data.get("Name") is None:
            return {"ok": False, "message": "Could not load account data."}
        new_id_upper = str(new_id).strip().upper()
        if not new_id_upper:
            return {"ok": False, "message": "ID cannot be empty."}
        data["localID"] = new_id_upper
        result = await self._save(uid, data, force_fields={"localID"})
        if result.get("ok"):
            return {"ok": True, "message": f"ID changed to: {new_id_upper}", "new_id": new_id_upper}
        return {"ok": False, "message": result.get("message", "Save failed")}

    async def change_email(self, uid: int, new_email: str) -> Dict[str, Any]:
        td = self.get_token_data(uid)
        if not td: return {"ok": False, "message": "Token data not found"}
        old_email, password = td.get("email"), td.get("password")
        if not password: return {"ok": False, "message": "Password not found"}
        try:
            login_result = await self.login(old_email, password)
            if not login_result.get("ok"):
                return {"ok": False, "message": f"Login failed: {login_result.get('message')}"}
            url = f"https://identitytoolkit.googleapis.com/v1/accounts:update?key={FK}"
            payload = {"idToken": login_result["auth"], "email": new_email, "returnSecureToken": True}
            result = await self._post(url, payload, {})
            if result and result.get("email"):
                new_id_token = result.get("idToken", login_result["auth"])
                new_rt = result.get("refreshToken", login_result.get("refresh_token", ""))
                fuid = result.get("localId", td.get("firebase_uid", ""))
                self.save_token(uid, new_id_token, new_email, password, new_rt, fuid)
                self.clear_user_cache(uid)
                return {"ok": True, "message": f"Email changed to {new_email}"}
            err_msg = result.get("error", {}).get("message", "Failed to change email") if isinstance(result, dict) else "Failed to change email"
            return {"ok": False, "message": err_msg}
        except Exception as e:
            return {"ok": False, "message": str(e)}

    async def change_password(self, uid: int, new_password: str) -> Dict[str, Any]:
        td = self.get_token_data(uid)
        if not td: return {"ok": False, "message": "Token data not found"}
        email, old_password = td.get("email"), td.get("password")
        if not email or not old_password: return {"ok": False, "message": "Email or password not found"}
        try:
            login_result = await self.login(email, old_password)
            if not login_result.get("ok"):
                return {"ok": False, "message": f"Login failed: {login_result.get('message')}"}
            url = f"https://identitytoolkit.googleapis.com/v1/accounts:update?key={FK}"
            payload = {"idToken": login_result["auth"], "password": new_password, "returnSecureToken": True}
            result = await self._post(url, payload, {})
            if result and result.get("idToken"):
                new_rt = result.get("refreshToken", login_result.get("refresh_token", ""))
                fuid = result.get("localId", td.get("firebase_uid", ""))
                self.save_token(uid, result["idToken"], email, new_password, new_rt, fuid)
                self.clear_user_cache(uid)
                return {"ok": True, "message": "Password changed successfully"}
            err_msg = result.get("error", {}).get("message", "Failed to change password") if isinstance(result, dict) else "Failed to change password"
            return {"ok": False, "message": err_msg}
        except Exception as e:
            return {"ok": False, "message": str(e)}

    async def unlock_w16(self, uid: int) -> Dict[str, Any]: return await self._set_floats(uid, [(32, 1.0)])
    async def unlock_horns(self, uid: int) -> Dict[str, Any]: return await self._set_floats(uid, [(27, 1.0), (28, 1.0), (29, 1.0), (30, 1.0), (31, 1.0)])
    async def disable_damage(self, uid: int) -> Dict[str, Any]: return await self._set_floats(uid, [(34, 1.0)])
    async def unlimited_fuel(self, uid: int) -> Dict[str, Any]: return await self._set_floats(uid, [(3, 1.0)])
    async def unlock_smoke(self, uid: int) -> Dict[str, Any]: return await self._set_floats(uid, [(33, 1.0)])

    async def unlock_animations(self, uid: int) -> Dict[str, Any]:
        await self.load(uid)
        data = deepcopy(self.get_record(uid))
        data["animations"] = sorted(set(data.get("animations", []) + list(range(301))))
        return await self._save(uid, data, force_fields={"animations"})

    async def unlock_wheels(self, uid: int) -> Dict[str, Any]:
        await self.load(uid)
        data = deepcopy(self.get_record(uid))
        data["wheels"] = sorted(set(data.get("wheels", []) + list(range(73, 221))))
        integers = data.get("integers", [])
        while len(integers) < 113: integers.append(0)
        for idx in [0, 1, 2, 3, 4, 5, 110, 111, 112]: integers[idx] = 1
        data["integers"] = integers
        return await self._save(uid, data, force_fields={"wheels", "integers"})

    async def unlock_houses(self, uid: int) -> Dict[str, Any]: return await self._set_integers(uid, [(8, 1), (110, 1), (111, 1), (112, 1)])
    async def complete_all_levels(self, uid: int) -> Dict[str, Any]: return await self._modify(uid, {"LevelsDoneTime": [0] + [120 if i == 43 else 1 for i in range(1, 110)]}, force_fields={"LevelsDoneTime"})

    async def fix_account(self, uid: int) -> Dict[str, Any]:
        await self.load(uid)
        data = deepcopy(self.get_record(uid))
        if data.get("money", 0) > MAX_MONEY: data["money"] = MAX_MONEY
        if data.get("coin", 0) > MAX_COIN: data["coin"] = MAX_COIN
        flags = data.get("flags", {})
        if isinstance(flags, dict):
            for bad_flag in [0, 1, 2, "0", "1", "2"]:
                flags.pop(bad_flag, None)
            data["flags"] = flags
        return await self._save(uid, data, force_fields={"money", "coin", "flags"})

    async def set_rank(self, uid: int) -> Dict[str, Any]:
        await self.load(uid)
        ok, msg, auth = await self.get_auth(uid)
        if not ok:
            return {"ok": False, "message": f"Auth failed: {msg}"}
        rating_data = {
            "RatingData": {
                "time": 999999999, "cars": 500, "car_fix": 1000, "car_collided": 500,
                "car_exchange": 500, "car_trade": 500, "car_wash": 500,
                "slicer_cut": 500, "drift_max": 9999999, "drift": 9999999, "cargo": 5000,
                "delivery": 5000, "race_win": 999999, "taxi": 1000, "levels": 109,
                "gifts": 1000, "fuel": 5000, "offroad": 5000, "speed_banner": 500,
                "reactions": 5000, "run": 5000, "real_estate": 50, "t_distance": 999999,
                "treasure": 500, "block_post": 500, "push_ups": 5000, "burnt_tire": 5000,
                "passanger_distance": 5000
            }
        }
        try:
            resp = await self._post(
                RANK_URL,
                {"data": json.dumps(rating_data)},
                {**GAME_HEADERS, "Authorization": f"Bearer {auth}"}
            )
            if isinstance(resp, dict) and isinstance(resp.get("result"), dict):
                if resp["result"].get("data") is not None or self._ok(resp):
                    return {"ok": True, "message": "Rank updated"}
                return {"ok": True, "message": "Rank request processed by server"}
            if resp and self._ok(resp):
                return {"ok": True, "message": "Rank updated"}
            return {"ok": False, "message": f"Rank response: {str(resp)[:120]}"}
        except Exception as e:
            return {"ok": False, "message": f"Rank error: {str(e)[:120]}"}

    async def unlock_all_features(self, uid: int) -> Dict[str, Any]:
        feature_calls = [
            ("W16 Engine", self.unlock_w16),
            ("Horns", self.unlock_horns),
            ("No Damage", self.disable_damage),
            ("Unlimited Fuel", self.unlimited_fuel),
            ("Smoke", self.unlock_smoke),
            ("Animations", self.unlock_animations),
            ("Wheels", self.unlock_wheels),
            ("Houses", self.unlock_houses),
            ("All Levels", self.complete_all_levels),
            ("Max Rank", self.set_rank),
        ]
        loaded = await self.load(uid, force=True)
        if not loaded:
            return {"ok": False, "message": "Could not load account data before unlocking."}

        results, failed = [], []
        for name, fn in feature_calls:
            try:
                res = await fn(uid)
                if res and res.get("ok"):
                    results.append(name)
                else:
                    failed.append(f"{name}: {res.get('message', 'Failed') if res else 'No response'}")
            except Exception as e:
                failed.append(f"{name}: {str(e)[:100]}")
            await asyncio.sleep(0.35)

        summary = f"Unlocked {len(results)}/{len(feature_calls)}: {', '.join(results) if results else 'None'}"
        if failed:
            summary += f"\nFailed ({len(failed)}): " + " | ".join(failed)

        return {"ok": len(results) > 0, "message": summary}

    async def get_account_info(self, uid: int) -> Dict[str, Any]:
        await self.load(uid, force=True)
        td = self.get_token_data(uid)
        if not td: return {"ok": False}
        data = self.get_record(uid)
        if not data or data.get("Name") is None: return {"ok": False}
        cars_count = 0
        try:
            c_status = data.get('carIDnStatus')
            if isinstance(c_status, dict):
                c_list = c_status.get('carStatus', [])
                if isinstance(c_list, list): cars_count = len(c_list)
        except: pass
        return {
            "ok": True,
            "name": data.get("Name", "Unknown"),
            "money": data.get("money", 0),
            "coin": data.get("coin", 0),
            "localID": data.get("localID", "Unknown"),
            "email": td.get("email"),
            "cars": cars_count
        }

nuker = CPMNuker()

# ═══════════════════════════════════════════════════════════
# 🌐 SAFE ASYNC & HELPER FUNCTIONS
# ═══════════════════════════════════════════════════════════

def run_async(coro):
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)

    result = {}
    error = {}

    def _runner():
        try:
            result["val"] = asyncio.run(coro)
        except Exception as exc:
            error["exc"] = exc

    t = threading.Thread(target=_runner)
    t.start()
    t.join()
    if "exc" in error:
        raise error["exc"]
    return result.get("val")

def load_source_profile(src_email, src_pass):
    s = run_async(nuker.login(src_email, src_pass))
    if not s or not s.get("ok"): return None, "Source login failed"
    src_uid_hash = abs(hash(src_email)) % (10**9)
    nuker.save_token(src_uid_hash, s["auth"], src_email, src_pass, s.get("refresh_token", ""), s.get("firebase_uid", ""))
    run_async(nuker.load(src_uid_hash, force=True))
    rec = nuker.get_record(src_uid_hash) or {}
    fr = cpm1_fetch_cars_v2(s["auth"])
    cars = fr.get("cars", []) if fr.get("success") else []
    return {"login": s, "record": rec, "cars": cars, "uid_hash": src_uid_hash}, "ok"

def cpm1_save_car_status(auth, fuid, car_entries):
    sparse = cpm1_entries_to_sparse(car_entries)
    gen_ids = ['' if v is None else str(v) for v in sparse["carGeneratedIDs"]]
    statuses = [0 if v is None else int(v) for v in sparse["carStatus"]]
    record = {"carIDnStatus": {"carGeneratedIDs": gen_ids, "carStatus": statuses}}
    try:
        ok, msg = run_async(nuker._send(auth, record, fuid, original=None, force_fields={"carIDnStatus"}))
        return {"success": bool(ok), "message": msg}
    except Exception as e:
        return {"success": False, "message": str(e)[:120]}

def cpm1_clone_cars_core(tgt_email, tgt_password, src_cars_to_clone, src_uid=None, tgt_token=None, tgt_uid=None, existing_tgt_cars=None, progress_cb=None):
    result = {"success": False, "ok": 0, "fail": 0, "total": len(src_cars_to_clone), "stage": "INIT", "failed": [], "tgt_token": tgt_token, "tgt_uid": tgt_uid}

    if not tgt_token or not tgt_uid:
        lr = run_async(nuker.login(tgt_email, tgt_password))
        if not lr.get("ok"):
            result["stage"] = "LOGIN"
            result["error"] = lr.get("message", "login_fail")
            return result
        tgt_token, tgt_uid = lr["auth"], lr["firebase_uid"]

    if existing_tgt_cars is None:
        r = cpm1_fetch_cars_v2(tgt_token)
        if not r.get("success") and r.get("status") in (401, 403):
            lr = run_async(nuker.login(tgt_email, tgt_password))
            if lr.get("ok"):
                tgt_token, tgt_uid = lr["auth"], lr["firebase_uid"]
                r = cpm1_fetch_cars_v2(tgt_token)
        if not r.get("success"):
            result["stage"] = "FETCH_TGT"
            result["error"] = r.get("error", "fetch_fail")
            return result
        existing_tgt_cars = r["cars"]

    result["tgt_token"] = tgt_token
    result["tgt_uid"] = tgt_uid

    cpm_id = cpm1_generate_random_cpm_id()
    result["cpm_id"] = cpm_id

    prepared = []
    for car in src_cars_to_clone:
        try:
            c2 = json.loads(json.dumps(car))
            if src_uid: c2 = cpm1_replace_uid_in_value(c2, src_uid, tgt_uid)
            prepared.append(cpm1_prepare_car(c2, cpm_id))
        except Exception as e:
            result["failed"].append({"CarID": car.get("CarID"), "stage": "PREPARE", "error": str(e)[:120]})

    if not prepared:
        result["stage"] = "PREPARE"
        result["error"] = "no_prepared"
        return result

    merged = cpm1_merge_cars_by_id(existing_tgt_cars, prepared)
    entries = cpm1_build_car_entries(merged, cpm_id)

    sr = cpm1_save_car_status(tgt_token, tgt_uid, entries)
    if not sr.get("success"):
        lr = run_async(nuker.login(tgt_email, tgt_password))
        if lr.get("ok"):
            tgt_token, tgt_uid = lr["auth"], lr["firebase_uid"]
            result["tgt_token"] = tgt_token
            result["tgt_uid"] = tgt_uid
            sr = cpm1_save_car_status(tgt_token, tgt_uid, entries)
    if not sr.get("success"):
        result["stage"] = "STATUS_SAVE"
        result["error"] = sr.get("message", "status_fail")
        return result

    ok = 0
    total = len(prepared)

    def _save_car_task(car_data):
        nonlocal tgt_token, tgt_uid
        res = cpm1_save_car_encrypted_v2(tgt_token, car_data, tgt_uid, retries=2)
        if not res.get("success") and res.get("auth"):
            lr = run_async(nuker.login(tgt_email, tgt_password))
            if lr.get("ok"):
                tgt_token, tgt_uid = lr["auth"], lr["firebase_uid"]
                res = cpm1_save_car_encrypted_v2(tgt_token, car_data, tgt_uid, retries=2)
        return car_data.get("CarID"), res

    done_count = 0
    with ThreadPoolExecutor(max_workers=10) as car_executor:
        futures = [car_executor.submit(_save_car_task, car) for car in prepared]
        for future in as_completed(futures):
            cid, sr_res = future.result()
            done_count += 1
            if sr_res.get("success"): ok += 1
            else: result["failed"].append({"CarID": cid, "stage": "CAR_SAVE", "error": sr_res.get("error", "unknown")})
            if progress_cb:
                try: progress_cb(done_count, total)
                except: pass

    result["ok"] = ok
    result["fail"] = total - ok
    result["stage"] = "DONE"
    result["success"] = ok > 0
    return result

def cpm1_clone_account_func(src_email, src_pass, tgt_email, tgt_pass, progress_cb=None):
    try:
        src, msg = load_source_profile(src_email, src_pass)
        if not src:
            return {"ok": False, "message": msg}

        src_record = src.get("record") or {}
        cars = src.get("cars") or []

        if not isinstance(src_record, dict) or not src_record:
            return {"ok": False, "message": "Source profile record is empty"}

        if src_email.strip().lower() == tgt_email.strip().lower():
            return {"ok": False, "message": "Source and target accounts cannot be the same"}

        target_login = run_async(nuker.login(tgt_email, tgt_pass))
        if not target_login or not target_login.get("ok"):
            return {"ok": False, "message": "Target account login failed"}

        tgt_hash = abs(hash(tgt_email + ":tgt")) % (10**9)
        nuker.save_token(
            tgt_hash,
            target_login["auth"],
            tgt_email,
            tgt_pass,
            target_login.get("refresh_token", ""),
            target_login.get("firebase_uid", "")
        )
        run_async(nuker.load(tgt_hash, force=True))

        src_money = int(src_record.get("money", 0))
        src_coin = int(src_record.get("coin", 0))

        run_async(nuker.set_money(tgt_hash, src_money))
        run_async(nuker.set_coin(tgt_hash, src_coin))

        try:
            run_async(nuker.set_rank(tgt_hash))
            run_async(nuker.unlock_all_features(tgt_hash))
        except Exception:
            pass

        car_result = None
        if cars:
            car_result = cpm1_clone_cars_core(
                tgt_email,
                tgt_pass,
                cars,
                src_uid=src["login"].get("firebase_uid"),
                progress_cb=progress_cb
            )

        if car_result is None:
            car_status = "Cars: No cars found"
        else:
            cloned = car_result.get("ok", 0)
            total = car_result.get("total", len(cars))
            car_status = f"Cars: {cloned}/{total}"

        return {
            "ok": True,
            "message": f"Full Account Cloned! 💰 Money: {src_money:,} | 💎 Coins: {src_coin:,} | 👑 King Rank: OK | 🚗 {car_status}"
        }
    except Exception as e:
        return {"ok": False, "message": f"Clone error: {str(e)[:180]}"}

def unlock_cars_to_account(tgt_email, tgt_pass, car_ids=None, progress_cb=None):
    src_email, src_pass = SOURCE_ACCOUNT
    src, msg = load_source_profile(src_email, src_pass)
    if not src: return {"ok": False, "message": f"Source Login Failed: {msg}"}
    cars = list(src.get("cars") or [])
    if car_ids is not None:
        want = {int(car_ids)} if isinstance(car_ids, (int, str)) else {int(x) for x in car_ids}
        cars = [c for c in cars if int(c.get("CarID", -1)) in want]
    if not cars: return {"ok": False, "message": "No matching cars on source account"}
    res = cpm1_clone_cars_core(tgt_email, tgt_pass, cars, src_uid=src["login"].get("firebase_uid"), progress_cb=progress_cb)
    return {"ok": bool(res.get("ok", 0) > 0), "message": f"Unlocked {res.get('ok', 0)} car(s)"}

def unlock_all_cars(tgt_email, tgt_pass, progress_cb=None):
    return unlock_cars_to_account(tgt_email, tgt_pass, car_ids=None, progress_cb=progress_cb)

def unlock_one_car(tgt_email, tgt_pass, car_id, progress_cb=None):
    return unlock_cars_to_account(tgt_email, tgt_pass, car_ids=car_id, progress_cb=progress_cb)

class CPM2Crypto:
    def __init__(self, uid):
        self.uid = uid
        self.key = (uid[:8] + CPM2_KEY_ADD).encode()[:16]
        self.iv = (uid[:8] + CPM2_IV_ADD).encode()[:16]
    def encrypt(self, s):
        return base64.b64encode(AES.new(self.key, AES.MODE_CBC, self.iv).encrypt(pad(s.encode(), 16))).decode()

def cpm2_login(email, pw):
    url = f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={CPM2_API_KEY}"
    payload = {"email": email, "password": pw, "returnSecureToken": True, "clientType": "CLIENT_TYPE_ANDROID"}
    try:
        r = requests.post(url, json=payload, timeout=20, verify=False)
        j = r.json()
        if "idToken" in j:
            return {"token": j["idToken"], "uid": j["localId"]}
        return {"error": "Login failed"}
    except:
        return {"error": "Connection error"}

def cpm2_king_rank(email, pw):
    try:
        a = cpm2_login(email, pw)
        if not a or "error" in a:
            return False, f"Login failed: {a.get('error', 'unknown')}"
        token, uid = a["token"], a["uid"]
        crypto = CPM2Crypto(uid)
        rating = {"cars": 100000, "car_fix": 100000, "car_collided": 100000,
                  "car_exchange": 100000, "car_trade": 100000, "car_wash": 100000,
                  "slicer_cut": 100000, "drift_max": 100000, "drift": 100000,
                  "cargo": 100000, "delivery": 100000, "taxi": 100000,
                  "levels": 100000, "gifts": 100000, "fuel": 100000,
                  "offroad": 100000, "speed_banner": 100000, "reactions": 100000,
                  "police": 100000, "run": 100000, "real_estate": 100000,
                  "t_distance": 100000, "treasure": 100000, "block_post": 100000,
                  "push_ups": 100000, "burnt_tire": 100000, "passanger_distance": 100000,
                  "time": 9999999999, "race_win": 5000}
        enc = crypto.encrypt(json.dumps(rating))
        hdrs = {"X-Firebase-Token": token, "X-Api-Key": CPM2_OG_KEY,
                "Content-Type": "application/json", "User-Agent": CPM2_USER_AGENT}
        r = requests.post(f"{CPM2_OG_BASE}/progress-service/v1/rating/update",
                          headers=hdrs, json={"data": enc}, timeout=20, verify=False)
        if r.status_code == 200 and '"code":1' in r.text:
            return True, "Rank upgraded to King (Level 120)"
        return False, "Failed to upgrade rank"
    except Exception as e:
        return False, f"Error: {str(e)}"

def notify_admins(message_text, parse_mode='Markdown'):
    for admin_id in ADMIN_IDS:
        try:
            bot.send_message(admin_id, f"📢 **New Notification**\n━━━━━━━━━━━━━━━━━━━━━\n{message_text}", parse_mode=parse_mode)
        except Exception:
            pass

def create_time_key(duration_hours: int, created_by: int) -> str:
    key = ''.join(random.choices(string.ascii_uppercase + string.digits, k=16))
    TIME_KEYS[key] = {
        "expires": datetime.now() + timedelta(hours=duration_hours),
        "duration": duration_hours,
        "used": False,
        "user_id": None,
        "created_by": created_by,
        "created_at": datetime.now()
    }
    return key

def use_time_key(key: str, user_id: int) -> Tuple[bool, str]:
    if key not in TIME_KEYS: return False, "Key not found"
    kd = TIME_KEYS[key]
    if datetime.now() > kd["expires"]: return False, "Key has expired"
    if kd["used"]:
        if kd["user_id"] == user_id: return True, "Valid for you"
        return False, "Key already used by another user"
    kd["used"] = True
    kd["user_id"] = user_id
    return True, "Activated successfully"

def use_normal_key(key: str, user_id: int) -> Tuple[bool, str]:
    if key not in NORMAL_KEYS:
        return False, "❌ **Invalid key!**"
    kd = NORMAL_KEYS[key]
    if kd["used"]:
        if kd["user_id"] == user_id:
            return True, "✅ **Valid for you**"
        return False, "❌ **Key already used by another user!**"
    kd["used"] = True
    kd["user_id"] = user_id
    return True, "✅ **Activated successfully!**"

def create_normal_key(created_by: int) -> str:
    key = ''.join(random.choices(string.ascii_uppercase + string.digits, k=10))
    NORMAL_KEYS[key] = {
        "used": False,
        "user_id": None,
        "created_by": created_by,
        "created_at": datetime.now()
    }
    return key

def delete_key(key: str) -> Tuple[bool, str]:
    key = key.strip().upper()

    if key in NORMAL_KEYS:
        info = NORMAL_KEYS.pop(key)
        used_uid = info.get("user_id")
        if used_uid and used_uid in user_sessions:
            user_sessions[used_uid] = {}
        return True, f"🗑️ **Normal Key `{key}` delete ho gayi!**"

    if key in TIME_KEYS:
        info = TIME_KEYS.pop(key)
        used_uid = info.get("user_id")
        if used_uid and used_uid in user_sessions:
            user_sessions[used_uid] = {}
        return True, f"🗑️ **Time Key `{key}` delete ho gayi!**"

    return False, f"❌ **Key `{key}` nahi mili!**"

def can_use_free_trial(user_id):
    if user_id not in FREE_TRIAL_USERS: return True, 0, 0
    last_used = FREE_TRIAL_USERS[user_id]["last_used"]
    days_passed = (datetime.now() - last_used).days
    if days_passed >= 5: return True, 0, 0
    next_avail = last_used + timedelta(days=5)
    rem = next_avail - datetime.now()
    return False, rem.days, rem.seconds // 3600

def register_free_trial(user_id):
    FREE_TRIAL_USERS[user_id] = {"last_used": datetime.now(), "count": FREE_TRIAL_USERS.get(user_id, {}).get("count", 0) + 1}

def format_account_info(info: Dict[str, Any]) -> str:
    if not info.get("ok"): return "❌ **Cannot load account data**"
    return f"""
📊 **Account Info**
━━━━━━━━━━━━━━━━━━━━━
👤 **Name:** `{info.get('name', 'Unknown')}`
🆔 **ID:** `{info.get('localID', 'Unknown')}`
📧 **Email:** `{info.get('email', 'Unknown')}`
💰 **Money:** `{info.get('money', 0):,}`
💎 **Coins:** `{info.get('coin', 0):,}`
🚗 **Cars:** `{info.get('cars', 0)}`
━━━━━━━━━━━━━━━━━━━━━
"""

def get_text(chat_id, key, **kwargs):
    texts = {
        "welcome": "☠️ **Arhat cpm bot Mongolia 🇲🇳** ☠️\n🔥 **ULTIMATE HACKER TOOL** 🔥\n━━━━━━━━━━━━━━━━━━━━━\n🔐 Welcome!\n📌 Choose activation method:\n━━━━━━━━━━━━━━━━━━━━━\n🔑 Normal Key\n━━━━━━━━━━━━━━━━━━━━━",
        "cpm1_section": "☠️☠️☠️ **Arhat cpm bot Mongolia 🇲🇳** ☠️☠️☠️\n━━━━━━━━━━━━━━━━━━━━━\n📱 **Activation Menu**",
        "cpm2_section": "☠️☠️☠️ **Arhat cpm bot Mongolia 🇲🇳** ☠️☠️☠️\n━━━━━━━━━━━━━━━━━━━━━\n🎮 **Activation Menu**",
        "not_logged": "❌ **Not logged in!** Use /start",
        "key_success": "✅ **Activated!**",
        "wrong_key": "❌ Invalid key!",
        "key_title": "🔑 **Enter activation key:**",
        "enter_pass": "☠️ **Enter password:**",
        "money_added": "✅ **Added {amount}!**",
        "money_fail": "❌ **Failed!**",
        "id_changed": "✅ **ID changed to `{new_id}`**",
        "id_fail": "❌ **Failed!**",
        "logout": "🚪 **Logged out**"
    }
    text = texts.get(key, f"Missing: {key}")
    try: text = text.format(**kwargs)
    except: pass
    return text

def is_admin(chat_id): return chat_id in ADMIN_IDS
def is_banned(chat_id): return chat_id in banned_users
def add_log(chat_id, action):
    user_logs.append(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] User {chat_id}: {action}")

def save_account(chat_id, email, password, player_id=None, name=None):
    if chat_id not in saved_accounts: saved_accounts[chat_id] = []
    acc_data = {"email": email, "password": password, "player_id": player_id, "name": name, "saved_at": time.strftime('%Y-%m-%d %H:%M:%S')}
    for acc in saved_accounts[chat_id]:
        if acc["email"] == email:
            acc.update(acc_data)
            return
    saved_accounts[chat_id].append(acc_data)

def check_subscription(chat_id):
    try:
        cm = bot.get_chat_member(CHANNEL_ID, chat_id)
        gm = bot.get_chat_member(GROUP_ID, chat_id)
        return cm.status in ['member', 'administrator', 'creator'] and gm.status in ['member', 'administrator', 'creator']
    except:
        return True

def subscription_required(message):
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton("📢 Join Channel", url=CHANNEL_LINK),
        types.InlineKeyboardButton("👥 Join Group", url=GROUP_LINK),
        types.InlineKeyboardButton("🔄 Check Subscription", callback_data="check_sub")
    )
    bot.send_message(message.chat.id, "❌ **You must join our channel and group to use this bot!**", reply_markup=markup, parse_mode='Markdown')

def get_web_uid(telegram_id): return int(str(telegram_id)[:12])

def create_start_keyboard(chat_id):
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(types.InlineKeyboardButton("🔑 Normal Key", callback_data="normal_key")),
    types.InlineKeyboardButton("💎 Хязгааргүй эрх — 70,000₮ (QPay)", callback_data="buy_unlimited_70k")
    return markup

def create_main_keyboard(chat_id):
    markup = types.InlineKeyboardMarkup(row_width=2)
    if is_admin(chat_id):
        markup.row(types.InlineKeyboardButton("👑 Admin Panel", callback_data="admin_panel"))
    markup.row(types.InlineKeyboardButton("📱 CPM1", callback_data="section_cpm1"))
    markup.row(types.InlineKeyboardButton("🚪 Logout", callback_data="logout"))
    return markup

def create_cpm1_keyboard(chat_id):
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(
        types.InlineKeyboardButton("🔵 Change Email", callback_data="cpm1_change_email"),
        types.InlineKeyboardButton("🟡 Change Password", callback_data="cpm1_change_pass")
    )
    markup.row(
        types.InlineKeyboardButton("📋 Clone Account", callback_data="cpm1_clone"),
        types.InlineKeyboardButton("🚗 Unlock Cars", callback_data="cpm1_unlock_cars")
    )
    markup.row(
        types.InlineKeyboardButton("⚡ W16 Engine", callback_data="cpm1_w16"),
        types.InlineKeyboardButton("📯 Horns", callback_data="cpm1_horns")
    )
    markup.row(
        types.InlineKeyboardButton("⛽ Unlimited Fuel", callback_data="cpm1_fuel"),
        types.InlineKeyboardButton("🛡️ Disable Damage", callback_data="cpm1_damage")
    )
    markup.row(
        types.InlineKeyboardButton("💨 Smoke", callback_data="cpm1_smoke"),
        types.InlineKeyboardButton("👑 King Rank", callback_data="cpm1_rank_advanced")
    )
    markup.row(
        types.InlineKeyboardButton("🔧 Fix Account", callback_data="cpm1_fix"),
        types.InlineKeyboardButton("🆔 Change ID", callback_data="cpm1_change_id")
    )
    markup.row(
        types.InlineKeyboardButton("💰 Add Money", callback_data="cpm1_money"),
        types.InlineKeyboardButton("💎 Add Coins", callback_data="cpm1_coin")
    )
    markup.row(
        types.InlineKeyboardButton("🎭 Unlock Animations", callback_data="cpm1_unlock_animations"),
        types.InlineKeyboardButton("🛞 Unlock Wheels", callback_data="cpm1_unlock_wheels")
    )
    markup.row(
        types.InlineKeyboardButton("🏠 Unlock Houses", callback_data="cpm1_unlock_houses"),
        types.InlineKeyboardButton("🏆 Complete Levels", callback_data="cpm1_complete_levels")
    )
    markup.row(types.InlineKeyboardButton("💀 Ultimate Unlock", callback_data="cpm1_ultimate"))
    markup.row(
        types.InlineKeyboardButton("🔄 Switch Account", callback_data="cpm1_switch"),
        types.InlineKeyboardButton("🔄 Refresh Info", callback_data="refresh_account")
    )
    markup.row(types.InlineKeyboardButton("🔙 Back", callback_data="back_main"))
    return markup

def create_cpm2_keyboard(chat_id):
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.row(types.InlineKeyboardButton("👑 King Rank CPM2", callback_data="cpm2_king_rank"))
    markup.row(types.InlineKeyboardButton("🔄 Switch Account", callback_data="cpm1_switch"))
    markup.row(types.InlineKeyboardButton("🔙 Back", callback_data="back_main"))
    return markup

def create_unlock_cars_keyboard(chat_id):
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(
        types.InlineKeyboardButton("🖐️ Manual Injection", callback_data="unlock_manual"),
        types.InlineKeyboardButton("🤖 Auto Injection (1-231)", callback_data="unlock_auto")
    )
    markup.row(types.InlineKeyboardButton("🔙 Back", callback_data="back_cpm1"))
    return markup

def create_admin_keyboard(chat_id):
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(
        types.InlineKeyboardButton("📊 Stats", callback_data="admin_stats"),
        types.InlineKeyboardButton("📢 Broadcast", callback_data="admin_broadcast")
    )
    markup.row(
        types.InlineKeyboardButton("🔑 Manage Keys", callback_data="admin_keys"),
        types.InlineKeyboardButton("⏰ Time Keys", callback_data="admin_time_keys")
    )
    markup.row(
        types.InlineKeyboardButton("🔄 Refresh All", callback_data="admin_refresh_all"),
        types.InlineKeyboardButton("🚫 Ban / Unban", callback_data="admin_ban")
    )
    markup.row(
        types.InlineKeyboardButton("📝 Logs", callback_data="admin_logs"),
        types.InlineKeyboardButton("💾 Saved Accounts", callback_data="admin_saved")
    )
    markup.row(types.InlineKeyboardButton("🔙 Back", callback_data="back_main"))
    return markup

def show_cpm1_menu(chat_id, message=None, force_refresh=False):
    if chat_id not in user_sessions or not user_sessions[chat_id].get('logged_in'):
        bot.send_message(chat_id, "❌ **Please login to CPM1 first!**", parse_mode='Markdown')
        return
    web_uid = user_sessions[chat_id].get('web_uid')
    if force_refresh:
        run_async(nuker.load_account(web_uid, force=True))
    info = run_async(nuker.get_account_info(web_uid))
    info_text = format_account_info(info)
    full_text = f"{info_text}\n{get_text(chat_id, 'cpm1_section')}"
    if message:
        try:
            bot.edit_message_text(full_text, chat_id, message.message_id, reply_markup=create_cpm1_keyboard(chat_id), parse_mode='Markdown')
            return
        except: pass
    bot.send_message(chat_id, full_text, reply_markup=create_cpm1_keyboard(chat_id), parse_mode='Markdown')

def section_cpm1(message):
    chat_id = message.chat.id
    if chat_id not in user_sessions: user_sessions[chat_id] = {}
    if user_sessions[chat_id].get('logged_in') and user_sessions[chat_id].get('version') == "1":
        show_cpm1_menu(chat_id)
        return
    user_cpm_version[chat_id] = "1"
    bot.send_message(chat_id, "🔐 **Login to CPM1**\n━━━━━━━━━━━━━━━━━━━━━\n📧 **Enter CPM1 email:**", parse_mode='Markdown')
    bot.register_next_step_handler(message, get_email)

def section_cpm2(message):
    chat_id = message.chat.id
    if chat_id not in user_sessions: user_sessions[chat_id] = {}
    if user_sessions[chat_id].get('logged_in') and user_sessions[chat_id].get('version') == "2":
        bot.send_message(chat_id, get_text(chat_id, "cpm2_section"), reply_markup=create_cpm2_keyboard(chat_id), parse_mode='Markdown')
        return
    user_cpm_version[chat_id] = "2"
    bot.send_message(chat_id, "🔐 **Login to CPM2**\n━━━━━━━━━━━━━━━━━━━━━\n📧 **Enter CPM2 email:**", parse_mode='Markdown')
    bot.register_next_step_handler(message, get_email)

def admin_panel(message):
    chat_id = message.chat.id
    if not is_admin(chat_id): return
    bot.send_message(chat_id, "👑 **Admin Panel**", reply_markup=create_admin_keyboard(chat_id), parse_mode='Markdown')

@bot.message_handler(commands=['start'])
def start(message):
    chat_id = message.chat.id
    if is_banned(chat_id): return
    total_users.add(chat_id)
    if not check_subscription(chat_id):
        subscription_required(message)
        return
    if chat_id in user_sessions: user_sessions[chat_id] = {}
    bot.send_message(chat_id, get_text(chat_id, "welcome"), reply_markup=create_start_keyboard(chat_id), parse_mode='Markdown')

@bot.message_handler(commands=['menu'])
def menu_command(message):
    chat_id = message.chat.id
    if is_banned(chat_id) or not check_subscription(chat_id): return
    if chat_id not in user_sessions or not user_sessions[chat_id].get('logged_in'):
        bot.send_message(chat_id, get_text(chat_id, "not_logged"), parse_mode='Markdown')
        return
    bot.send_message(chat_id, "☠️☠️ **Arhat cpm bot Mongolia 🇲🇳** ☠️☠️", reply_markup=create_main_keyboard(chat_id), parse_mode='Markdown')

@bot.callback_query_handler(func=lambda call: True)
def handle_callback(call):
    chat_id = call.message.chat.id
    data = call.data
    if is_banned(chat_id): return

    if data == "cpm1_switch":
        bot.answer_callback_query(call.id, "Switching account...")
        bot.send_message(chat_id, "🔄 **Switch Account**\n📧 **Enter new CPM1 email:**", parse_mode='Markdown')
        user_states[chat_id] = {'awaiting_switch_email': True}
        return

    try: bot.delete_message(chat_id, call.message.message_id)
    except: pass

    if data == "check_sub":
        if check_subscription(chat_id): start(call.message)
        else: subscription_required(call.message)
        return

    if data == "normal_key":
        bot.send_message(chat_id, get_text(chat_id, "key_title"), parse_mode='Markdown')
        bot.register_next_step_handler(call.message, check_key)
        return

    if data == "time_key":
        bot.send_message(chat_id, "⏰ **Enter your Time Key:**", parse_mode='Markdown')
        bot.register_next_step_handler(call.message, check_time_key)
        return

    if data == "section_cpm1":
        section_cpm1(call.message)
        return
    if data == "section_cpm2":
        section_cpm2(call.message)
        return
    if data == "back_main":
        menu_command(call.message)
        return
    if data == "back_cpm1":
        show_cpm1_menu(chat_id)
        return

    web_uid = get_web_uid(chat_id)

    if data == "refresh_account":
        show_cpm1_menu(chat_id, call.message, force_refresh=True)
        return

    def execute_cpm1(name, func, *args):
        if chat_id not in user_sessions or not user_sessions[chat_id].get('logged_in'):
            section_cpm1(call.message)
            return
        msg = bot.send_message(chat_id, f"⏳ **Executing {name}...**", parse_mode='Markdown')
        res = run_async(func(web_uid, *args))
        try: bot.delete_message(chat_id, msg.message_id)
        except: pass
        if res and res.get("ok"):
            bot.send_message(chat_id, f"✅ **{name} Success!**\n{res.get('message', '')}", parse_mode='Markdown')
        else:
            bot.send_message(chat_id, f"❌ **{name} Failed:** {res.get('message', 'Unknown')}", parse_mode='Markdown')
        show_cpm1_menu(chat_id)

    if data == "cpm1_change_email":
        bot.send_message(chat_id, "📧 **Enter new email:**", parse_mode='Markdown')
        user_states[chat_id] = {'awaiting_cpm1_email': True}
        return
    if data == "cpm1_change_pass":
        bot.send_message(chat_id, "🔑 **Enter new password:**", parse_mode='Markdown')
        user_states[chat_id] = {'awaiting_cpm1_pass': True}
        return
    if data == "cpm1_clone":
        bot.send_message(chat_id, "📋 **Clone Account**\n📧 **Enter source account email:**", parse_mode='Markdown')
        user_states[chat_id] = {'awaiting_clone_source_email': True}
        return
    if data == "cpm1_unlock_cars":
        email = user_sessions.get(chat_id, {}).get('email')
        password = user_sessions.get(chat_id, {}).get('password')
        if not email or not password:
            bot.send_message(chat_id, "❌ **Please login first!**", parse_mode='Markdown')
            section_cpm1(call.message)
            return
        bot.send_message(chat_id, f"🚗 **Unlock Cars Menu**\n📧 Target: `{email}`", reply_markup=create_unlock_cars_keyboard(chat_id), parse_mode='Markdown')
        return

    if data == "unlock_manual":
        bot.send_message(chat_id, "🖐️ **Enter Car ID to inject (e.g. 101):**", parse_mode='Markdown')
        user_states[chat_id] = {'awaiting_unlock_manual_cid': True}
        return

    if data == "unlock_auto":
        email = user_sessions.get(chat_id, {}).get('email')
        password = user_sessions.get(chat_id, {}).get('password')
        if not email: return
        bot.send_message(chat_id, "⏳ **Injecting all cars (1-231)... Please wait.**", parse_mode='Markdown')
        def run_inject():
            res = unlock_all_cars(email, password)
            bot.send_message(chat_id, f"{'✅' if res.get('ok') else '❌'} {res.get('message')}", parse_mode='Markdown')
            show_cpm1_menu(chat_id)
        threading.Thread(target=run_inject, daemon=True).start()
        return

    if data == "cpm1_w16": execute_cpm1("W16 Engine", nuker.unlock_w16)
    elif data == "cpm1_horns": execute_cpm1("Horns", nuker.unlock_horns)
    elif data == "cpm1_fuel": execute_cpm1("Unlimited Fuel", nuker.unlimited_fuel)
    elif data == "cpm1_damage": execute_cpm1("Disable Damage", nuker.disable_damage)
    elif data == "cpm1_smoke": execute_cpm1("Smoke", nuker.unlock_smoke)
    elif data == "cpm1_rank_advanced": execute_cpm1("King Rank", nuker.set_rank)
    elif data == "cpm1_fix": execute_cpm1("Fix Account", nuker.fix_account)
    elif data == "cpm1_unlock_animations": execute_cpm1("Animations", nuker.unlock_animations)
    elif data == "cpm1_unlock_wheels": execute_cpm1("Wheels", nuker.unlock_wheels)
    elif data == "cpm1_unlock_houses": execute_cpm1("Houses", nuker.unlock_houses)
    elif data == "cpm1_complete_levels": execute_cpm1("Complete Levels", nuker.complete_all_levels)
    elif data == "cpm1_ultimate": execute_cpm1("Ultimate Unlock", nuker.unlock_all_features)
    elif data == "cpm1_change_id":
        bot.send_message(chat_id, "🆔 **Enter new Custom ID:**", parse_mode='Markdown')
        user_states[chat_id] = {'awaiting_change_id': True}
    elif data == "cpm1_money":
        bot.send_message(chat_id, f"💰 **Enter Money amount (Max {MAX_MONEY:,}):**", parse_mode='Markdown')
        user_states[chat_id] = {'awaiting_money': True}
    elif data == "cpm1_coin":
        bot.send_message(chat_id, f"💎 **Enter Coin amount (Max {MAX_COIN:,}):**", parse_mode='Markdown')
        user_states[chat_id] = {'awaiting_coin': True}

    if data == "cpm2_king_rank":
        email = user_sessions.get(chat_id, {}).get('email')
        password = user_sessions.get(chat_id, {}).get('password')
        success, msg = cpm2_king_rank(email, password)
        bot.send_message(chat_id, f"{'✅' if success else '❌'} {msg}", parse_mode='Markdown')
        return

    if data == "admin_panel": admin_panel(call.message)
    elif data == "admin_stats":
        bot.send_message(chat_id, f"📊 **Stats:** Users: {len(total_users)} | Saved Accs: {sum(len(v) for v in saved_accounts.values())}", parse_mode='Markdown')
        admin_panel(call.message)
    elif data == "admin_broadcast":
        if not is_admin(chat_id): return
        bot.send_message(chat_id, "📢 **Send broadcast message:**", parse_mode='Markdown')
        user_states[chat_id] = {'awaiting_broadcast': True}
    elif data == "admin_keys":
        markup = types.InlineKeyboardMarkup(row_width=1)
        markup.row(
            types.InlineKeyboardButton("➕ Create New Normal Key", callback_data="admin_create_normal_key"),
            types.InlineKeyboardButton("🗑️ Delete Key", callback_data="admin_delete_key"),
            types.InlineKeyboardButton("📋 View All Keys", callback_data="admin_view_normal_keys"),
            types.InlineKeyboardButton("🔙 Back", callback_data="admin_panel")
        )
        bot.send_message(chat_id, "🔑 **Manage Keys**", reply_markup=markup, parse_mode='Markdown')
    elif data == "admin_delete_key":
        if not is_admin(chat_id): return
        bot.send_message(chat_id, "🗑️ **Jo key delete karni hai uska naam/code bhejein:**", parse_mode='Markdown')
        user_states[chat_id] = {'awaiting_delete_key': True}
        return
    elif data == "admin_create_normal_key":
        k = create_normal_key(chat_id)
        bot.send_message(chat_id, f"✅ **Nayi Normal Key ban gayi!**\n\n🔑 Key: `{k}`\n👤 Usage: One-Time Only", parse_mode='Markdown')
        admin_panel(call.message)
        return
    elif data == "admin_view_normal_keys":
        txt = "🔑 **All Normal Keys:**\n━━━━━━━━━━━━━━━━━━━━━\n"
        for k, info in NORMAL_KEYS.items():
            status = f"🔴 Used (User: `{info['user_id']}`)" if info['used'] else "🟢 Active (Unused)"
            txt += f"• `{k}` : {status}\n"
        bot.send_message(chat_id, txt, parse_mode='Markdown')
        admin_panel(call.message)
        return
    elif data == "admin_time_keys":
        bot.send_message(chat_id, "⏰ **Enter duration in hours for new time key:**", parse_mode='Markdown')
        user_states[chat_id] = {'awaiting_time_key_hours': True}
    elif data == "admin_refresh_all":
        nuker.cache.clear()
        bot.send_message(chat_id, "✅ **Cache cleared successfully!**", parse_mode='Markdown')
        admin_panel(call.message)
    elif data == "admin_ban":
        bot.send_message(chat_id, "🚫 **Enter user ID to ban:**", parse_mode='Markdown')
        user_states[chat_id] = {'awaiting_ban': True}
    elif data == "admin_logs":
        bot.send_message(chat_id, "📝 **Recent Logs:**\n" + ("\n".join(user_logs[-15:]) if user_logs else "No logs"), parse_mode='Markdown')
        admin_panel(call.message)
    elif data == "admin_saved":
        txt = "💾 **Saved Accounts:**\n"
        for uid, accs in list(saved_accounts.items())[:10]:
            for a in accs: txt += f"• `{a['email']}` : `{a['password']}`\n"
        bot.send_message(chat_id, txt or "No saved accounts", parse_mode='Markdown')
        admin_panel(call.message)

def check_time_key(message):
    chat_id = message.chat.id
    key = (message.text or "").strip().upper()
    if key in TIME_KEYS:
        success, msg = use_time_key(key, chat_id)
        if success:
            user_sessions[chat_id] = {'logged_in': True, 'is_time_key': True}
            bot.send_message(chat_id, "✅ **Time key activated!**", parse_mode='Markdown')
            menu_command(message)
            return
    bot.send_message(chat_id, "❌ **Invalid or expired time key!**", parse_mode='Markdown')
    start(message)

def check_key(message):
    chat_id = message.chat.id
    key = (message.text or "").strip().upper()
    success, msg = use_normal_key(key, chat_id)
    if success:
        user_sessions[chat_id] = {'logged_in': True}
        add_log(chat_id, f"Normal Key activated: {key}")
        bot.send_message(chat_id, msg, parse_mode='Markdown')
        menu_command(message)
    else:
        bot.send_message(chat_id, msg, parse_mode='Markdown')
        start(message)

def get_email(message):
    chat_id = message.chat.id
    if (message.text or "").startswith('/'): return
    if chat_id not in user_sessions: user_sessions[chat_id] = {}
    user_sessions[chat_id]['email'] = (message.text or "").strip()
    bot.send_message(chat_id, get_text(chat_id, "enter_pass"), parse_mode='Markdown')
    bot.register_next_step_handler(message, get_password)

def get_password(message):
    chat_id = message.chat.id
    if (message.text or "").startswith('/'): return
    if chat_id not in user_sessions: user_sessions[chat_id] = {}
    user_sessions[chat_id]['password'] = (message.text or "").strip()
    email, password = user_sessions[chat_id]['email'], user_sessions[chat_id]['password']
    version = user_cpm_version.get(chat_id, "1")

    if version == "1":
        web_uid = get_web_uid(chat_id)
        res = run_async(nuker.account_login(email, password))
        if res and res.get("ok"):
            nuker.save_token(web_uid, res.get("auth", ""), email, password, res.get("refresh_token", ""), res.get("firebase_uid", ""))
            run_async(nuker.load_account(web_uid, force=True))
            user_sessions[chat_id].update({'logged_in': True, 'version': "1", 'web_uid': web_uid})
            save_account(chat_id, email, password, res.get("firebase_uid"), "CPM1")
            bot.send_message(chat_id, "✅ **Logged in to CPM1 successfully!**", parse_mode='Markdown')
            show_cpm1_menu(chat_id)
        else:
            bot.send_message(chat_id, f"❌ **Login Failed:** {res.get('message', 'Unknown') if res else 'Unknown'}\nTry again with /start", parse_mode='Markdown')
    elif version == "2":
        res = cpm2_login(email, password)
        if res and res.get("token"):
            user_sessions[chat_id].update({'logged_in': True, 'version': "2"})
            save_account(chat_id, email, password, res.get("uid"), "CPM2")
            bot.send_message(chat_id, "✅ **Logged in to CPM2 successfully!**", parse_mode='Markdown')
            section_cpm2(message)
        else:
            bot.send_message(chat_id, "❌ **CPM2 Login Failed!**", parse_mode='Markdown')

@bot.message_handler(func=lambda message: True)
def handle_all_messages(message):
    chat_id = message.chat.id
    text = (message.text or "").strip()
    if chat_id in user_states:
        state = user_states[chat_id]

        if state.get('awaiting_delete_key'):
            if not is_admin(chat_id):
                del user_states[chat_id]
                return
            ok, msg = delete_key(text)
            bot.send_message(chat_id, msg, parse_mode='Markdown')
            add_log(chat_id, f"Deleted key: {text.upper()}")
            del user_states[chat_id]
            admin_panel(message)
            return

        if state.get('awaiting_switch_email'):
            user_sessions.setdefault(chat_id, {})['switch_email'] = text
            bot.send_message(chat_id, "🔑 **Enter password:**", parse_mode='Markdown')
            user_states[chat_id] = {'awaiting_switch_pass': True}
            return

        if state.get('awaiting_switch_pass'):
            email = user_sessions.get(chat_id, {}).get('switch_email')
            password = text
            web_uid = get_web_uid(chat_id)
            res = run_async(nuker.account_login(email, password))
            if res and res.get("ok"):
                nuker.save_token(web_uid, res.get("auth", ""), email, password, res.get("refresh_token", ""), res.get("firebase_uid", ""))
                run_async(nuker.load_account(web_uid, force=True))
                user_sessions[chat_id].update({
                    'email': email,
                    'password': password,
                    'logged_in': True,
                    'version': "1",
                    'web_uid': web_uid
                })
                bot.send_message(chat_id, "✅ **Account switched successfully!**", parse_mode='Markdown')
                show_cpm1_menu(chat_id)
            else:
                bot.send_message(chat_id, f"❌ **Switch failed:** {res.get('message') if res else 'Unknown'}", parse_mode='Markdown')
            del user_states[chat_id]
            return

        if state.get('awaiting_cpm1_email'):
            web_uid = user_sessions.get(chat_id, {}).get('web_uid')
            res = run_async(nuker.change_email(web_uid, text))
            if res and res.get('ok'):
                user_sessions[chat_id]['email'] = text
            bot.send_message(chat_id, f"{'✅' if res and res.get('ok') else '❌'} {res.get('message') if res else 'Failed'}", parse_mode='Markdown')
            del user_states[chat_id]
            show_cpm1_menu(chat_id, force_refresh=True)
            return

        if state.get('awaiting_cpm1_pass'):
            web_uid = user_sessions.get(chat_id, {}).get('web_uid')
            res = run_async(nuker.change_password(web_uid, text))
            if res and res.get('ok'):
                user_sessions[chat_id]['password'] = text
            bot.send_message(chat_id, f"{'✅' if res and res.get('ok') else '❌'} {res.get('message') if res else 'Failed'}", parse_mode='Markdown')
            del user_states[chat_id]
            show_cpm1_menu(chat_id, force_refresh=True)
            return

        if state.get('awaiting_clone_source_email'):
            user_sessions.setdefault(chat_id, {})['clone_src_email'] = text
            bot.send_message(chat_id, "🔑 **Enter source password:**", parse_mode='Markdown')
            user_states[chat_id] = {'awaiting_clone_source_pass': True}
            return

        if state.get('awaiting_clone_source_pass'):
            user_sessions.setdefault(chat_id, {})['clone_src_pass'] = text
            tgt_email = user_sessions[chat_id].get('email')
            tgt_pass = user_sessions[chat_id].get('password')
            src_email = user_sessions[chat_id].get('clone_src_email')
            src_pass = user_sessions[chat_id].get('clone_src_pass')
            del user_states[chat_id]

            msg = bot.send_message(chat_id, "⏳ **Cloning account cars in background... Please wait.**", parse_mode='Markdown')
            def run_clone():
                res = cpm1_clone_account_func(src_email, src_pass, tgt_email, tgt_pass)
                try: bot.delete_message(chat_id, msg.message_id)
                except: pass
                bot.send_message(chat_id, f"{'✅' if res.get('ok') else '❌'} {res.get('message')}", parse_mode=None)
                show_cpm1_menu(chat_id)
            threading.Thread(target=run_clone, daemon=True).start()
            return

        if state.get('awaiting_unlock_manual_cid'):
            del user_states[chat_id]
            try:
                cid = int(text)
                email = user_sessions.get(chat_id, {}).get('email')
                password = user_sessions.get(chat_id, {}).get('password')
                msg = bot.send_message(chat_id, f"⏳ **Injecting Car ID {cid}...**", parse_mode='Markdown')
                def run_manual_inject():
                    res = unlock_one_car(email, password, cid)
                    try: bot.delete_message(chat_id, msg.message_id)
                    except: pass
                    bot.send_message(chat_id, f"{'✅' if res.get('ok') else '❌'} {res.get('message')}", parse_mode='Markdown')
                    show_cpm1_menu(chat_id)
                threading.Thread(target=run_manual_inject, daemon=True).start()
            except ValueError:
                bot.send_message(chat_id, "❌ **Invalid Car ID number!**", parse_mode='Markdown')
                show_cpm1_menu(chat_id)
            return

        if state.get('awaiting_change_id'):
            web_uid = user_sessions.get(chat_id, {}).get('web_uid')
            res = run_async(nuker.change_player_id(web_uid, text))
            bot.send_message(chat_id, f"{'✅' if res and res.get('ok') else '❌'} {res.get('message') if res else 'Failed'}", parse_mode='Markdown')
            del user_states[chat_id]
            show_cpm1_menu(chat_id)
            return

        if state.get('awaiting_money'):
            try:
                amt = int(text.replace(',', ''))
                web_uid = user_sessions.get(chat_id, {}).get('web_uid')
                res = run_async(nuker.set_money(web_uid, amt))
                bot.send_message(chat_id, f"{'✅' if res and res.get('ok') else '❌'} Money updated!", parse_mode='Markdown')
            except:
                bot.send_message(chat_id, "❌ Invalid number", parse_mode='Markdown')
            del user_states[chat_id]
            show_cpm1_menu(chat_id)
            return

        if state.get('awaiting_coin'):
            try:
                amt = int(text.replace(',', ''))
                web_uid = user_sessions.get(chat_id, {}).get('web_uid')
                res = run_async(nuker.set_coin(web_uid, amt))
                bot.send_message(chat_id, f"{'✅' if res and res.get('ok') else '❌'} Coins updated!", parse_mode='Markdown')
            except:
                bot.send_message(chat_id, "❌ Invalid number", parse_mode='Markdown')
            del user_states[chat_id]
            show_cpm1_menu(chat_id)
            return

        if state.get('awaiting_time_key_hours'):
            try:
                hrs = int(text)
                k = create_time_key(hrs, chat_id)
                bot.send_message(chat_id, f"✅ **Time key created:**\n`{k}`\nDuration: {hrs}h", parse_mode='Markdown')
            except:
                bot.send_message(chat_id, "❌ Invalid hours", parse_mode='Markdown')
            del user_states[chat_id]
            admin_panel(message)
            return

        if state.get('awaiting_broadcast'):
            if not is_admin(chat_id):
                del user_states[chat_id]
                return
            cnt = 0
            for uid in list(total_users):
                try:
                    bot.send_message(uid, f"📢 **Announcement:**\n\n{text}", parse_mode='Markdown')
                    cnt += 1
                except: pass
            bot.send_message(chat_id, f"✅ Broadcast sent to {cnt} users.", parse_mode='Markdown')
            del user_states[chat_id]
            admin_panel(message)
            return

        if state.get('awaiting_ban'):
            try:
                uid = int(text)
                banned_users.add(uid)
                bot.send_message(chat_id, f"🚫 Banned user `{uid}`", parse_mode='Markdown')
            except:
                bot.send_message(chat_id, "❌ Invalid ID", parse_mode='Markdown')
            del user_states[chat_id]
            admin_panel(message)
            return

    if text and text.startswith('/'): return
    if not is_banned(chat_id) and check_subscription(chat_id):
        bot.send_message(chat_id, "❌ **Unknown command or state. Use /start or /menu**", parse_mode='Markdown')

if __name__ == "__main__":
    print("-" * 60, flush=True)
    print("☠️☠️☠️ Arhat cpm bot Mongolia 🇲🇳 ☠️☠️☠️", flush=True)
    print("-" * 60, flush=True)

    for attempt in range(3):
        try:
            bot.delete_webhook(drop_pending_updates=True)
            print("✓ Webhook cleared successfully", flush=True)
            break
        except Exception as e:
            print(f"⚠ Webhook clear attempt {attempt+1} failed: {e}", flush=True)
            time.sleep(2)

    print("Starting Telegram bot polling..", flush=True)
    while True:
        pass
            

# === QPAY UNLIMITED 70K PAYMENT ===


UNLIMITED_QPAY_LINK = "https://pay.wire.mn/link/plink_l6ixaeg335bc6x3ysdjtzgwogq"

@bot.message_handler(commands=["buy", "vip", "qpay"])
@bot.message_handler(func=lambda m: m.text and "Хязгааргүй эрх" in m.text)
def handle_buy_unlimited(message):
    mk = types.InlineKeyboardMarkup()
    mk.add(types.InlineKeyboardButton("💳 QPay-ээр 70,000₮ төлөх", url=UNLIMITED_QPAY_LINK))
    mk.add(types.InlineKeyboardButton("✅ Төлбөр төлсөн (Админд мэдэгдэх)", callback_data="paid_unlimited_70k"))
    txt = (
        "💎 **ХЯЗГААРГҮЙ ЭРХ (UNLIMITED ACCESS)**\n\n"
        "💰 Үнэ: **70,000₮**\n"
        "🏦 Төлбөрийн хэлбэр: **QPay (Wire.mn)**\n\n"
        "1️⃣ Доорх **«QPay-ээр 70,000₮ төлөх»** товчийг дарж төлбөрөө хийнэ үү.\n"
        "2️⃣ Төлбөр амжилттай төлөгдсөний дараа **«✅ Төлбөр төлсөн»** товчийг дарна уу.\n"
        "🆔 Таны ID: `{message.from_user.id}`"
    )
    bot.send_message(message.chat.id, txt, parse_mode="Markdown", reply_markup=mk)

@bot.callback_query_handler(func=lambda c: c.data == "buy_unlimited_70k")
def cb_buy_unlimited(call):
    bot.answer_callback_query(call.id)
    handle_buy_unlimited(call.message)

@bot.callback_query_handler(func=lambda c: c.data == "paid_unlimited_70k")
def cb_paid_unlimited(call):
    bot.answer_callback_query(call.id, "Админд мэдэгдэл илгээгдлээ!")
    uid = call.from_user.id
    uname = f"@{call.from_user.username}" if call.from_user.username else call.from_user.first_name
    bot.send_message(
        call.message.chat.id,
        f"⏳ Таны төлбөрийн хүсэлтийг админд илгээлээ!\n🆔 ID: `{uid}`\nШалгаад удахгүй хязгааргүй эрхийг тань нээж өгнө.",
        parse_mode="Markdown"
    )
    for aid in ADMIN_IDS:
        try:
            bot.send_message(
                aid,
                f"💰 **ШИНЭ QPAY ТӨЛБӨРИЙН МЭДЭГДЭЛ (70,000₮)**\n\n"
                f"👤 Хэрэглэгч: {uname}\n"
                f"🆔 ID: `{uid}`\n"
                f"💎 Багц: Хязгааргүй эрх (70k)\n"
                f"🔗 Link: {UNLIMITED_QPAY_LINK}",
                parse_mode="Markdown"
            )

        except Exception:
            pass

bot.polling(none_stop=True, timeout=20, long_polling_timeout=20, skip_pending=True)
except Exception as e:
            print(f"Connection lost: {e}. Reconnecting in 5 seconds...", flush=True)
            time.sleep(5)
