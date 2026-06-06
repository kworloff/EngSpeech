from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from crm.deps import NeedsLoginException
from crm.routes.auth import router as auth_router
from crm.routes.broadcast import router as broadcast_router
from crm.routes.dashboard import router as dashboard_router
from crm.routes.promos import router as promos_router
from crm.routes.reports import router as reports_router
from crm.routes.users import router as users_router

app = FastAPI(title="EngSpeech CRM", docs_url=None, redoc_url=None)

static_dir = Path(__file__).parent / "static"
static_dir.mkdir(exist_ok=True)
app.mount("/crm/static", StaticFiles(directory=static_dir), name="crm_static")


@app.exception_handler(NeedsLoginException)
async def login_redirect(request: Request, exc: NeedsLoginException):
    return RedirectResponse("/crm/login")


for router in [auth_router, dashboard_router, users_router, promos_router, broadcast_router, reports_router]:
    app.include_router(router, prefix="/crm")


@app.get("/")
async def root():
    return RedirectResponse("/crm/")
