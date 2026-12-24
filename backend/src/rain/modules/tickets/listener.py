"""The syslog listener the `worker` container runs, meant to be
configured as a syslog-ng destination (push model -- see
docs/architecture.md for the syslog-ng destination snippet).

Three transports:

- UDP and plain TCP on SYSLOG_PORT. TCP uses LF-delimited framing
  (RFC 6587 non-transparent framing).
- TLS on SYSLOG_TLS_PORT (RFC 5425), only when a certificate and key are
  configured. Accepts octet-counted framing, which RFC 5425 requires,
  and LF-delimited framing from senders that use it anyway (see
  rain.modules.tickets.syslog_framing). Setting SYSLOG_TLS_CLIENT_CA_FILE
  turns on mutual TLS: a sender must present a certificate that chains
  to that CA bundle.

Per received line: parse -> resolve tenant (control.syslog_source_map) ->
persist into that tenant's syslog_events -> publish to the live viewer ->
evaluate ticket_rules, auto-creating + notifying on a match.

Received lines go into one bounded queue (IngestPipeline) that a fixed
number of worker tasks drain, so a burst can't create unlimited work or
outrun the database connection pool. When the queue is full, TCP and TLS
senders are paused until there's room (syslog-ng buffers on its side
meanwhile), and UDP lines are dropped and counted, since UDP has no way
to ask a sender to wait. rain.modules.tickets.metrics counts all of it.
"""
from __future__ import annotations

import asyncio
import collections
import datetime as dt
import json
import logging
import ssl
import time

from sqlalchemy import delete, select

from rain.core.tenant_config import get_tenant_config
from rain.db.base import control_session, tenant_session
from rain.db.control_models import Tenant
from rain.db.tenant_models import SyslogEvent
from rain.modules.tickets import metrics, rules
from rain.modules.tickets.event_formats import detect_and_parse, summarize
from rain.modules.tickets.live_bus import live_bus
from rain.modules.tickets.routing import resolve_tenant_for_event
from rain.modules.tickets.syslog_framing import FramingError, SyslogFrameDecoder
from rain.modules.tickets.syslog_parser import parse_line, severity_label
from rain.settings import Settings

logger = logging.getLogger("rain.syslog_listener")

MAX_LINE_BYTES = 32 * 1024
RETENTION_SWEEP_INTERVAL_SECONDS = 3600

DROP_WARNING_INTERVAL_SECONDS = 60


class IngestPipeline:
    """A bounded queue of received lines and the worker tasks that
    process them. Each queued item carries its receive time, so the
    processing-time metric includes time spent waiting in the queue."""

    def __init__(self, size: int, workers: int) -> None:
        self.queue: asyncio.Queue[tuple[str, float]] = asyncio.Queue(maxsize=max(size, 1))
        self.worker_count = max(workers, 1)
        self._workers: list[asyncio.Task] = []
        self._last_drop_warning = 0.0

    def start(self) -> None:
        metrics.queue_depth.read = self.queue.qsize
        metrics.queue_capacity.read = lambda: self.queue.maxsize
        self._workers = [asyncio.create_task(self._work()) for _ in range(self.worker_count)]

    def offer(self, line: str) -> bool:
        """Queues a line without waiting; False when the queue is full."""
        try:
            self.queue.put_nowait((line, time.monotonic()))
            return True
        except asyncio.QueueFull:
            return False

    async def put(self, line: str) -> None:
        """Queues a line, waiting for room when the queue is full."""
        await self.queue.put((line, time.monotonic()))

    def note_drop(self, transport: str) -> None:
        metrics.dropped.inc("queue_full")
        now = time.monotonic()
        if now - self._last_drop_warning >= DROP_WARNING_INTERVAL_SECONDS:
            self._last_drop_warning = now
            logger.warning(
                "syslog queue full (%d lines): dropping %s events. %d dropped so far. Raise SYSLOG_QUEUE_SIZE or "
                "SYSLOG_WORKERS, filter noise in syslog-ng, or send over TCP/TLS so senders wait instead",
                self.queue.maxsize, transport, metrics.dropped.total(),
            )

    async def _work(self) -> None:
        while True:
            line, received_at = await self.queue.get()
            try:
                # Looked up at call time, so tests can swap it out.
                await handle_raw_line(line)
            finally:
                metrics.processing_seconds.observe(time.monotonic() - received_at)
                self.queue.task_done()

    async def drain(self, timeout: float) -> None:
        """Waits for queued lines to finish, up to timeout seconds."""
        try:
            await asyncio.wait_for(self.queue.join(), timeout=timeout)
        except asyncio.TimeoutError:
            logger.warning("stopping with %d syslog lines still queued", self.queue.qsize())

    def close(self) -> None:
        for task in self._workers:
            task.cancel()
        self._workers = []


