"""Syslog framing (RFC 6587) and the RFC 5425 TLS listener."""
from __future__ import annotations

import asyncio
import datetime as dt
import logging
import ssl

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

from rain.modules.tickets import listener
from rain.modules.tickets.syslog_framing import FramingError, SyslogFrameDecoder
from rain.settings import Settings

MSG_A = b"<34>1 2026-12-21T10:00:00Z host-a app - - - first message"
MSG_B = b"<34>1 2026-12-21T10:00:01Z host-b app - - - second message"


def _octet(msg: bytes) -> bytes:
    return str(len(msg)).encode() + b" " + msg


# --- framing -----------------------------------------------------------


def test_octet_counted_frames():
    decoder = SyslogFrameDecoder(max_frame_bytes=1024, octet_counting=True)
    assert decoder.feed(_octet(MSG_A) + _octet(MSG_B)) == [MSG_A, MSG_B]


def test_octet_counted_frame_split_across_reads():
    decoder = SyslogFrameDecoder(max_frame_bytes=1024, octet_counting=True)
    data = _octet(MSG_A)
    assert decoder.feed(data[:1]) == []  # only part of the length prefix
    assert decoder.feed(data[1:10]) == []
    assert decoder.feed(data[10:]) == [MSG_A]


def test_message_containing_newline_stays_one_frame():
    msg = b"<34>1 - host app - - - line one\nline two"
    decoder = SyslogFrameDecoder(max_frame_bytes=1024, octet_counting=True)
    assert decoder.feed(_octet(msg)) == [msg]


def test_lf_framing_accepted_when_octet_counting_enabled():
    decoder = SyslogFrameDecoder(max_frame_bytes=1024, octet_counting=True)
    assert decoder.feed(MSG_A + b"\n" + MSG_B + b"\r\n") == [MSG_A, MSG_B]


def test_mixed_framing_and_stray_separators():
    decoder = SyslogFrameDecoder(max_frame_bytes=1024, octet_counting=True)
    assert decoder.feed(_octet(MSG_A) + b"\n" + MSG_B + b"\n") == [MSG_A, MSG_B]


def test_digits_without_space_fall_back_to_lf():
    decoder = SyslogFrameDecoder(max_frame_bytes=1024, octet_counting=True)
    assert decoder.feed(b"2026-12-21 plain line\n") == [b"2026-12-21 plain line"]


def test_oversized_declared_length_raises():
    decoder = SyslogFrameDecoder(max_frame_bytes=100, octet_counting=True)
    with pytest.raises(FramingError):
        decoder.feed(b"5000 <34>...")


def test_plain_tcp_mode_ignores_length_prefix():
    decoder = SyslogFrameDecoder(max_frame_bytes=1024, octet_counting=False)
    assert decoder.feed(b"12 not a length\n") == [b"12 not a length"]


def test_lf_mode_trims_runaway_line():
    decoder = SyslogFrameDecoder(max_frame_bytes=16, octet_counting=False)
    assert decoder.feed(b"x" * 100) == []
    assert decoder.feed(b"tail\n") == [b"x" * 16 + b"tail"]


# --- TLS listener --------------------------------------------------------


def _make_cert(tmp_path, name: str, issuer_key=None, issuer_name=None, is_ca: bool = False):
    key = ec.generate_private_key(ec.SECP256R1())
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)])
    now = dt.datetime.now(dt.timezone.utc)
    builder = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer_name or subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - dt.timedelta(minutes=1))
        .not_valid_after(now + dt.timedelta(days=1))
        .add_extension(x509.BasicConstraints(ca=is_ca, path_length=None), critical=True)
    )
    if not is_ca:
        builder = builder.add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost")]), critical=False)
    cert = builder.sign(issuer_key or key, hashes.SHA256())
    cert_path = tmp_path / f"{name}.crt"
    key_path = tmp_path / f"{name}.key"
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(
        key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    )
    return cert, key, cert_path, key_path


