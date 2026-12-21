"""First-run setup wizard. Blocks the rest of the app (see the middleware
in rain.main) until `global_config.setup_complete` is true. Captures the
instance's only unavoidable bootstrap facts: branding, the first
internal_admin, and the first tenant -- everything else stays configurable
at runtime afterwards.

Until setup completes, anyone who can reach the app could claim the
instance, so the form also requires a one-time setup token: SETUP_TOKEN
when set, otherwise one generated at startup and written to the log.
A Postgres advisory lock serializes submissions."""
from __future__ import annotations

import datetime as dt
import hmac
import logging
import secrets

from fastapi import APIRouter, Form, Request, UploadFile, status
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import select, text

from rain.core.config_store import config_store
from rain.core.security import (
    SESSION_COOKIE_NAME,
    SESSION_TTL_SECONDS,
    hash_password_async,
    hash_session_token,
    new_session_token,
)
from rain.db.base import control_session
from rain.db.control_models import Session as SessionRow
from rain.db.control_models import User
from rain.db.provisioning import InvalidSlugError, provision_tenant
from rain.settings import get_settings
from rain.web.templating import templates
from rain.web.uploads import UploadError, save_logo_upload

router = APIRouter(tags=["Setup"])
logger = logging.getLogger("rain.setup")

# Arbitrary constant key for pg_advisory_lock while setup runs.
_SETUP_LOCK_KEY = 0x5241494E  # "RAIN"

_setup_token: str | None = None


def setup_token() -> str:
    global _setup_token
    if _setup_token is None:
        _setup_token = get_settings().setup_token.strip() or secrets.token_urlsafe(18)
    return _setup_token


async def announce_setup_token() -> None:
    """Called at startup: logs where to finish setup while it's pending."""
    if await setup_already_done():
        return
    if get_settings().setup_token.strip():
        logger.warning("RAIN is not set up yet. Open /setup and enter the SETUP_TOKEN value.")
    else:
        logger.warning("RAIN is not set up yet. Open /setup?token=%s to finish setup.", setup_token())


def _token_matches(candidate: str) -> bool:
    return hmac.compare_digest(candidate.strip().encode("utf-8"), setup_token().encode("utf-8"))


def _form_error(request: Request, message: str, token: str, status_code: int = 400) -> HTMLResponse:
    return templates.TemplateResponse(
        request, "setup.html", {"error": message, "setup_token": token}, status_code=status_code
    )


async def setup_already_done() -> bool:
    if config_store.get("setup_complete", False):
        return True
    async with control_session() as session:
        result = await session.execute(select(User.id).where(User.role_key == "internal_admin"))
        return result.first() is not None


@router.get("/setup", response_class=HTMLResponse)
async def setup_form(request: Request, token: str = ""):
    if await setup_already_done():
        return RedirectResponse("/", status_code=status.HTTP_303_SEE_OTHER)
    return templates.TemplateResponse(request, "setup.html", {"error": None, "setup_token": token})


@router.post("/setup")
async def setup_submit(
    request: Request,
    instance_name: str = Form(...),
    accent_color: str = Form("#6366f1"),
    tenant_name: str = Form(...),
    tenant_slug: str = Form(...),
    admin_email: str = Form(...),
    admin_name: str = Form(...),
    admin_password: str = Form(...),
    token: str = Form(""),
    logo: UploadFile | None = None,
):
    if await setup_already_done():
        return RedirectResponse("/", status_code=status.HTTP_303_SEE_OTHER)
    if not _token_matches(token):
        logger.warning("setup attempt with a wrong setup token")
        return _form_error(request, "That setup token doesn't match. Copy it from the app's startup log.", "", 403)
    if len(admin_password) < 10:
        return _form_error(request, "Password must be at least 10 characters.", token)

    async with control_session() as lock_session:
        await lock_session.execute(text("SELECT pg_advisory_lock(:key)"), {"key": _SETUP_LOCK_KEY})
        try:
            # Re-checked under the lock: a concurrent submission may have
            # finished while this one waited.
            if await setup_already_done():
                return RedirectResponse("/", status_code=status.HTTP_303_SEE_OTHER)
            return await _complete_setup(
                request,
                instance_name=instance_name,
                accent_color=accent_color,
                tenant_name=tenant_name,
                tenant_slug=tenant_slug,
                admin_email=admin_email,
                admin_name=admin_name,
                admin_password=admin_password,
                token=token,
                logo=logo,
            )
        finally:
            await lock_session.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": _SETUP_LOCK_KEY})


async def _complete_setup(
    request: Request,
    *,
    instance_name: str,
    accent_color: str,
    tenant_name: str,
    tenant_slug: str,
    admin_email: str,
    admin_name: str,
    admin_password: str,
    token: str,
    logo: UploadFile | None,
):

    try:
        tenant = await provision_tenant(slug=tenant_slug.strip().lower(), name=tenant_name.strip())
    except InvalidSlugError as exc:
        return _form_error(request, str(exc), token)

    try:
        async with control_session() as session:
            admin = User(
                tenant_id=None,
                email=admin_email.strip().lower(),
                password_hash=await hash_password_async(admin_password),
                role_key="internal_admin",
                display_name=admin_name.strip(),
            )
            session.add(admin)
            await session.flush()

            token = new_session_token()
            session.add(
                SessionRow(
                    token_hash=hash_session_token(token),
                    user_id=admin.id,
                    active_tenant_id=tenant.id,
                    expires_at=dt.datetime.now(dt.timezone.utc) + dt.timedelta(seconds=SESSION_TTL_SECONDS),
                )
            )
            await session.commit()

        logo_path = None
        if logo is not None and logo.filename:
            try:
                logo_path = await save_logo_upload(logo)
            except UploadError:
                logo_path = None  # branding can always be fixed later in Admin

        await config_store.set("instance_name", instance_name.strip())
        await config_store.set("accent_color", accent_color)
        if logo_path:
            await config_store.set("logo_path", logo_path)
        await config_store.set("setup_complete", True)

        response = RedirectResponse("/", status_code=status.HTTP_303_SEE_OTHER)
        response.set_cookie(
            SESSION_COOKIE_NAME, token, max_age=SESSION_TTL_SECONDS, httponly=True, samesite="lax", secure=True
        )
        return response
    except Exception:
        logger.exception("setup_submit failed after provisioning tenant %r", tenant.slug)
        raise
