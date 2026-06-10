from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routers import progress, vocab
from api import auth

app = FastAPI(title="EngSpeech Mini App API", docs_url=None, redoc_url=None)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://engspeech.fun", "http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(vocab.router)
app.include_router(progress.router)


@app.get("/health")
async def health():
    return {"ok": True}


@app.get("/debug/me")
async def debug_me(tg: dict = Depends(auth.get_tg_user)):
    from db.session import async_session_maker
    from db.models import User
    async with async_session_maker() as s:
        user = await s.get(User, tg.get("id"))
    return {
        "tg_id": tg.get("id"),
        "tg_id_type": type(tg.get("id")).__name__,
        "user_found": user is not None,
        "tg_raw": tg,
    }
