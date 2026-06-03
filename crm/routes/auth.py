from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse

from crm.auth import ADMIN_IDS, create_token
from crm.redis_client import get_redis
from crm.templating import templates

router = APIRouter()


@router.get("/login")
async def login_page(request: Request, error: str = ""):
    return templates.TemplateResponse(
        "login.html",
        {"request": request, "error": error},
    )


@router.post("/auth/code")
async def auth_code(request: Request, code: str = Form(...)):
    r = await get_redis()
    key = f"crm:login:{code.strip().upper()}"
    user_id_raw = await r.get(key)

    if not user_id_raw:
        return RedirectResponse("/crm/login?error=invalid", status_code=303)

    user_id = int(user_id_raw)
    if user_id not in ADMIN_IDS:
        return RedirectResponse("/crm/login?error=forbidden", status_code=303)

    await r.delete(key)

    token = create_token(user_id, "admin")
    response = RedirectResponse("/crm/", status_code=303)
    response.set_cookie("crm_token", token, httponly=True, samesite="lax", max_age=28800)
    return response


@router.get("/logout")
async def logout():
    response = RedirectResponse("/crm/login")
    response.delete_cookie("crm_token")
    return response
