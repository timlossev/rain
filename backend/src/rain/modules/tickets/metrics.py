"""In-process counters for the syslog pipeline, served in the Prometheus
text format by a small HTTP endpoint the worker starts (see
start_metrics_server) and summarized in the worker log once a minute.

Dependency-free on purpose: a handful of counters, gauges, and one
histogram cover what an operator needs to see under load (events in,
dropped, queued, promoted, and how long each one took), and the text
format is simple enough to write by hand.
"""
from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable

logger = logging.getLogger("rain.metrics")

SUMMARY_INTERVAL_SECONDS = 60


class Counter:
    def __init__(self, name: str, help_text: str, label: str | None = None) -> None:
        self.name = name
        self.help = help_text
        self.label = label
        self.values: dict[str, float] = {}

    def inc(self, label_value: str = "", amount: float = 1) -> None:
        self.values[label_value] = self.values.get(label_value, 0) + amount

    def total(self) -> float:
        return sum(self.values.values())

    def render(self) -> list[str]:
        lines = [f"# HELP {self.name} {self.help}", f"# TYPE {self.name} counter"]
        if not self.values and self.label is None:
            lines.append(f"{self.name} 0")
        for label_value, value in sorted(self.values.items()):
            labels = f'{{{self.label}="{label_value}"}}' if self.label else ""
            lines.append(f"{self.name}{labels} {value:g}")
        return lines


class Gauge:
    """Reads its value from a callback at render time, so it never goes
    stale (queue depth, cached model count)."""

    def __init__(self, name: str, help_text: str, read: Callable[[], float] = lambda: 0) -> None:
        self.name = name
        self.help = help_text
        self.read = read

    def render(self) -> list[str]:
        return [f"# HELP {self.name} {self.help}", f"# TYPE {self.name} gauge", f"{self.name} {self.read():g}"]


class Histogram:
    def __init__(self, name: str, help_text: str, buckets: tuple[float, ...]) -> None:
        self.name = name
        self.help = help_text
        self.buckets = buckets
        self.counts = [0] * len(buckets)
        self.count = 0
        self.sum = 0.0

    def observe(self, value: float) -> None:
        self.count += 1
        self.sum += value
        for i, upper in enumerate(self.buckets):
            if value <= upper:
                self.counts[i] += 1

    def render(self) -> list[str]:
        lines = [f"# HELP {self.name} {self.help}", f"# TYPE {self.name} histogram"]
        for upper, count in zip(self.buckets, self.counts):
            lines.append(f'{self.name}_bucket{{le="{upper:g}"}} {count}')
        lines.append(f'{self.name}_bucket{{le="+Inf"}} {self.count}')
        lines.append(f"{self.name}_sum {self.sum:.6f}")
        lines.append(f"{self.name}_count {self.count}")
        return lines


received = Counter("rain_syslog_events_received_total", "Syslog lines received, by transport.", "transport")
dropped = Counter("rain_syslog_events_dropped_total", "Syslog lines dropped before processing, by reason.", "reason")
processed = Counter("rain_syslog_events_processed_total", "Syslog lines processed, by outcome.", "outcome")
backpressure = Counter(
    "rain_syslog_backpressure_total", "Times a TCP or TLS sender was paused because the queue was full.", "transport"
)
tickets_created = Counter("rain_tickets_created_from_events_total", "Tickets opened by Event Promotion Policies.")
repeats_folded = Counter("rain_ticket_repeats_folded_total", "Repeat events folded into an open ticket.")
repeat_comments = Counter("rain_ticket_repeat_comments_total", "Repeat-summary comments posted on tickets.")
ml_scored = Counter("rain_ml_events_scored_total", "Events scored by ML anomaly models.")
ml_fired = Counter("rain_ml_anomalies_fired_total", "Anomalies that cleared warm-up, threshold, and cooldown.")
ml_flushes = Counter("rain_ml_model_flushes_total", "ML model checkpoints written to the database.")
processing_seconds = Histogram(
    "rain_syslog_event_processing_seconds",
    "Time from receiving a syslog line to finishing its processing, queue wait included.",
    (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30),
)
queue_depth = Gauge("rain_syslog_queue_depth", "Syslog lines waiting to be processed.")
queue_capacity = Gauge("rain_syslog_queue_capacity", "Maximum syslog lines the queue holds.")
ml_models_cached = Gauge("rain_ml_models_cached", "ML anomaly models held in memory.")

_ALL = [
    received, dropped, processed, backpressure, tickets_created, repeats_folded, repeat_comments,
    ml_scored, ml_fired, ml_flushes, processing_seconds, queue_depth, queue_capacity, ml_models_cached,
]


def render() -> str:
    lines: list[str] = []
    for metric in _ALL:
        lines.extend(metric.render())
    return "\n".join(lines) + "\n"


async def _handle_http(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    try:
        request_line = await asyncio.wait_for(reader.readline(), timeout=5)
        while (await asyncio.wait_for(reader.readline(), timeout=5)) not in (b"\r\n", b"\n", b""):
            pass
        parts = request_line.decode("latin-1").split()
        if len(parts) >= 2 and parts[0] == "GET" and parts[1].split("?")[0] == "/metrics":
            body = render().encode()
            head = b"HTTP/1.1 200 OK\r\nContent-Type: text/plain; version=0.0.4; charset=utf-8\r\n"
        else:
            body = b"not found\n"
            head = b"HTTP/1.1 404 Not Found\r\nContent-Type: text/plain\r\n"
        writer.write(head + f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n".encode() + body)
        await writer.drain()
    except (asyncio.TimeoutError, ConnectionError):
        pass
    finally:
        writer.close()


async def start_metrics_server(host: str, port: int) -> asyncio.AbstractServer | None:
    """Serves GET /metrics on host:port. Port 0 turns it off."""
    if not port:
        return None
    server = await asyncio.start_server(_handle_http, host, port)
    logger.info("metrics endpoint up on http://%s:%s/metrics", host, port)
    return server


async def summary_loop() -> None:
    """One log line a minute with the rates that matter, so a slowdown
    shows up in the worker log even without a Prometheus scraper."""
    last_received = received.total()
    last_time = time.monotonic()
    while True:
        await asyncio.sleep(SUMMARY_INTERVAL_SECONDS)
        now = time.monotonic()
        total = received.total()
        rate = (total - last_received) / max(now - last_time, 1e-9)
        last_received, last_time = total, now
        avg_ms = (processing_seconds.sum / processing_seconds.count * 1000) if processing_seconds.count else 0
        logger.info(
            "syslog: %.1f events/s, queue %d/%d, dropped %d, tickets created %d, repeats folded %d, "
            "avg processing %.1f ms",
            rate, queue_depth.read(), queue_capacity.read(), dropped.total(), tickets_created.total(),
            repeats_folded.total(), avg_ms,
        )
