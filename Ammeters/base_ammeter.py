import logging
import random
import socketserver
import threading
from abc import ABC, abstractmethod
from collections.abc import Iterator
from contextlib import contextmanager


class AmmeterEmulatorBase(ABC):
    def __init__(self, port: int, reference: bool = False):
        self.port = port
        self.reference = reference

    def input_value(self, low: float, high: float, fixed: float) -> float:
        return fixed if self.reference else random.uniform(low, high)

    @property
    @abstractmethod
    def get_current_command(self) -> bytes: ...

    @abstractmethod
    def measure_current(self) -> float: ...

    @contextmanager
    def running(self) -> Iterator[int]:
        """Bind before yielding, including when the OS selects an ephemeral port."""
        meter = self

        class Handler(socketserver.StreamRequestHandler):
            timeout = 1.0

            def handle(self) -> None:
                try:
                    command = meter.get_current_command
                    if self.rfile.read(len(command) + 1) != command:
                        self.wfile.write(b"ERR command")
                        return
                    self.wfile.write(str(meter.measure_current()).encode("ascii"))
                except OSError as exc:
                    logging.getLogger(__name__).debug("Disconnected peer: %s", exc)

        with socketserver.TCPServer(("127.0.0.1", self.port), Handler) as server:
            worker = threading.Thread(
                target=server.serve_forever, kwargs={"poll_interval": 0.02}
            )
            worker.start()
            try:
                yield server.server_address[1]
            finally:
                server.shutdown()
                worker.join()
