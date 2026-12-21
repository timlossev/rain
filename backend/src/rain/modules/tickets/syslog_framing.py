"""Splits a syslog TCP byte stream into individual messages.

Two framings exist for syslog over a stream (RFC 6587 section 3.4):

- Octet counting: ``MSG-LEN SP SYSLOG-MSG``, where MSG-LEN is the
  decimal byte length of the message. RFC 5425 (syslog over TLS)
  requires this framing.
- Non-transparent framing: messages separated by LF. Older senders use
  this over plain TCP, and some send it over TLS too.

``SyslogFrameDecoder`` with ``octet_counting=True`` detects the framing
per message, the way rsyslog and syslog-ng receivers do: a frame that
starts with a nonzero digit, followed by more digits and a space, is
octet counted; anything else is read up to the next LF. A syslog
message always starts with ``<PRI>``, so a real message never looks
like a length prefix.

With ``octet_counting=False`` the decoder reads LF-delimited lines
only, which is how the plain TCP listener has always behaved.
"""
from __future__ import annotations

# The longest MSG-LEN prefix accepted. Seven digits covers any length up
# to max_frame_bytes with room to spare; a longer digit run can't be a
# valid length here, so the frame is treated as LF-delimited instead.
_MAX_LENGTH_DIGITS = 7


class FramingError(ValueError):
    """The stream can't be trusted to resynchronize, for example a
    declared MSG-LEN above the configured limit. The caller should drop
    the connection; RFC 5425 section 4.3.1 allows a receiver to do so."""


class SyslogFrameDecoder:
    def __init__(self, *, max_frame_bytes: int, octet_counting: bool) -> None:
        self._max = max_frame_bytes
        self._octet_counting = octet_counting
        self._buffer = bytearray()

    def feed(self, data: bytes) -> list[bytes]:
        """Adds ``data`` to the buffer and returns every complete
        message it now holds, without trailing CR/LF. Raises
        FramingError on a stream that can't be recovered."""
        self._buffer += data
        frames: list[bytes] = []
        while True:
            frame = self._next_frame()
            if frame is None:
                break
            frames.append(frame)
        return frames

    def _next_frame(self) -> bytes | None:
        buf = self._buffer
        # Separators between octet-counted frames are optional, but some
        # senders add a trailing LF anyway. Skip them so they never start
        # an empty frame.
        while buf[:1] in (b"\n", b"\r"):
            del buf[:1]
        if not buf:
            return None

        if self._octet_counting and buf[:1] in b"123456789":
            length = self._parse_length()
            if length == -1:
                return None  # need more bytes to see the whole prefix
            if length is not None:
                prefix_len = len(str(length)) + 1
                if len(buf) < prefix_len + length:
                    return None
                frame = bytes(buf[prefix_len : prefix_len + length])
                del buf[: prefix_len + length]
                return frame.rstrip(b"\r\n")

        newline = buf.find(b"\n")
        if newline == -1:
            if len(buf) > self._max:
                # A sender that never sends LF. Keep the newest bytes, the
                # same recovery the plain TCP listener has always used.
                del buf[: len(buf) - self._max]
            return None
        frame = bytes(buf[:newline])
        del buf[: newline + 1]
        return frame.rstrip(b"\r")

    def _parse_length(self) -> int | None:
        """MSG-LEN at the start of the buffer. -1 means the prefix isn't
        complete yet. None means the bytes aren't a length prefix, so the
        frame falls back to LF framing."""
        buf = self._buffer
        digits = 0
        while digits < len(buf) and digits <= _MAX_LENGTH_DIGITS and buf[digits : digits + 1].isdigit():
            digits += 1
        if digits > _MAX_LENGTH_DIGITS:
            return None
        if digits == len(buf):
            return -1
        if buf[digits : digits + 1] != b" ":
            return None
        length = int(buf[:digits])
        if length > self._max:
            raise FramingError(f"declared message length {length} exceeds the {self._max}-byte limit")
        return length
