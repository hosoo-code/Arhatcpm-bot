"""Wire.mn hosted-checkout helpers (PaymentIntent -> Checkout Session -> verify)."""
import base64
import hashlib
import hmac
import json
import os
import threading
import time

import requests as rq

WIRE_API_BASE = "https://api.wire.mn/v1"


def wire(method, path, payload=None, idem=None):
    key = os.environ.get("WIRE_API_KEY", "")
    if not key:
        raise RuntimeError("WIRE_API_KEY тохируулаагүй байна")
    headers = {"Authorization": "Bearer " + key, "Content-Type": "application/json"}
    if idem:
        headers["Idempotency-Key"] = idem
    r = rq.request(method, WIRE_API_BASE + path, json=payload, headers=headers, timeout=25)
    try:
        body = r.json()
    except ValueError:
        body = {"message": (r.text or "")[:300]}
    if not r.ok:
        raise RuntimeError("Wire API %s: %s" % (r.status_code, body))
    return body


def create_wire_checkout(order_id, amount, description, back_url, metadata):
    pi = wire("POST", "/payment_intents",
              {"amount": int(amount), "currency": "MNT", "description": description,
               "metadata": dict(metadata, order_id=order_id)},
              idem=order_id + "-pi")
    pi_id = pi.get("id")
    if not pi_id:
        raise RuntimeError("PaymentIntent id missing")
    co = wire("POST", "/checkout/sessions",
              {"payment_intent": pi_id, "success_url": back_url, "cancel_url": back_url},
              idem=order_id + "-co")
    url = co.get("url", "")
    if not url.startswith("https://"):
        raise RuntimeError("checkout url invalid")
    return pi_id, url


# ------------------------------------------------------------------ QPay (merchant v2)
QPAY_BASE = os.environ.get("QPAY_BASE_URL", "https://merchant.qpay.mn/v2").rstrip("/")
_qtok = {"t": None, "exp": 0}
_qlock = threading.Lock()


def qpay_enabled():
    if os.environ.get("PAYMENT_PROVIDER", "").lower() == "wire":
        return False
    return all(os.environ.get(k) for k in ("QPAY_USERNAME", "QPAY_PASSWORD", "QPAY_INVOICE_CODE"))


def _qpay_token(force=False):
    with _qlock:
        if not force and _qtok["t"] and _qtok["exp"] > time.time() + 60:
            return _qtok["t"]
        basic = base64.b64encode(("%s:%s" % (os.environ["QPAY_USERNAME"], os.environ["QPAY_PASSWORD"])).encode()).decode()
        r = rq.post(QPAY_BASE + "/auth/token", headers={"Authorization": "Basic " + basic}, timeout=20)
        if not r.ok:
            raise RuntimeError("QPay auth %s: %s" % (r.status_code, r.text[:200]))
        j = r.json()
        _qtok["t"] = j["access_token"]
        _qtok["exp"] = time.time() + int(j.get("expires_in", 3600)) - 0  # expires_in may be absolute or relative
        if _qtok["exp"] > time.time() + 86400 * 365:  # absolute epoch returned
            _qtok["exp"] = float(j["expires_in"])
        return _qtok["t"]


def qpay(method, path, payload=None):
    for attempt in (0, 1):
        tok = _qpay_token(force=bool(attempt))
        r = rq.request(method, QPAY_BASE + path, json=payload,
                       headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json"}, timeout=25)
        if r.status_code == 401 and not attempt:
            continue
        try:
            body = r.json()
        except ValueError:
            body = {"message": (r.text or "")[:300]}
        if not r.ok:
            raise RuntimeError("QPay API %s: %s" % (r.status_code, body))
        return body


def create_qpay_invoice(order_id, amount, description, callback_url):
    j = qpay("POST", "/invoice", {
        "invoice_code": os.environ["QPAY_INVOICE_CODE"],
        "sender_invoice_no": order_id,
        "invoice_receiver_code": "terminal",
        "invoice_description": description[:200],
        "amount": int(amount),
        "callback_url": callback_url,
    })
    inv = j.get("invoice_id")
    if not inv:
        raise RuntimeError("QPay invoice_id missing")
    urls = [{"name": str(u.get("name", ""))[:40], "description": str(u.get("description", ""))[:60],
             "link": u.get("link", "")} for u in (j.get("urls") or []) if u.get("link")]
    data = {"provider": "qpay", "qr_image": j.get("qr_image", ""), "qr_text": j.get("qr_text", ""),
            "short_url": j.get("qPay_shortUrl", ""), "urls": urls}
    return inv, data


def create_checkout(order_id, amount, description, back_url, metadata, callback_url=None):
    """Returns (pi_id, url, pay_data). pay_data is a dict for QPay (QR + bank links) or None for Wire."""
    if qpay_enabled():
        inv, data = create_qpay_invoice(order_id, amount, description, callback_url or back_url)
        return inv, "", data
    pi_id, url = create_wire_checkout(order_id, amount, description, back_url, metadata)
    return pi_id, url, None


class Mismatch(Exception):
    pass


def check_qpay_paid(invoice_id, amount):
    j = qpay("POST", "/payment/check", {"object_type": "INVOICE", "object_id": invoice_id,
                                         "offset": {"page_number": 1, "page_size": 100}})
    paid = 0
    for row in j.get("rows") or []:
        if str(row.get("payment_status", "")).upper() == "PAID":
            paid += int(float(row.get("payment_amount", 0) or 0))
    if paid <= 0:
        return False
    if paid < int(amount):
        raise Mismatch("paid %s < %s" % (paid, amount))
    return True


WIRE_PAID_STATUSES = {"succeeded", "paid", "completed", "complete", "captured", "success", "successful"}


def check_paid(pi_id, amount, provider="wire"):
    """True if the provider says this order is paid for the right amount; False if not yet."""
    if provider == "qpay":
        return check_qpay_paid(pi_id, amount)
    pi = wire("GET", "/payment_intents/%s" % pi_id)
    if str(pi.get("status", "")).lower() not in WIRE_PAID_STATUSES:
        return False
    if int(pi.get("amount", -1)) != int(amount) or pi.get("currency") != "MNT":
        raise Mismatch("%s %s" % (pi.get("amount"), pi.get("currency")))
    return True


def verify_signature(raw_body, header):
    secret = os.environ.get("WIRE_WEBHOOK_SECRET", "")
    if not secret or not header:
        return False
    parts = {}
    for item in header.split(","):
        if "=" in item:
            k, v = item.strip().split("=", 1)
            parts[k] = v
    ts, received = parts.get("t"), parts.get("v1")
    if not ts or not received or not ts.isdigit():
        return False
    if abs(int(time.time()) - int(ts)) > 300:
        return False
    expected = hmac.new(secret.encode(), ts.encode() + b"." + raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, received)
