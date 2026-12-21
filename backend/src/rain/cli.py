"""Entrypoints installed as console scripts (see pyproject.toml
[project.scripts]) -- `rain-web` and `rain-worker` are the two commands the
`app` and `worker` containers run (same image, different command)."""
from __future__ import annotations

import asyncio
import logging

import uvicorn

from rain.core.config_store import config_store
from rain.db import migrate, provisioning
from rain.db.base import dispose_engine
from rain.settings import get_settings
from rain.worker_runtime import WorkerServices

logger = logging.getLogger("rain.cli")


def run_web() -> None:
    # log_config=None: skip uvicorn's own logging.config.dictConfig() call
    # entirely and leave logging up to rain.main's logging.basicConfig().
    # The actual bug that made this app's logging go silent turned out to
    # be elsewhere -- migrations/*/env.py's fileConfig() call defaults to
    # disable_existing_loggers=True and was permanently disabling every
    # "rain.*" logger the moment the first migration ran at startup (fixed
    # there, with disable_existing_loggers=False) -- but dictConfig has
    # the exact same default-True footgun, so this stays as defense in
    # depth against the same class of bug recurring from uvicorn's side.
    # proxy_headers: honor X-Forwarded-Proto/-For from the reverse proxy
    # (Caddy, an ALB, an ingress), so request.url reflects the public
    # scheme and host. SAML's ACS URL and other absolute links depend on
    # it. Only peers in FORWARDED_ALLOW_IPS are trusted, so a client that
    # reaches this port directly can't spoof its address or scheme.
    settings = get_settings()
    port = settings.app_port
    uvicorn.run(
        "rain.main:app",
        host="0.0.0.0",
        port=port,
        log_level="info",
        ws="wsproto",
        log_config=None,
        proxy_headers=True,
        forwarded_allow_ips=settings.forwarded_allow_ips,
    )


async def _worker_main() -> None:
    logging.basicConfig(level=logging.INFO)
    # Defensive: bring the DB up to date even if the app container hasn't
    # started yet -- both processes run the same idempotent migration step.
    await migrate.wait_for_database()
    await migrate.upgrade_control_async()
    await provisioning.reconcile_all_tenant_schemas()
    await config_store.load_all()
    await config_store.start_listener()

    services = WorkerServices()
    await services.start()
    try:
        # Nothing else keeps this standalone process alive -- unlike an
        # app process embedding these same services (rain.main's
        # lifespan), which has uvicorn's own event loop for that.
        await asyncio.Event().wait()
    finally:
        await services.stop()
        await config_store.stop_listener()
        await dispose_engine()


def run_worker() -> None:
    try:
        asyncio.run(_worker_main())
    except KeyboardInterrupt:
        pass
