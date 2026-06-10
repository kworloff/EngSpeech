import hashlib
import hmac
import json
from urllib.parse import parse_qsl, unquote

from fastapi import Header, HTTPException, status

from core.config import settings


def verify_init_data(init_data: str) -> dict:
    """
    Verify Telegram WebApp initData signature.
    Returns parsed user dict or raises 401.
    """
    parsed = dict(parse_qsl(unquote(init_data), keep_blank_values=True))
    received_hash = parsed.pop("hash", None)

    if not received_hash:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing hash")

    data_check = "\n".join(f"{k}={v}" for k, v in sorted(parsed.items()))
    secret = hmac.new(b"WebAppData", settings.BOT_TOKEN.encode(), hashlib.sha256).digest()
    expected = hmac.new(secret, data_check.encode(), hashlib.sha256).hexdigest()

    if not hmac.compare_digest(expected, received_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid hash")

    user_json = parsed.get("user", "{}")
    return json.loads(user_json)


async def get_tg_user(x_telegram_init_data: str = Header(...)) -> dict:
    return verify_init_data(x_telegram_init_data)
