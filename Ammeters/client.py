import math
import socket

MAX_REPLY_BYTES = 64


def request_current_from_ammeter(
    port: int, command: bytes, timeout: float = 0.5
) -> float:
    """Send one command per connection and read the bounded response to EOF."""
    with socket.create_connection(("127.0.0.1", port), timeout=timeout) as peer:
        peer.sendall(command)
        peer.shutdown(socket.SHUT_WR)
        with peer.makefile("rb") as stream:
            raw = stream.read(MAX_REPLY_BYTES + 1)
    if not raw or len(raw) > MAX_REPLY_BYTES:
        raise ValueError("Empty or oversized response")
    if raw == b"ERR command":
        raise ValueError(f"Ammeter on port {port} rejected the command")
    value = float(raw)
    if not math.isfinite(value):
        raise ValueError("Non-finite current")
    return value
