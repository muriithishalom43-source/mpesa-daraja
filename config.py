import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    MPESA_ENV = os.getenv("MPESA_ENV", "sandbox").lower()

    MPESA_CONSUMER_KEY = os.getenv("MPESA_CONSUMER_KEY", "")
    MPESA_CONSUMER_SECRET = os.getenv("MPESA_CONSUMER_SECRET", "")
    MPESA_SHORTCODE = os.getenv("MPESA_SHORTCODE", "174379")
    MPESA_PASSKEY = os.getenv("MPESA_PASSKEY", "")
    MPESA_CALLBACK_URL = os.getenv("MPESA_CALLBACK_URL", "https://example.com/callback")
    MPESA_TRANSACTION_TYPE = os.getenv("MPESA_TRANSACTION_TYPE", "CustomerPayBillOnline")

    if MPESA_ENV == "production":
        BASE_URL = "https://api.safaricom.co.ke"
    else:
        BASE_URL = "https://sandbox.safaricom.co.ke"

    TOKEN_URL = f"{BASE_URL}/oauth/v1/generate?grant_type=client_credentials"
    STK_PUSH_URL = f"{BASE_URL}/mpesa/stkpush/v1/processrequest"