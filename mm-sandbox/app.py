import os
import time
import urllib.request
import urllib.error
import json

from flask import Flask, request, jsonify

import db

app = Flask(__name__)

IDV_PROVIDER_URL = os.environ.get("IDV_PROVIDER_URL", "http://localhost:1080")
FX_PROVIDER_URL = os.environ.get("FX_PROVIDER_URL", "http://localhost:1080")

SETTLEMENT_DELAY_SECONDS = float(os.environ.get("SETTLEMENT_DELAY_SECONDS", 8))
SETTLEMENT_FAILURE_THRESHOLD = float(os.environ.get("SETTLEMENT_FAILURE_THRESHOLD", 1000))
PLATFORM_FEE_RATE = 0.02

db.init_db()


def call_provider(method, url, body=None, timeout=5):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8")
        try:
            return e.code, json.loads(raw) if raw else {}
        except ValueError:
            return e.code, {}
    except (urllib.error.URLError, TimeoutError):
        return None, None


def log_event(conn, entity_type, entity_id, event, from_status, to_status):
    conn.execute(
        "INSERT INTO audit_log (id, entity_type, entity_id, event, from_status, to_status, occurred_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (db.new_id(), entity_type, entity_id, event, from_status, to_status, db.now_iso()),
    )


def customer_to_json(row):
    return {
        "id": row["id"],
        "name": row["name"],
        "email": row["email"],
        "country": row["country"],
        "kycStatus": row["kyc_status"],
        "kycReason": row["kyc_reason"],
        "created_at": row["created_at"],
    }


def transfer_to_json(row, locked_rate_override=None):
    return {
        "id": row["id"],
        "customerId": row["customer_id"],
        "amount": row["amount"],
        "sendCurrency": row["send_currency"],
        "receiveCurrency": row["receive_currency"],
        "lockedRate": locked_rate_override if locked_rate_override is not None else row["locked_rate"],
        "fee": row["fee"],
        "status": row["status"],
        "created_at": row["created_at"],
    }


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"ok": True})


@app.route("/customers", methods=["POST"])
def create_customer():
    body = request.get_json(force=True, silent=True) or {}
    for field in ("name", "email", "country"):
        if not body.get(field):
            return jsonify({"error": f"'{field}' is required"}), 400

    conn = db.get_conn()
    customer_id = db.new_id()
    created_at = db.now_iso()
    conn.execute(
        "INSERT INTO customers (id, name, email, country, kyc_status, created_at) VALUES (?, ?, ?, ?, 'pending', ?)",
        (customer_id, body["name"], body["email"], body["country"], created_at),
    )
    log_event(conn, "customer", customer_id, "created", None, "pending")
    conn.commit()
    row = conn.execute("SELECT * FROM customers WHERE id = ?", (customer_id,)).fetchone()
    conn.close()
    return jsonify(customer_to_json(row)), 201


@app.route("/customers/<customer_id>", methods=["GET"])
def get_customer(customer_id):
    conn = db.get_conn()
    row = conn.execute("SELECT * FROM customers WHERE id = ?", (customer_id,)).fetchone()
    conn.close()
    if not row:
        return jsonify({"error": "customer not found"}), 404
    return jsonify(customer_to_json(row))


@app.route("/customers/<customer_id>/verify", methods=["POST"])
def verify_customer(customer_id):
    conn = db.get_conn()
    row = conn.execute("SELECT * FROM customers WHERE id = ?", (customer_id,)).fetchone()
    if not row:
        conn.close()
        return jsonify({"error": "customer not found"}), 404

    status, resp_body = call_provider(
        "POST",
        IDV_PROVIDER_URL.rstrip("/") + "/verify",
        {"customerId": row["id"], "name": row["name"], "country": row["country"]},
    )

    if status is None:
        conn.close()
        return jsonify({"error": "identity verification provider unreachable"}), 502

    if status != 200:
        conn.close()
        return jsonify({"error": "identity verification provider returned an error", "status": status}), 502

    result = (resp_body or {}).get("result")
    reason = (resp_body or {}).get("reason")

    if result not in ("verified", "rejected"):
        conn.close()
        return jsonify({"error": "unexpected response from identity verification provider"}), 502

    from_status = row["kyc_status"]
    conn.execute(
        "UPDATE customers SET kyc_status = ?, kyc_reason = ? WHERE id = ?",
        (result, reason, customer_id),
    )
    log_event(conn, "customer", customer_id, "verify", from_status, result)
    conn.commit()
    updated = conn.execute("SELECT * FROM customers WHERE id = ?", (customer_id,)).fetchone()
    conn.close()
    return jsonify(customer_to_json(updated))


