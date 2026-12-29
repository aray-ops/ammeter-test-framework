import math
import socket


def request_current_from_ammeter(
    port: int, command: bytes, timeout: float = 0.5
) -> float:
    """Send one command per connection and read the bounded response to EOF."""
    with socket.create_connection(("127.0.0.1", port), timeout=timeout) as peer:
        peer.sendall(command)
        peer.shutdown(socket.SHUT_WR)
        with peer.makefile("rb") as stream:
            raw = stream.read(65)
    if not raw or len(raw) > 64:
        raise ValueError("Empty or oversized response")
    value = float(raw)
    if not math.isfinite(value):
        raise ValueError("Non-finite current")
    return value
