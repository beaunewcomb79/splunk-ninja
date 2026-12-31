"""Hang protection: exit when the event loop stops running.

PM2 restarts a gateway that dies but cannot see one that is frozen. A task on
the event loop records a beat every second; a separate thread checks it, and
ends the process when no beat arrived for ``limit_s``. The clock is monotonic,
which stands still while the Mac sleeps, so waking up is not mistaken for a hang.
"""

from __future__ import annotations

import asyncio
import faulthandler
import os
import sys
import threading
import time

EXIT_CODE = 70


class Watchdog:
    def __init__(self, limit_s: float = 60.0, check_every_s: float = 2.0, on_hang=None) -> None:
        self._limit = limit_s
        self._check_every = check_every_s
        self._on_hang = on_hang or self._exit
        self._beat = time.monotonic()
        self._stop = threading.Event()
        self._task: asyncio.Task | None = None

    def start(self) -> None:
        """Start watching the running event loop."""
        self._beat = time.monotonic()
        self._task = asyncio.create_task(self._beat_forever(), name="watchdog-beat")
        threading.Thread(target=self._watch, name="watchdog", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()
        if self._task:
            self._task.cancel()

    async def _beat_forever(self) -> None:
        while True:
            self._beat = time.monotonic()
            await asyncio.sleep(1)

    def _watch(self) -> None:
        while not self._stop.wait(self._check_every):
            silent = time.monotonic() - self._beat
            if silent > self._limit:
                self._on_hang(silent)
                return

    @staticmethod
    def _exit(silent: float) -> None:
        # Not the logging module: its handlers may be what is stuck.
        print(f"WATCHDOG: event loop silent for {silent:.0f}s, exiting", file=sys.stderr, flush=True)
        faulthandler.dump_traceback(file=sys.stderr, all_threads=True)
        os._exit(EXIT_CODE)
