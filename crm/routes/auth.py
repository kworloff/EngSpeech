from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse

from crm.templating import templates
from crm.auth import ADMIN_IDS, create_token, verify_telegram_auth
from core.config import settings

router = APIRouter()


@router.get("/login")
async def login_page(request: Request, error: str = ""):
    return templates.TemplateResponse(
        "login.html",
        {
            "request": request,
            "bot_username": settings.BOT_USERNAME,
            "error": error == "1",
        },
    )


@router.get("/auth/callback")
async def auth_callback(
    request: Request,
    id: str = "",
    first_name: str = "",
    last_name: str = "",
    username: str = "",
    photo_url: str = "",
    auth_date: str = "",
    hash: str = "",
):
    data = {
        "id": id,
        "first_name": first_name,
        "auth_date": auth_date,
        "hash": hash,
    }
    if last_name:
        data["last_name"] = last_name
    if username:
        data["username"] = username
    if photo_url:
        data["photo_url"] = photo_url

    if not verify_telegram_auth(data):
        return RedirectResponse("/crm/login?error=1")

    user_id = int(id)
    if user_id not in ADMIN_IDS:
        return RedirectResponse("/crm/login?error=1")

    token = create_token(user_id, username)
    response = RedirectResponse("/crm/")
    response.set_cookie(
        "crm_token",
        token,
        httponly=True,
        samesite="lax",
        max_age=28800,
    )
    return response


@router.get("/logout")
async def logout():
    response = RedirectResponse("/crm/login")
    response.delete_cookie("crm_token")
    return response