@app.route("/transfers", methods=["POST"])
def create_transfer():
    body = request.get_json(force=True, silent=True) or {}
    for field in ("customerId", "amount", "sendCurrency", "receiveCurrency"):
        if body.get(field) in (None, ""):
            return jsonify({"error": f"'{field}' is required"}), 400

    conn = db.get_conn()
    customer = conn.execute("SELECT * FROM customers WHERE id = ?", (body["customerId"],)).fetchone()
    if not customer:
        conn.close()
        return jsonify({"error": "customer not found"}), 404
    if customer["kyc_status"] != "verified":
        conn.close()
        return jsonify({"error": "customer is not verified", "kycStatus": customer["kyc_status"]}), 409

    status, resp_body = call_provider(
        "GET",
        FX_PROVIDER_URL.rstrip("/") + f"/rate?from={body['sendCurrency']}&to={body['receiveCurrency']}",
    )

    if status is None:
        conn.close()
        return jsonify({"error": "fx rate provider unreachable"}), 502
    if status != 200:
        conn.close()
        return jsonify({"error": "fx rate provider returned an error", "status": status}), 502

    rate = (resp_body or {}).get("rate")
    if rate is None:
        conn.close()
        return jsonify({"error": "unexpected response from fx rate provider"}), 502

    amount = float(body["amount"])
    fee = round(amount * PLATFORM_FEE_RATE, 2)
    transfer_id = db.new_id()
    created_at = db.now_iso()

    # Rate is persisted rounded for storage compactness; the API response below
    # returns the rate exactly as received from the provider.
    conn.execute(
        "INSERT INTO transfers (id, customer_id, amount, send_currency, receive_currency, locked_rate, fee, "
        "status, created_at, resolve_after) VALUES (?, ?, ?, ?, ?, ?, ?, 'pending_settlement', ?, ?)",
        (
            transfer_id,
            customer["id"],
            amount,
            body["sendCurrency"],
            body["receiveCurrency"],
            round(float(rate), 2),
            fee,
            created_at,
            time.time() + SETTLEMENT_DELAY_SECONDS,
        ),
    )
    log_event(conn, "transfer", transfer_id, "created", None, "pending_settlement")
    conn.commit()
    row = conn.execute("SELECT * FROM transfers WHERE id = ?", (transfer_id,)).fetchone()
    conn.close()
    return jsonify(transfer_to_json(row, locked_rate_override=float(rate))), 201


@app.route("/transfers/<transfer_id>", methods=["GET"])
def get_transfer(transfer_id):
    conn = db.get_conn()
    row = conn.execute("SELECT * FROM transfers WHERE id = ?", (transfer_id,)).fetchone()
    if not row:
        conn.close()
        return jsonify({"error": "transfer not found"}), 404

    if row["status"] == "pending_settlement" and time.time() >= row["resolve_after"]:
        outcome = "failed" if row["amount"] >= SETTLEMENT_FAILURE_THRESHOLD else "completed"
        conn.execute("UPDATE transfers SET status = ? WHERE id = ?", (outcome, transfer_id))
        log_event(conn, "transfer", transfer_id, "settle", "pending_settlement", outcome)
        conn.commit()
        row = conn.execute("SELECT * FROM transfers WHERE id = ?", (transfer_id,)).fetchone()

    conn.close()
    return jsonify(transfer_to_json(row))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 4000)))
