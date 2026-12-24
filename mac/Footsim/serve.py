"""The game's server for the Mac app: a child process of the window (main.swift), run by the
Python in the bundle. It's the phone's server (footsim.phone.main) and lives as long as the
window does: standard input is a pipe from the app, and when that closes, however the app went,
the server stops too."""

import os
import sys
import threading
import time
from pathlib import Path

RESOURCES = Path(__file__).resolve().parent
sys.path[:0] = [str(RESOURCES / "app/backend/src"), str(RESOURCES / "app_packages")]
sys.dont_write_bytecode = True  # the bundle stays as it was signed

from footsim.phone import main as phone  # noqa: E402


def _until_the_window_goes() -> None:
    sys.stdin.buffer.read()  # returns when the app has closed its end
    server = phone._server
    phone.pause()
    # Anything under way (a save, a day being played) gets a moment to finish. Whatever doesn't
    # is a transaction that never happened: careers are in SQLite.
    deadline = time.monotonic() + 4
    time.sleep(0.15)  # the server looks round every 0.1 s
    while server is not None and server.server_state.tasks and time.monotonic() < deadline:
        time.sleep(0.05)
    os._exit(0)


threading.Thread(target=_until_the_window_goes, daemon=True).start()
phone.main()
