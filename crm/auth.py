import hashlib
import hmac
import time
from datetime import datetime, timedelta, timezone

import jwt
from core.config import settings

ADMIN_IDS = {988329138}
ALGORITHM = "HS256"
TOKEN_TTL = 8 * 3600


def verify_telegram_auth(data: dict) -> bool:
    """Verify Telegram Login Widget data. Mutates data by popping 'hash'."""
    received_hash = data.pop("hash", "")
    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(data.items()))
    secret_key = hashlib.sha256(settings.BOT_TOKEN.encode()).digest()
    computed = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()
    if time.time() - int(data.get("auth_date", 0)) > 86400:
        return False
    return hmac.compare_digest(computed, received_hash)


def create_token(user_id: int, username: str) -> str:
    payload = {
        "sub": str(user_id),
        "username": username or "",
        "exp": datetime.now(timezone.utc) + timedelta(seconds=TOKEN_TTL),
    }
    return jwt.encode(payload, settings.BOT_TOKEN, algorithm=ALGORITHM)


def decode_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, settings.BOT_TOKEN, algorithms=[ALGORITHM])
    except Exception:
        return None


def get_admin_from_cookie(crm_token: str | None) -> dict | None:
    if not crm_token:
        return None
    payload = decode_token(crm_token)
    if not payload or int(payload["sub"]) not in ADMIN_IDS:
        return None
    return payload
