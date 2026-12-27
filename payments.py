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


def _walk(o, out):
    """Collect QR / bank-link fields from an arbitrary next_action structure."""
    if isinstance(o, dict):
        for k, v in o.items():
            lk = str(k).lower()
            if isinstance(v, str) and v:
                if lk in ("qr_image", "qrimage", "qr_png", "qr_base64"):
                    out["qr_image"] = v.split(",", 1)[1] if v.startswith("data:") else v
                elif lk in ("qr_text", "qrtext", "qr_code", "qr_string"):
                    out["qr_text"] = v
                elif lk in ("short_url", "qpay_shorturl"):
                    out["short_url"] = v
            elif isinstance(v, list) and lk in ("urls", "deeplinks", "banks", "apps", "links"):
                for u in v:
                    if isinstance(u, dict):
                        link = str(u.get("link") or u.get("url") or u.get("deeplink") or u.get("href") or "")
                        if link:
                            logo = str(u.get("logo") or u.get("icon") or "")
                            out["urls"].append({"name": str(u.get("name") or "")[:60],
                                                "description": str(u.get("description") or u.get("label") or u.get("title") or u.get("name") or "")[:60],
                                                "logo": logo if logo.startswith("https://") else "", "link": link})
            else:
                _walk(v, out)
    elif isinstance(o, list):
        for v in o:
            _walk(v, out)


def extract_pay(pi):
    out = {"provider": "wire", "qr_image": "", "qr_text": "", "short_url": "", "urls": []}
    _walk(pi.get("next_action") or {}, out)
    return out


def create_payment(order_id, amount, description, back_url, metadata):
    """-> (pi_id, url, pay). With WIRE_INLINE=1 tries to get QR + bank links from Wire itself (shown inside the site);
    otherwise / if Wire gives none, falls back to the hosted checkout url."""
    if os.environ.get("WIRE_INLINE", "") != "1":
        pi_id, url = create_checkout(order_id, amount, description, back_url, metadata)
        return pi_id, url, {"provider": "wire"}
    pi = wire("POST", "/payment_intents",
              {"amount": int(amount), "currency": "MNT", "description": description,
               "metadata": dict(metadata, order_id=order_id)}, idem=order_id + "-pi")
    pi_id = pi.get("id")
    if not pi_id:
        raise RuntimeError("PaymentIntent id missing")
    pay = {"provider": "wire", "qr_image": "", "qr_text": "", "short_url": "", "urls": []}
    try:
        pi2 = wire("POST", "/payment_intents/%s/confirm" % pi_id, {"return_url": back_url}, idem=order_id + "-cf")
        pay = extract_pay(pi2)
    except Exception:
        pass
    if pay["qr_image"] or pay["urls"]:
        return pi_id, None, pay
    co = wire("POST", "/checkout/sessions",
              {"payment_intent": pi_id, "success_url": back_url, "cancel_url": back_url}, idem=order_id + "-co")
    url = co.get("url", "")
    if not url.startswith("https://"):
        raise RuntimeError("checkout url invalid")
    return pi_id, url, {"provider": "wire"}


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
