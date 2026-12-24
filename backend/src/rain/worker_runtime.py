"""The syslog listener + background loops (retention sweep, calendar sweep,
LDAP sync) as a start()/stop() pair, independent of whichever process
already brought the DB up to date and loaded config before calling it.
Two callers:

- rain.cli._worker_main: the standalone `rain-worker` process, after its
  own migrate/config_store setup, blocking on this until shutdown.
- rain.main's lifespan, when Settings.embed_worker is true: folds these
  same services into the `app` process instead of a separate `worker`
  container -- see docker-compose.yml's "minimal mode" comment. uvicorn's
  own event loop is what keeps the process (and these background tasks)
  alive here, not a blocking serve_forever() call the way the standalone
  worker process needs one -- an asyncio server/datagram endpoint is
  already accepting connections as soon as it's created, no separate
  "now actually serve" step required.
"""
from __future__ import annotations

import asyncio
import logging

from rain.settings import get_settings

logger = logging.getLogger("rain.worker_runtime")


class WorkerServices:
    def __init__(self) -> None:
        self._listener_handles: list = []
        self._tasks: list[asyncio.Task] = []

    async def start(self) -> None:
        # Imported locally, not at module load time: these pull in the
        # tenant model/service layer, which this module is deliberately
        # kept independent of so importing it (e.g. from rain.main, at
        # the top of the file, before settings are even read) can't
        # accidentally widen rain.main's own import surface just to
        # reach Settings.embed_worker's off-by-default case.
        from rain.modules.auth.ldap_sync import ldap_sync_loop
        from rain.modules.calendar.sweep import calendar_sweep_loop
        from rain.modules.tickets import metrics, rules
        from rain.modules.tickets.listener import retention_loop, start_listener
        from rain.modules.tickets.live_bus import live_bus

        await live_bus.start()
        settings = get_settings()
        # This process owns syslog ingestion, so anomaly models live in
        # memory here and are checkpointed to the database periodically.
        rules.ml_cache.enable()
        self._listener_handles = await start_listener(settings)
        metrics_server = await metrics.start_metrics_server(settings.metrics_bind_address, settings.metrics_port)
        if metrics_server is not None:
            self._listener_handles.append(metrics_server)
        self._tasks = [
            asyncio.create_task(retention_loop()),
            asyncio.create_task(calendar_sweep_loop()),
            asyncio.create_task(ldap_sync_loop()),
            asyncio.create_task(rules.ml_cache.flush_loop()),
            asyncio.create_task(metrics.summary_loop()),
        ]
        logger.info("worker services up: syslog listener + rule engine + notifications + calendar sweep + LDAP sync")

    async def stop(self) -> None:
        from rain.modules.tickets import rules
        from rain.modules.tickets.listener import IngestPipeline
        from rain.modules.tickets.live_bus import live_bus

        for task in self._tasks:
            task.cancel()
        self._tasks = []
        # Stop accepting new lines first, then let queued ones finish,
        # then save the anomaly models they updated.
        pipelines = [h for h in self._listener_handles if isinstance(h, IngestPipeline)]
        for handle in self._listener_handles:
            if not isinstance(handle, IngestPipeline):
                handle.close()
                if isinstance(handle, asyncio.AbstractServer):
                    await handle.wait_closed()
        for pipeline in pipelines:
            await pipeline.drain(timeout=10)
            pipeline.close()
        self._listener_handles = []
        await rules.ml_cache.flush_all()
        await live_bus.stop()
