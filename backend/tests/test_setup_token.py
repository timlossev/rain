"""First-run setup: the one-time token gate."""
from __future__ import annotations

import pytest
from starlette.requests import Request

from rain.modules.setup import router as setup_router


def _request() -> Request:
    return Request({"type": "http", "method": "POST", "path": "/setup", "headers": [], "query_string": b""})


@pytest.fixture(autouse=True)
def fresh_token(monkeypatch):
    monkeypatch.setattr(setup_router, "_setup_token", None)

    async def not_done():
        return False

    monkeypatch.setattr(setup_router, "setup_already_done", not_done)


def test_generated_token_is_stable_and_random():
    first = setup_router.setup_token()
    assert len(first) >= 20
    assert setup_router.setup_token() == first


def test_preset_token_is_used(monkeypatch):
    monkeypatch.setattr(setup_router, "get_settings", lambda: type("S", (), {"setup_token": " preset-value "})())
    assert setup_router.setup_token() == "preset-value"
    assert setup_router._token_matches("preset-value")
    assert not setup_router._token_matches("other")


async def test_wrong_token_is_refused_before_any_database_work(monkeypatch):
    async def must_not_run(**_):
        raise AssertionError("provisioning ran without a valid token")

    monkeypatch.setattr(setup_router, "provision_tenant", must_not_run)
    response = await setup_router.setup_submit(
        _request(), instance_name="RAIN", accent_color="#000000", tenant_name="Acme",
        tenant_slug="acme", admin_email="a@example.com", admin_name="A",
        admin_password="long-enough-password", token="guess", logo=None,
    )
    assert response.status_code == 403
