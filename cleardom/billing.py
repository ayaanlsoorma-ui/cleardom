"""Stripe Checkout, Payment Links, and verified webhook handling."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
from typing import Any, Dict, Tuple

import requests

PLANS: Dict[str, Dict[str, Any]] = {
    "starter": {
        "name": "Starter",
        "price_usd": 49,
        "interval": "month",
        "price_env": "STRIPE_PRICE_STARTER",
        "link_env": "PAYMENT_LINK_STARTER",
        "limits": "3 domains · Weekly monitoring · Exact code patches · GitHub Action CI",
    },
    "agency": {
        "name": "Agency Pro",
        "price_usd": 299,
        "interval": "month",
        "price_env": "STRIPE_PRICE_AGENCY",
        "link_env": "PAYMENT_LINK_AGENCY",
        "limits": "25 client domains · White-label PDF audit reports · Overlay-risk detector · Unified Git diffs",
    },
    "scale": {
        "name": "Scale",
        "price_usd": 699,
        "interval": "month",
        "price_env": "STRIPE_PRICE_SCALE",
        "link_env": "PAYMENT_LINK_SCALE",
        "limits": "Unlimited domains · REST API + SARIF CI · Custom branding · Priority onboarding",
    },
}


def create_checkout(plan_key: str, customer_email: str, origin_url: str) -> Dict[str, Any]:
    """Create a live Stripe Checkout session or return a configured Payment Link."""
    plan = PLANS.get((plan_key or "").lower())
    if not plan:
        raise ValueError(f"Unknown plan '{plan_key}'. Choose starter, agency, or scale.")

    # Option 1: Direct Stripe / Lemon Squeezy Payment Link (zero API key needed)
    payment_link = os.environ.get(plan["link_env"], "").strip()
    if payment_link:
        return {
            "mode": "payment_link",
            "plan": plan_key,
            "checkout_url": payment_link,
        }

    # Option 2: Full Stripe API Checkout Session
    stripe_key = os.environ.get("STRIPE_SECRET_KEY", "").strip()
    price_id = os.environ.get(plan["price_env"], "").strip()
    if stripe_key and price_id:
        payload = {
            "mode": "subscription",
            "line_items[0][price]": price_id,
            "line_items[0][quantity]": "1",
            "success_url": f"{origin_url.rstrip('/')}/?checkout=success&plan={plan_key}",
            "cancel_url": f"{origin_url.rstrip('/')}/?checkout=cancelled",
            "metadata[plan]": plan_key,
        }
        if customer_email:
            payload["customer_email"] = customer_email
        resp = requests.post(
            "https://api.stripe.com/v1/checkout/sessions",
            auth=(stripe_key, ""),
            data=payload,
            timeout=12,
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"Stripe API error: {resp.text[:300]}")
        data = resp.json()
        return {
            "mode": "stripe_checkout",
            "plan": plan_key,
            "session_id": data.get("id"),
            "checkout_url": data.get("url"),
        }

    # Option 3: Unconfigured local/preview mode (instructs owner how to attach their own account)
    return {
        "mode": "setup_required",
        "plan": plan_key,
        "message": (
            f"Billing is ready to connect. Set {plan['link_env']} (Stripe or Lemon Squeezy Payment Link) "
            f"OR set STRIPE_SECRET_KEY + {plan['price_env']} in your environment variables so 100% of "
            f"subscription payouts deposit directly into your bank account."
        ),
    }


def verify_stripe_webhook(raw_body: bytes, sig_header: str) -> Tuple[bool, Dict[str, Any]]:
    """Verify Stripe-Signature header using HMAC-SHA256."""
    secret = os.environ.get("STRIPE_WEBHOOK_SECRET", "").strip()
    if not secret:
        return False, {"error": "STRIPE_WEBHOOK_SECRET not configured"}

    parts = {}
    for item in (sig_header or "").split(","):
        if "=" in item:
            k, v = item.split("=", 1)
            parts[k.strip()] = v.strip()

    ts = parts.get("t")
    v1 = parts.get("v1")
    if not ts or not v1:
        return False, {"error": "Malformed Stripe-Signature header"}

    try:
        if abs(time.time() - int(ts)) > 300:
            return False, {"error": "Webhook timestamp outside 5-minute tolerance"}
    except ValueError:
        return False, {"error": "Invalid webhook timestamp"}

    signed_payload = f"{ts}.".encode("utf-8") + raw_body
    expected = hmac.new(secret.encode("utf-8"), signed_payload, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, v1):
        return False, {"error": "Invalid webhook signature"}

    return True, json.loads(raw_body.decode("utf-8"))