async def handle_raw_line(raw_line: str) -> None:
    try:
        raw_line = raw_line.strip()
        if not raw_line:
            return

        parsed = parse_line(raw_line)

        # CEF/JSON/kv-shaped message bodies (most SIEMs/EDRs -- Wazuh
        # included -- can emit any of the three) get recognized here and
        # turned into a readable summary + the fields their own parser
        # extracted, rather than staying an opaque blob. Standard syslog
        # text (event_format == "plain") is untouched -- same behavior
        # as before this existed.
        event_format, parsed_fields = detect_and_parse(parsed.message)
        message = summarize(event_format, parsed_fields, parsed.message) if parsed_fields else parsed.message

        async with control_session() as control_db:
            routing = await resolve_tenant_for_event(
                control_db, host=parsed.host, program=parsed.program, message=message
            )
        if routing.tenant is None:
            metrics.processed.inc("discarded" if routing.discarded else "unrouted")
            if routing.discarded:
                # Working as intended -- an admin deliberately set this
                # source to be dropped (tickets/live's "Discard these" or
                # a hand-added discard rule). Not worth a line above
                # debug for every single matching event.
                logger.debug("host=%s program=%s matched a discard rule; dropping event", parsed.host, parsed.program)
            else:
                # This is the case worth an admin actually seeing: the
                # event reached the listener and was parsed, but nothing
                # in Admin > Syslog Sources routes it anywhere -- at
                # plain logger.debug (the level this used to log at, and
                # below the default INFO level), a source with no
                # matching rule at all was silently indistinguishable
                # from one that never reached the listener in the first
                # place. Confirmed live: this is exactly what "sent a
                # test message, nothing showed up, nothing in the logs
                # either" turned out to be.
                logger.warning(
                    "no syslog_source_map rule matched host=%s program=%s -- event received but dropped "
                    "(add a route or catch-all rule in Admin > Syslog Sources if this wasn't intentional)",
                    parsed.host, parsed.program,
                )
            return
        tenant = routing.tenant

        async with tenant_session(tenant.schema_name) as db:
            event = SyslogEvent(
                host=parsed.host,
                program=parsed.program,
                facility=parsed.facility,
                severity=parsed.severity,
                message=message[:8000],
                raw=parsed.raw[:8000],
                event_format=event_format,
                parsed_fields=parsed_fields,
            )
            db.add(event)
            await db.commit()
            # No db.refresh(event) -- see rain.modules.tickets.service.
            # create_ticket for why a refresh after commit is both
            # unnecessary (expire_on_commit=False) and actively broken
            # (loses this session's tenant schema_translate_map on the
            # fresh connection checkout).

            await live_bus.publish(
                tenant.schema_name,
                json.dumps(
                    {
                        "id": event.id,
                        "received_at": event.received_at.isoformat(),
                        "host": event.host,
                        "program": event.program,
                        "severity": event.severity,
                        "severity_label": severity_label(event.severity),
                        "message": event.message[:500],
                        "event_format": event.event_format,
                    }
                ),
            )

            # evaluate_and_promote() -> apply_rule() -> service.create_ticket()
            # already evaluates Platform Event rules (notify Slack/email/
            # webhook/etc, if any are configured to match) -- no separate
            # notify step needed here.
            await rules.evaluate_and_promote(db, event)
        metrics.processed.inc("stored")
    except Exception:
        metrics.processed.inc("failed")
        logger.exception("failed to handle syslog line: %r", raw_line[:200])


