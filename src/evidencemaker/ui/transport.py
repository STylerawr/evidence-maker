"""Message transports between the UI host and AppController (contracts/ui-ipc.md).

Both ends call ``send`` from any thread. Received messages are handed to the receive callback only from
``poll``, so each side processes them on its own thread.
"""

import json
import queue
import threading


class _Transport:
    def __init__(self):
        self._inbox: queue.Queue = queue.Queue()
        self._callback = None
        self.closed = False

    def on_receive(self, callback) -> None:
        self._callback = callback

    def poll(self) -> None:
        if self._callback is None:
            return
        while True:
            try:
                message = self._inbox.get_nowait()
            except queue.Empty:
                return
            self._callback(message)


class InProcessTransport(_Transport):
    """Windows: dicts passed through queues."""

    def __init__(self):
        super().__init__()
        self._peer: "InProcessTransport | None" = None

    @classmethod
    def pair(cls):
        first, second = cls(), cls()
        first._peer, second._peer = second, first
        return first, second

    def send(self, message: dict) -> None:
        self._peer._inbox.put(message)

    def shutdown(self) -> None:
        """There is no child process to wait for."""


class PipeTransport(_Transport):
    """Mac: UTF-8 JSON lines over binary streams. stderr stays reserved for crashes."""

    def __init__(self, reader, writer):
        super().__init__()
        # The reader thread is still blocked when the UI child exits. Reading the unbuffered stream keeps it
        # from holding the buffer lock of sys.stdin at interpreter shutdown, which would abort the process.
        self._reader, self._writer = getattr(reader, "raw", reader), writer
        self._lock = threading.Lock()
        self._thread = threading.Thread(target=self._read, daemon=True)

    def start(self) -> None:
        self._thread.start()

    def send(self, message: dict) -> None:
        data = (json.dumps(message, ensure_ascii=False) + "\n").encode("utf-8")
        try:
            with self._lock:
                self._writer.write(data)
                self._writer.flush()
        except (OSError, ValueError):
            self.closed = True

    def join(self, timeout: float | None = None) -> None:
        self._thread.join(timeout)

    def _read(self) -> None:
        pending = b""
        try:
            while chunk := self._reader.read(65536):
                *lines, pending = (pending + chunk).split(b"\n")
                for line in lines:
                    self._accept(line)
        except (OSError, ValueError):
            pass
        finally:
            self.closed = True

    def _accept(self, line: bytes) -> None:
        try:
            message = json.loads(line.decode("utf-8"))
        except ValueError:
            return
        if isinstance(message, dict):
            self._inbox.put(message)
