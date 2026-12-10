
from __future__ import annotations

import hashlib
import hmac
import json
import os
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Iterator

import psycopg
import requests
from psycopg.rows import dict_row
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

AMOUNT_PAISE = 1000  # ₹10.00
CURRENCY = "INR"

KEY_ID = os.getenv("RAZORPAY_KEY_ID", "").strip()
KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET", "").strip()
FRONTEND_URL = os.getenv(
    "FRONTEND_URL", "http://localhost:8503"
).rstrip("/")

DATABASE_URL = os.getenv("DATABASE_URL", "").strip()

app = FastAPI(
    title="NoteCraft AI Payment API",
    version="2.0.0"
)


# --------------------------------------------------
# DATABASE CONNECTION — NEON POSTGRESQL
# --------------------------------------------------

@contextmanager
def database() -> Iterator[psycopg.Connection]:
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL is not configured.")

    with psycopg.connect(
        DATABASE_URL,
        row_factory=dict_row,
        connect_timeout=10
    ) as conn:
        yield conn


def init_database() -> None:
    with database() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                order_id TEXT PRIMARY KEY,
                amount INTEGER NOT NULL,
                currency TEXT NOT NULL,
                status TEXT NOT NULL,
                payment_id TEXT UNIQUE,
                created_at TIMESTAMPTZ NOT NULL,
                paid_at TIMESTAMPTZ
            )
        """)


@app.on_event("startup")
def startup() -> None:
    init_database()


# --------------------------------------------------
# RAZORPAY API REQUEST
# --------------------------------------------------

def razor_request(
    method: str,
    path: str,
    payload: dict | None = None
) -> dict:

    if not KEY_ID or not KEY_SECRET:
        raise HTTPException(
            status_code=503,
            detail="Razorpay keys are not configured."
        )

    try:
        response = requests.request(
            method,
            f"https://api.razorpay.com/v1/{path.lstrip('/')}",
            json=payload,
            auth=(KEY_ID, KEY_SECRET),
            timeout=(8, 25)
        )

        response.raise_for_status()
        return response.json()

    except requests.HTTPError as exc:
        detail = response.text[:250]
        raise HTTPException(
            status_code=502,
            detail=f"Razorpay API error: {detail}"
        ) from exc

    except requests.RequestException as exc:
        raise HTTPException(
            status_code=502,
            detail="Could not reach Razorpay."
        ) from exc


# --------------------------------------------------
# REQUEST MODELS
# --------------------------------------------------

class VerifyPayload(BaseModel):
    razorpay_payment_id: str
    razorpay_order_id: str
    razorpay_signature: str


# --------------------------------------------------
# HEALTH CHECK
# --------------------------------------------------

@app.get("/health")
def health() -> dict:
    try:
        with database() as conn:
            conn.execute("SELECT 1")

        return {
            "status": "ok",
            "database": "connected",
            "payments_configured": bool(KEY_ID and KEY_SECRET),
            "amount_paise": AMOUNT_PAISE,
            "currency": CURRENCY
        }

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Database connection failed."
        )


# --------------------------------------------------
# CREATE RAZORPAY ORDER
# --------------------------------------------------

@app.post("/api/orders")
def create_order() -> dict:

    order = razor_request(
        "POST",
        "/orders",
        {
            "amount": AMOUNT_PAISE,
            "currency": CURRENCY,
            "receipt": "nc_" + os.urandom(8).hex(),
            "notes": {
                "product": "NoteCraft AI notebook generation"
            }
        }
    )

    with database() as conn:
        conn.execute(
            """
            INSERT INTO orders (
                order_id,
                amount,
                currency,
                status,
                created_at
            )
            VALUES (%s, %s, %s, %s, %s)
            """,
            (
                order["id"],
                AMOUNT_PAISE,
                CURRENCY,
                "created",
                datetime.now(timezone.utc)
            )
        )

    return {
        "order_id": order["id"],
        "checkout_url": f"/checkout/{order['id']}"
    }


# --------------------------------------------------
# CHECKOUT PAGE
# --------------------------------------------------

@app.get("/checkout/{order_id}", response_class=HTMLResponse)
def checkout(order_id: str) -> HTMLResponse:

    with database() as conn:
        row = conn.execute(
            "SELECT * FROM orders WHERE order_id = %s",
            (order_id,)
        ).fetchone()

    if not row:
        raise HTTPException(
            status_code=404,
            detail="Order not found."
        )

    if row["status"] == "paid":
        return HTMLResponse(
            "<h2>Payment already verified.</h2>"
            "<p>Return to NoteCraft AI.</p>"
        )

    if not KEY_ID:
        raise HTTPException(
            status_code=503,
            detail="Razorpay is not configured."
        )

    key_json = json.dumps(KEY_ID)
    order_json = json.dumps(order_id)
    amount_json = json.dumps(AMOUNT_PAISE)
    currency_json = json.dumps(CURRENCY)
    frontend_json = json.dumps(FRONTEND_URL)

    page = f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>NoteCraft AI | Secure checkout</title>
<script src="https://checkout.razorpay.com/v1/checkout.js"></script>
<style>
body {{
    font-family: Arial, sans-serif;
    background: #f3f6fc;
    color: #17233d;
    display: grid;
    place-items: center;
    min-height: 100vh;
    margin: 0;
}}
.card {{
    width: min(420px, calc(100% - 40px));
    background: white;
    border: 1px solid #e1e7f1;
    border-radius: 22px;
    padding: 30px;
    box-shadow: 0 18px 50px #1c31521a;
}}
h1 {{ font-size: 24px; }}
p {{ color: #66738b; line-height: 1.6; }}
.amount {{
    font-size: 38px;
    font-weight: 800;
    margin: 24px 0;
}}
button {{
    width: 100%;
    border: 0;
    border-radius: 12px;
    background: linear-gradient(110deg,#4169f5,#7657e8);
    color: white;
    padding: 15px;
    font-weight: 700;
    font-size: 15px;
    cursor: pointer;
}}
small {{
    display: block;
    color: #7a879c;
    margin-top: 16px;
    text-align: center;
}}
</style>
</head>
<body>
<main class="card">
<div style="font-size:30px">✍️</div>
<h1>Complete your NoteCraft AI payment</h1>
<p>One-time payment for generating one study notebook.</p>
<div class="amount">₹10.00</div>
<button id="pay">Pay securely with Razorpay</button>
<small>Payment verification happens securely on the NoteCraft AI server.</small>
<p id="status" role="status"></p>
</main>

<script>
const options = {{
    key: {key_json},
    amount: {amount_json},
    currency: {currency_json},
    name: "NoteCraft AI",
    description: "One study notebook",
    order_id: {order_json},
    theme: {{color: "#4169f5"}},

    handler: async function(response) {{
        const status = document.getElementById("status");
        status.textContent = "Verifying payment...";

        try {{
            const r = await fetch("/api/payments/verify", {{
                method: "POST",
                headers: {{
                    "Content-Type": "application/json"
                }},
                body: JSON.stringify(response)
            }});

            const data = await r.json();

            if (!r.ok) {{
                throw new Error(data.detail || "Verification failed");
            }}

            status.textContent = "Payment verified. Returning to NoteCraft AI...";

            window.location.href =
                {frontend_json} +
                "/?payment_order_id=" +
                encodeURIComponent(data.order_id);

        }} catch(e) {{
            status.textContent =
                "Verification needs attention: " +
                e.message +
                ". Do not pay again yet; contact support with your order ID.";
        }}
    }},

    modal: {{
        ondismiss: function() {{
            document.getElementById("status").textContent =
                "Checkout closed. You can reopen this page to retry.";
        }}
    }}
}};

document.getElementById("pay").addEventListener("click", () => {{
    const rzp = new Razorpay(options);

    rzp.on("payment.failed", function(r) {{
        document.getElementById("status").textContent =
            "Payment failed: " +
            (r.error.description || "Please try again.");
    }});

    rzp.open();
}});
</script>
</body>
</html>"""

    return HTMLResponse(page)


