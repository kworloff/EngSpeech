from httpx import AsyncClient

from core.config import settings

BASE_URL = "https://pay.crypt.bot/api"

PLAN_PRICES = {
    "basic": "299",
    "pro": "499",
    "premium": "999",
}

PLAN_LABELS = {
    "basic": "Basic",
    "pro": "Pro",
    "premium": "Premium",
}


async def create_invoice(plan_key: str, user_id: int, amount: str | None = None, description: str | None = None) -> dict:
    rub_amount = amount or PLAN_PRICES.get(plan_key, "99")
    label = description or f"EngSpeech {PLAN_LABELS.get(plan_key, plan_key)} — 30 дней"
    async with AsyncClient() as client:
        response = await client.post(
            f"{BASE_URL}/createInvoice",
            headers={"Crypto-Pay-API-Token": settings.CRYPTO_BOT_TOKEN},
            json={
                "currency_type": "fiat",
                "fiat": "RUB",
                "accepted_assets": "USDT,TON,BTC,ETH",
                "amount": rub_amount,
                "description": label,
                "payload": f"{plan_key}:{user_id}",
                "expires_in": 3600,
            },
            timeout=10,
        )
        response.raise_for_status()
        return response.json()["result"]


async def get_invoice(invoice_id: int) -> dict:
    async with AsyncClient() as client:
        response = await client.get(
            f"{BASE_URL}/getInvoices",
            headers={"Crypto-Pay-API-Token": settings.CRYPTO_BOT_TOKEN},
            params={"invoice_ids": str(invoice_id)},
            timeout=10,
        )
        response.raise_for_status()
        items = response.json()["result"]["items"]
        return items[0] if items else {}
