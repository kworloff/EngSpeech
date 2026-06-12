from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routers import chat, courses, daily, games, payments, progress, tools, vocab

app = FastAPI(title="EngSpeech Mini App API", docs_url=None, redoc_url=None)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://engspeech.fun", "http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(vocab.router)
app.include_router(progress.router)
app.include_router(daily.router)
app.include_router(courses.router)
app.include_router(payments.router)
app.include_router(chat.router)
app.include_router(tools.router)
app.include_router(games.router)


@app.get("/health")
async def health():
    return {"ok": True}


