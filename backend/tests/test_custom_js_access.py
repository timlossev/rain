"""Tenant custom-JS snippets: only an internal_admin may set them, and the
app snippet never renders for an internal_admin."""
from __future__ import annotations

import contextlib
from types import SimpleNamespace

import pytest

from rain.core.tenancy import CurrentUser, RequestContext
from rain.modules.admin import router as admin_router
from rain.web import nav


def _user(role_key: str) -> CurrentUser:
    return CurrentUser(id=1, email="a@example.com", display_name="A", role_key=role_key, home_tenant_id=None)


def _ctx(role_key: str) -> RequestContext:
    return RequestContext(user=_user(role_key), control_db=None, active_tenant=SimpleNamespace(schema_name="t_demo"))


@contextlib.asynccontextmanager
async def _fake_session(_schema):
    yield None


@pytest.fixture
def saved(monkeypatch):
    calls: list[dict] = []

    async def fake_set(_db, values, updated_by=None):
        calls.append(values)

    monkeypatch.setattr(admin_router, "tenant_session", _fake_session)
    monkeypatch.setattr(admin_router, "set_tenant_configs", fake_set)
    return calls


async def test_client_admin_cannot_change_custom_js(saved):
    ctx = _ctx("client_admin")
    await admin_router.branding_defaults_submit(
        default_page_size=50, app_custom_js="<script>evil()</script>",
        portal_custom_js="<script>evil()</script>", ctx=ctx, user=ctx.user,
    )
    assert saved == [{"default_page_size": 50}]


async def test_internal_admin_can_change_custom_js(saved):
    ctx = _ctx("internal_admin")
    await admin_router.branding_defaults_submit(
        default_page_size=25, app_custom_js="<script>a()</script>",
        portal_custom_js="<script>p()</script>", ctx=ctx, user=ctx.user,
    )
    assert saved == [{"default_page_size": 25, "app_custom_js": "<script>a()</script>",
                      "portal_custom_js": "<script>p()</script>"}]


async def test_app_snippet_skipped_for_internal_admin(monkeypatch):
    async def fake_get(_db, key):
        return "<script>tenant()</script>"

    monkeypatch.setattr(nav, "tenant_session", _fake_session)
    monkeypatch.setattr(nav, "get_tenant_config", fake_get)
    assert await nav._app_custom_js(_ctx("internal_admin")) == ""
    assert await nav._app_custom_js(_ctx("client")) == "<script>tenant()</script>"
