"""Lifecycle of the tkinter UI child process on Mac (contracts/ui-ipc.md "Lifecycle (Mac)", research R9)."""

import os
import subprocess
import sys

from ...ui.transport import PipeTransport

_SPAWNING = ("open_screen", "show_message")
_QUIT_TIMEOUT = 5.0


class UiChild:
    """Controller-side end of the UI link. Same interface as the in-process transport."""

    def __init__(self, input_hook, state_provider, on_lost, errorlog, command=None):
        self._input = input_hook
        self._state = state_provider
        self._on_lost = on_lost
        self._errorlog = errorlog
        self._command = command or [sys.executable, "-m", "evidencemaker.ui", "--ipc"]
        self._callback = None
        self._process = None
        self._transport = None

    def on_receive(self, callback) -> None:
        self._callback = callback

    def send(self, message: dict) -> None:
        if self._process is not None and self._process.poll() is not None:
            self._reap()
        if self._process is None:
            if message["type"] not in _SPAWNING:
                return
            try:
                self._spawn()
            except OSError as error:
                self._errorlog.log_error("start_ui", self._command[0], error)
                self._on_lost()
                return
        self._transport.send(message)

    def poll(self) -> None:
        if self._process is None:
            return
        self._transport.poll()
        if self._process is not None and self._process.poll() is not None:
            self._reap()

    def shutdown(self) -> None:
        """Wait for the child after ``quit`` was sent; kill it only if it ignores the request."""
        if self._process is None:
            return
        try:
            self._process.wait(_QUIT_TIMEOUT)
        except subprocess.TimeoutExpired:
            self._process.kill()
        self._process = self._transport = None

    def _spawn(self) -> None:
        self._process = subprocess.Popen(self._command, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self._transport = PipeTransport(self._process.stdout, self._process.stdin)
        self._transport.on_receive(self._callback)
        self._transport.start()
        self._input.set_own_pids(frozenset({os.getpid(), self._process.pid}))
        self._transport.send(self._state())

    def _reap(self) -> None:
        process, transport = self._process, self._transport
        self._process = self._transport = None
        transport.join(1.0)
        transport.poll()  # messages written just before the exit
        for stream in (process.stdin, process.stdout):
            try:
                stream.close()
            except OSError:
                pass
        self._input.set_own_pids(frozenset({os.getpid()}))
        if process.returncode != 0:
            self._errorlog.log_error("ui_process", "", f"exit status {process.returncode}")
        self._on_lost()
