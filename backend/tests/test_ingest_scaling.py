"""The syslog ingest queue, sender backpressure, the bounded Local Outlier
Factor model, and the metrics endpoint. No database needed: the line
handler is swapped for a fake."""
from __future__ import annotations

import asyncio

import pytest

from rain.modules.tickets import listener, metrics
from rain.modules.tickets.rules import WindowedLOF, _load_ml_model
from rain.settings import Settings


@pytest.fixture
def slow_handler(monkeypatch):
    """Records lines, taking a moment over each so the queue fills."""
    lines: list[str] = []
    gate = asyncio.Event()

    async def fake_handle(raw_line: str) -> None:
        await gate.wait()
        lines.append(raw_line)

    monkeypatch.setattr(listener, "handle_raw_line", fake_handle)
    return lines, gate


async def _wait_for(lines: list[str], count: int, timeout: float = 5) -> None:
    for _ in range(int(timeout / 0.01)):
        if len(lines) >= count:
            return
        await asyncio.sleep(0.01)


async def test_pipeline_refuses_lines_when_full(slow_handler):
    lines, gate = slow_handler
    pipeline = listener.IngestPipeline(size=3, workers=1)
    pipeline.start()
    try:
        assert pipeline.offer("a")
        await asyncio.sleep(0.01)  # the worker takes "a" and waits on the gate
        assert all(pipeline.offer(x) for x in ("b", "c", "d"))
        assert not pipeline.offer("e")
        gate.set()
        await pipeline.drain(timeout=5)
        assert lines == ["a", "b", "c", "d"]
    finally:
        pipeline.close()


async def test_udp_drops_and_counts_when_full(slow_handler):
    _, gate = slow_handler
    pipeline = listener.IngestPipeline(size=1, workers=1)
    pipeline.start()
    protocol = listener._UDPProtocol(pipeline)
    before = metrics.dropped.total()
    try:
        for i in range(5):
            protocol.datagram_received(f"<13>line {i}".encode(), ("127.0.0.1", 1))
            await asyncio.sleep(0)
        assert metrics.dropped.total() - before >= 3
    finally:
        gate.set()
        pipeline.close()


async def test_tcp_sender_waits_instead_of_losing_lines(slow_handler):
    """With a tiny queue, every line sent over TCP still arrives: the
    connection is paused while the queue is full, then resumed."""
    lines, gate = slow_handler
    handles = await listener.start_listener(
        Settings(syslog_port=0, syslog_queue_size=2, syslog_workers=1), host="127.0.0.1"
    )
    tcp_server = handles[0]
    port = tcp_server.sockets[0].getsockname()[1]
    try:
        _, writer = await asyncio.open_connection("127.0.0.1", port)
        writer.write(b"".join(f"<13>tcp line {i}\n".encode() for i in range(200)))
        await writer.drain()
        await asyncio.sleep(0.1)
        gate.set()
        await _wait_for(lines, 200)
        assert len(lines) == 200
        assert lines[0] == "<13>tcp line 0" and lines[-1] == "<13>tcp line 199"
        writer.close()
    finally:
        for handle in handles:
            handle.close()
        await tcp_server.wait_closed()


def test_windowed_lof_stays_bounded():
    model = WindowedLOF(max_points=60, keep_points=30)
    for i in range(500):
        x = {"severity": 6.0, "message_length": float(100 + i % 7), "hour_of_day": 9.0}
        model.score_one(x)
        model.learn_one(x)
    assert len(model.model.x_list) < 60


def test_saved_unbounded_lof_is_wrapped_on_load():
    import pickle

    from river import anomaly

    old = anomaly.LocalOutlierFactor()
    for i in range(30):
        old.learn_one({"severity": 6.0, "message_length": float(i), "hour_of_day": 1.0})
    loaded = _load_ml_model(pickle.dumps(old), "local_outlier_factor")
    assert isinstance(loaded, WindowedLOF)
    assert len(loaded.model.x_list) == 30


async def test_metrics_endpoint_serves_prometheus_text():
    metrics.received.inc("udp")
    server = await metrics.start_metrics_server("127.0.0.1", 0)
    assert server is None  # port 0 turns it off

    server = await asyncio.start_server(metrics._handle_http, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    try:
        reader, writer = await asyncio.open_connection("127.0.0.1", port)
        writer.write(b"GET /metrics HTTP/1.1\r\nHost: x\r\n\r\n")
        await writer.drain()
        response = (await reader.read()).decode()
        writer.close()
    finally:
        server.close()
        await server.wait_closed()
    assert response.startswith("HTTP/1.1 200 OK")
    assert "# TYPE rain_syslog_events_received_total counter" in response
    assert 'rain_syslog_events_received_total{transport="udp"}' in response
    assert "rain_syslog_event_processing_seconds_bucket" in response