@pytest.fixture
def pki(tmp_path):
    ca_cert, ca_key, ca_path, _ = _make_cert(tmp_path, "test-ca", is_ca=True)
    _, _, server_crt, server_key = _make_cert(tmp_path, "server", ca_key, ca_cert.subject)
    _, _, client_crt, client_key = _make_cert(tmp_path, "sender", ca_key, ca_cert.subject)
    return {
        "ca": ca_path,
        "server": (server_crt, server_key),
        "client": (client_crt, client_key),
    }


@pytest.fixture
def received(monkeypatch):
    lines: list[str] = []

    async def fake_handle(raw_line: str) -> None:
        lines.append(raw_line)

    monkeypatch.setattr(listener, "handle_raw_line", fake_handle)
    return lines


async def _run_listener(settings: Settings):
    handles = await listener.start_listener(settings, host="127.0.0.1")
    tls_server = handles[2]
    return handles, tls_server.sockets[0].getsockname()[1]


async def _close(handles):
    for handle in handles:
        handle.close()
    for handle in handles:
        if isinstance(handle, asyncio.AbstractServer):
            # Lets in-flight connection handlers see EOF and finish.
            await asyncio.wait_for(handle.wait_closed(), timeout=5)


def _settings(pki, *, mtls: bool) -> Settings:
    return Settings(
        syslog_port=0,
        syslog_tls_port=0,
        syslog_tls_cert_file=str(pki["server"][0]),
        syslog_tls_key_file=str(pki["server"][1]),
        syslog_tls_client_ca_file=str(pki["ca"]) if mtls else "",
    )


def _client_context(pki, *, with_cert: bool) -> ssl.SSLContext:
    context = ssl.create_default_context(cafile=str(pki["ca"]))
    if with_cert:
        context.load_cert_chain(str(pki["client"][0]), str(pki["client"][1]))
    return context


async def _wait_for(lines: list[str], count: int) -> None:
    for _ in range(100):
        if len(lines) >= count:
            return
        await asyncio.sleep(0.01)


async def test_tls_listener_receives_octet_counted_messages(pki, received):
    handles, port = await _run_listener(_settings(pki, mtls=False))
    try:
        _, writer = await asyncio.open_connection(
            "127.0.0.1", port, ssl=_client_context(pki, with_cert=False), server_hostname="localhost"
        )
        writer.write(_octet(MSG_A) + _octet(MSG_B))
        await writer.drain()
        await _wait_for(received, 2)
        writer.close()
    finally:
        await _close(handles)
    assert received == [MSG_A.decode(), MSG_B.decode()]


async def test_mtls_accepts_sender_with_trusted_certificate(pki, received, caplog):
    caplog.set_level(logging.INFO, logger="rain.syslog_listener")
    handles, port = await _run_listener(_settings(pki, mtls=True))
    try:
        _, writer = await asyncio.open_connection(
            "127.0.0.1", port, ssl=_client_context(pki, with_cert=True), server_hostname="localhost"
        )
        writer.write(_octet(MSG_A))
        await writer.drain()
        await _wait_for(received, 1)
        writer.close()
    finally:
        await _close(handles)
    assert received == [MSG_A.decode()]
    assert any("CN=sender" in r.getMessage() for r in caplog.records)


async def test_mtls_rejects_sender_without_certificate(pki, received, caplog):
    handles, port = await _run_listener(_settings(pki, mtls=True))
    try:
        reader, writer = await asyncio.open_connection(
            "127.0.0.1", port, ssl=_client_context(pki, with_cert=False), server_hostname="localhost"
        )
        writer.write(_octet(MSG_A))
        # TLS 1.3 finishes the client side of the handshake before the
        # server checks the certificate, so the rejection shows up on the
        # next read instead of in open_connection.
        with pytest.raises((ssl.SSLError, ConnectionError)):
            await writer.drain()
            await asyncio.wait_for(reader.read(), timeout=2)
            raise ConnectionError("server closed the connection")
        writer.close()
    finally:
        await _close(handles)
    assert received == []
    assert any("handshake" in r.getMessage() and "failed" in r.getMessage() for r in caplog.records)


def test_no_tls_context_without_certificate():
    assert listener.build_tls_context(Settings()) is None


def test_tls_requires_both_cert_and_key(pki):
    with pytest.raises(ValueError):
        listener.build_tls_context(Settings(syslog_tls_cert_file=str(pki["server"][0])))