class _TCPProtocol(asyncio.Protocol):
    """One plain TCP connection, LF-delimited. When the queue is full,
    the remaining lines wait in a per-connection backlog and the socket
    stops being read until the backlog is queued, so the sender waits."""

    def __init__(self, pipeline: IngestPipeline) -> None:
        self._pipeline = pipeline
        self._backlog: collections.deque[str] = collections.deque()
        self._draining = False

    def connection_made(self, transport: asyncio.BaseTransport) -> None:
        self.transport = transport
        self._decoder = SyslogFrameDecoder(max_frame_bytes=MAX_LINE_BYTES, octet_counting=False)

    def data_received(self, data: bytes) -> None:
        for frame in self._decoder.feed(data):
            metrics.received.inc("tcp")
            line = frame.decode("utf-8", errors="replace")
            if self._backlog or not self._pipeline.offer(line):
                self._backlog.append(line)
        if self._backlog and not self._draining:
            self._draining = True
            metrics.backpressure.inc("tcp")
            self.transport.pause_reading()
            asyncio.get_running_loop().create_task(self._drain_backlog())

    async def _drain_backlog(self) -> None:
        try:
            while self._backlog:
                await self._pipeline.put(self._backlog.popleft())
        finally:
            self._draining = False
            if not self.transport.is_closing():
                self.transport.resume_reading()


class _UDPProtocol(asyncio.DatagramProtocol):
    def __init__(self, pipeline: IngestPipeline) -> None:
        self._pipeline = pipeline

    def datagram_received(self, data: bytes, addr) -> None:
        metrics.received.inc("udp")
        if not self._pipeline.offer(data.decode("utf-8", errors="replace")):
            self._pipeline.note_drop("UDP")


TLS_HANDSHAKE_TIMEOUT_SECONDS = 10


def build_tls_context(settings: Settings) -> ssl.SSLContext | None:
    """The server-side TLS context for RFC 5425, or None when no
    certificate is configured. Raises (and so stops startup) when a
    configured file is missing or invalid: an operator who set these
    expects encrypted intake, and silently skipping it would leave
    senders failing with no clear cause."""
    cert_file = settings.syslog_tls_cert_file
    key_file = settings.syslog_tls_key_file
    if not cert_file and not key_file:
        return None
    if not cert_file or not key_file:
        raise ValueError("SYSLOG_TLS_CERT_FILE and SYSLOG_TLS_KEY_FILE must be set together")

    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    # RFC 5425 (as updated by RFC 9662) requires TLS 1.2 or later.
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(certfile=cert_file, keyfile=key_file)
    if settings.syslog_tls_client_ca_file:
        context.verify_mode = ssl.CERT_REQUIRED
        context.load_verify_locations(cafile=settings.syslog_tls_client_ca_file)
    return context


def _client_cn(writer: asyncio.StreamWriter) -> str | None:
    cert = writer.get_extra_info("peercert")
    if not cert:
        return None
    subject = dict(item for rdn in cert.get("subject", ()) for item in rdn)
    return subject.get("commonName")


