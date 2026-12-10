"""Wire.mn hosted-checkout helpers (PaymentIntent -> Checkout Session -> verify)."""
import hashlib
import hmac
import os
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


def create_checkout(order_id, amount, description, back_url, metadata):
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


class Mismatch(Exception):
    pass


def check_paid(pi_id, amount):
    """True if Wire says the intent succeeded for exactly this amount in MNT; False if not yet."""
    pi = wire("GET", "/payment_intents/%s" % pi_id)
    if pi.get("status") != "succeeded":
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