# --------------------------------------------------
# VERIFY PAYMENT
# --------------------------------------------------

@app.post("/api/payments/verify")
def verify_payment(payload: VerifyPayload) -> dict:
    """Verify Razorpay signature and confirm captured payment."""

    if not KEY_SECRET:
        raise HTTPException(
            status_code=503,
            detail="Payment verification is not configured."
        )

    with database() as conn:
        row = conn.execute(
            "SELECT * FROM orders WHERE order_id = %s",
            (payload.razorpay_order_id,)
        ).fetchone()

    if not row:
        raise HTTPException(
            status_code=404,
            detail="Unknown order ID."
        )

    if row["status"] == "paid":
        return {
            "status": "paid",
            "order_id": payload.razorpay_order_id
        }

    if (
        row["amount"] != AMOUNT_PAISE
        or row["currency"] != CURRENCY
    ):
        raise HTTPException(
            status_code=400,
            detail="Stored order amount validation failed."
        )

    expected_signature = hmac.new(
        KEY_SECRET.encode("utf-8"),
        (
            f"{payload.razorpay_order_id}|"
            f"{payload.razorpay_payment_id}"
        ).encode("utf-8"),
        hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(
        expected_signature,
        payload.razorpay_signature
    ):
        raise HTTPException(
            status_code=400,
            detail="Payment signature is invalid."
        )

    payment = razor_request(
        "GET",
        f"/payments/{payload.razorpay_payment_id}"
    )

    if (
        payment.get("order_id") != payload.razorpay_order_id
        or payment.get("amount") != AMOUNT_PAISE
        or payment.get("currency") != CURRENCY
    ):
        raise HTTPException(
            status_code=400,
            detail="Payment details do not match the server order."
        )

    if payment.get("status") == "authorized":
        payment = razor_request(
            "POST",
            f"/payments/{payload.razorpay_payment_id}/capture",
            {
                "amount": AMOUNT_PAISE,
                "currency": CURRENCY
            }
        )

    if payment.get("status") != "captured":
        raise HTTPException(
            status_code=409,
            detail=(
                "Payment is not captured yet. "
                f"Status: {payment.get('status', 'unknown')}."
            )
        )

    paid_at = datetime.now(timezone.utc)

    with database() as conn:
        updated = conn.execute(
            """
            UPDATE orders
            SET status = 'paid',
                payment_id = %s,
                paid_at = %s
            WHERE order_id = %s
              AND status != 'paid'
            RETURNING order_id
            """,
            (
                payload.razorpay_payment_id,
                paid_at,
                payload.razorpay_order_id
            )
        ).fetchone()

    return {
        "status": "paid",
        "order_id": payload.razorpay_order_id
    }


# --------------------------------------------------
# CHECK ORDER STATUS
# --------------------------------------------------

@app.get("/api/orders/{order_id}")
def order_status(order_id: str) -> dict:

    with database() as conn:
        row = conn.execute(
            """
            SELECT
                order_id,
                status,
                amount,
                currency,
                paid_at
            FROM orders
            WHERE order_id = %s
            """,
            (order_id,)
        ).fetchone()

    if not row:
        raise HTTPException(
            status_code=404,
            detail="Order not found."
        )

    return dict(row)