def _tls_client_handler(context: ssl.SSLContext, pipeline: IngestPipeline):
    """Accepts a plain TCP connection and upgrades it to TLS here,
    instead of passing the context to create_server. asyncio only logs a
    failed server-side handshake in debug mode, and an operator setting
    up mutual TLS needs to see why a sender was refused."""

    async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        peer = writer.get_extra_info("peername")
        try:
            await asyncio.wait_for(writer.start_tls(context), timeout=TLS_HANDSHAKE_TIMEOUT_SECONDS)
        except (ssl.SSLError, OSError, asyncio.TimeoutError) as exc:
            logger.warning("syslog TLS handshake from %s failed: %s", peer, exc or type(exc).__name__)
            writer.close()
            return

        cn = _client_cn(writer)
        if cn:
            logger.info("syslog TLS connection from %s, client certificate CN=%s", peer, cn)
        else:
            logger.debug("syslog TLS connection from %s", peer)

        decoder = SyslogFrameDecoder(max_frame_bytes=MAX_LINE_BYTES, octet_counting=True)
        try:
            while data := await reader.read(65536):
                for frame in decoder.feed(data):
                    metrics.received.inc("tls")
                    line = frame.decode("utf-8", errors="replace")
                    if not pipeline.offer(line):
                        # Waiting here stops this connection being read,
                        # so the sender waits too.
                        metrics.backpressure.inc("tls")
                        await pipeline.put(line)
        except FramingError as exc:
            logger.warning("closing syslog TLS connection from %s: %s", peer, exc)
        except (ssl.SSLError, OSError) as exc:
            logger.debug("syslog TLS connection from %s ended: %s", peer, exc)
        finally:
            writer.close()

    return handle


async def start_listener(settings: Settings, host: str = "0.0.0.0") -> list:
    """Starts the processing queue and every configured transport, and
    returns the servers and transports plus the IngestPipeline (always
    last), for WorkerServices.stop to close."""
    loop = asyncio.get_running_loop()
    pipeline = IngestPipeline(settings.syslog_queue_size, settings.syslog_workers)
    pipeline.start()
    port = settings.syslog_port
    tcp_server = await loop.create_server(lambda: _TCPProtocol(pipeline), host, port)
    udp_transport, _ = await loop.create_datagram_endpoint(lambda: _UDPProtocol(pipeline), local_addr=(host, port))
    logger.info(
        "syslog listener up on %s:%s (tcp + udp), queue %d lines, %d workers",
        host, port, settings.syslog_queue_size, pipeline.worker_count,
    )
    handles: list = [tcp_server, udp_transport]
    tls_context = build_tls_context(settings)
    if tls_context is not None:
        tls_port = settings.syslog_tls_port
        tls_server = await asyncio.start_server(_tls_client_handler(tls_context, pipeline), host, tls_port)
        handles.append(tls_server)
        mtls = "client certificates required" if settings.syslog_tls_client_ca_file else "no client certificate check"
        logger.info("syslog TLS listener up on %s:%s (RFC 5425, %s)", host, tls_port, mtls)
    handles.append(pipeline)
    return handles


async def run_retention_sweep() -> None:
    """Trims each active tenant's syslog_events down to its configured
    retention window. Never deletes an event that was promoted into a
    ticket -- the ticket keeps its source_event_id valid."""
    async with control_session() as control_db:
        result = await control_db.execute(select(Tenant.schema_name).where(Tenant.is_active.is_(True)))
        schemas = list(result.scalars())

    for schema_name in schemas:
        try:
            async with tenant_session(schema_name) as db:
                retention_hours = await get_tenant_config(db, "event_retention_hours", 12)
                try:
                    retention_hours = float(retention_hours)
                except (TypeError, ValueError):
                    retention_hours = 12
                cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=retention_hours)
                await db.execute(
                    delete(SyslogEvent).where(SyslogEvent.received_at < cutoff, SyslogEvent.promoted_ticket_id.is_(None))
                )
                await db.commit()
        except Exception:
            logger.exception("retention sweep failed for schema %s", schema_name)


async def retention_loop() -> None:
    while True:
        await run_retention_sweep()
        await asyncio.sleep(RETENTION_SWEEP_INTERVAL_SECONDS)
