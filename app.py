import base64
from datetime import datetime

import requests
from flask import Flask, jsonify, render_template, request
from requests.auth import HTTPBasicAuth

from config import Config

app = Flask(__name__)
app.config.from_object(Config)

TRANSACTION_LOGS = []


def format_phone(phone: str) -> str:
    phone = str(phone).strip().replace(" ", "")

    if phone.startswith("+"):
        phone = phone[1:]

    if phone.startswith("0") and len(phone) == 10 and phone.isdigit():
        return "254" + phone[1:]

    if phone.startswith("254") and len(phone) == 12 and phone.isdigit():
        return phone

    raise ValueError("Use a valid Kenyan number like 07XXXXXXXX or 2547XXXXXXXX.")


def get_access_token() -> str:
    consumer_key = app.config.get("MPESA_CONSUMER_KEY")
    consumer_secret = app.config.get("MPESA_CONSUMER_SECRET")

    if not consumer_key or not consumer_secret:
        raise RuntimeError("Missing MPESA_CONSUMER_KEY or MPESA_CONSUMER_SECRET in .env")

    response = requests.get(
        app.config["TOKEN_URL"],
        auth=HTTPBasicAuth(consumer_key, consumer_secret),
        timeout=30,
    )

    if response.status_code != 200:
        raise RuntimeError(f"Token request failed: {response.text}")

    data = response.json()
    access_token = data.get("access_token")

    if not access_token:
        raise RuntimeError(f"Access token missing in response: {data}")

    return access_token


def generate_password(shortcode: str, passkey: str, timestamp: str) -> str:
    raw = f"{shortcode}{passkey}{timestamp}"
    return base64.b64encode(raw.encode("utf-8")).decode("utf-8")


@app.route("/", methods=["GET"])
def index():
    return render_template("index.html")


@app.route("/health", methods=["GET"])
def health():
    return jsonify(
        {
            "status": "ok",
            "environment": app.config.get("MPESA_ENV"),
            "token_url": app.config.get("TOKEN_URL"),
            "stk_push_url": app.config.get("STK_PUSH_URL"),
            "callback_url": app.config.get("MPESA_CALLBACK_URL"),
        }
    )


@app.route("/test-token", methods=["GET"])
def test_token():
    try:
        token = get_access_token()
        return jsonify(
            {
                "success": True,
                "message": "Access token fetched successfully",
                "token_preview": token[:10] + "...",
            }
        )
    except Exception as e:
        return jsonify(
            {
                "success": False,
                "message": str(e),
            }
        ), 500


@app.route("/debug-config", methods=["GET"])
def debug_config():
    def mask(value):
        if not value:
            return "MISSING"
        if len(value) <= 8:
            return "***"
        return value[:4] + "***" + value[-4:]

    return jsonify(
        {
            "MPESA_ENV": app.config.get("MPESA_ENV"),
            "MPESA_CONSUMER_KEY": mask(app.config.get("MPESA_CONSUMER_KEY")),
            "MPESA_CONSUMER_SECRET": mask(app.config.get("MPESA_CONSUMER_SECRET")),
            "MPESA_SHORTCODE": app.config.get("MPESA_SHORTCODE"),
            "MPESA_PASSKEY": mask(app.config.get("MPESA_PASSKEY")),
            "MPESA_CALLBACK_URL": app.config.get("MPESA_CALLBACK_URL"),
            "MPESA_TRANSACTION_TYPE": app.config.get("MPESA_TRANSACTION_TYPE"),
        }
    )


@app.route("/stkpush", methods=["POST"])
def stkpush():
    try:
        payload = request.get_json(force=True)

        phone = format_phone(payload.get("phone", ""))
        amount = int(payload.get("amount", 1))
        account_reference = str(payload.get("account_reference", "StudyTest")).strip()
        transaction_desc = str(payload.get("transaction_desc", "Sandbox Test")).strip()

        if amount < 1:
            return jsonify({"success": False, "message": "Amount must be at least 1."}), 400

        shortcode = app.config.get("MPESA_SHORTCODE")
        passkey = app.config.get("MPESA_PASSKEY")
        callback_url = app.config.get("MPESA_CALLBACK_URL")
        transaction_type = app.config.get("MPESA_TRANSACTION_TYPE", "CustomerPayBillOnline")

        if not shortcode:
            raise RuntimeError("Missing MPESA_SHORTCODE in .env")
        if not passkey:
            raise RuntimeError("Missing MPESA_PASSKEY in .env")
        if not callback_url:
            raise RuntimeError("Missing MPESA_CALLBACK_URL in .env")

        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        password = generate_password(shortcode, passkey, timestamp)
        access_token = get_access_token()

        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }

        stk_payload = {
            "BusinessShortCode": shortcode,
            "Password": password,
            "Timestamp": timestamp,
            "TransactionType": transaction_type,
            "Amount": amount,
            "PartyA": phone,
            "PartyB": shortcode,
            "PhoneNumber": phone,
            "CallBackURL": callback_url,
            "AccountReference": account_reference[:12],
            "TransactionDesc": transaction_desc[:13],
        }

        response = requests.post(
            app.config["STK_PUSH_URL"],
            json=stk_payload,
            headers=headers,
            timeout=30,
        )

        response_data = response.json() if response.text else {}

        TRANSACTION_LOGS.append(
            {
                "type": "request",
                "time": datetime.now().isoformat(),
                "phone": phone,
                "amount": amount,
                "payload": stk_payload,
                "response_status": response.status_code,
                "response": response_data,
            }
        )

        if response.status_code not in (200, 201):
            return jsonify(
                {
                    "success": False,
                    "message": "Daraja request failed.",
                    "error": response_data,
                }
            ), 400

        return jsonify(
            {
                "success": True,
                "message": "STK push request sent.",
                "data": response_data,
            }
        )

    except ValueError as e:
        return jsonify({"success": False, "message": str(e)}), 400
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@app.route("/callback", methods=["POST"])
def callback():
    data = request.get_json(force=True, silent=True) or {}

    TRANSACTION_LOGS.append(
        {
            "type": "callback",
            "time": datetime.now().isoformat(),
            "payload": data,
        }
    )

    print("CALLBACK RECEIVED:", data)

    return jsonify({"ResultCode": 0, "ResultDesc": "Accepted"})


@app.route("/logs", methods=["GET"])
def logs():
    return jsonify({"count": len(TRANSACTION_LOGS), "logs": TRANSACTION_LOGS[-20:]})


if __name__ == "__main__":
    print("APP STARTED")
    print("Environment:", app.config.get("MPESA_ENV"))
    print("Callback URL:", app.config.get("MPESA_CALLBACK_URL"))
    app.run(host="0.0.0.0", port=5000, debug=True)