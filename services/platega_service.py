from httpx import AsyncClient

from core.config import settings

_BASE = "https://app.platega.io"
_SBP_METHOD = 2


def _headers() -> dict:
    return {
        "X-MerchantId": settings.PLATEGA_MERCHANT_ID,
        "X-Secret": settings.PLATEGA_SECRET,
    }


async def create_sbp_payment(amount: int, description: str, payload: str) -> dict:
    """Create SBP QR payment. Returns Platega transaction object."""
    async with AsyncClient(base_url=_BASE) as client:
        response = await client.post(
            "/transaction/process",
            headers=_headers(),
            json={
                "paymentMethod": _SBP_METHOD,
                "paymentDetails": {"amount": amount, "currency": "RUB"},
                "description": description,
                "return": "https://t.me/engspeech_bot",
                "failedUrl": "https://t.me/engspeech_bot",
                "payload": payload,
            },
            timeout=15,
        )
        response.raise_for_status()
        return response.json()


async def get_sbp_payment(transaction_id: str) -> dict:
    """Fetch transaction status from Platega."""
    async with AsyncClient(base_url=_BASE) as client:
        response = await client.get(
            f"/transaction/{transaction_id}",
            headers=_headers(),
            timeout=15,
        )
        response.raise_for_status()
        return response.json()
