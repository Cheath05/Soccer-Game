"""What was worked out from a career is good until the career changes.

Every page asks for what it shows each time it opens, and most of the time nothing has happened
since it last asked. ``SameAnswers`` keeps the answers to the career's GET requests and gives them
again, byte for byte, until something is written to the career; ``Watch`` tells when that is.

The test is SQLite's own: ``PRAGMA data_version``, asked on a connection that never writes, changes
whenever anyone else commits to the file: a request, a match being recorded or a sim worker's
process. So no writer has to remember to say so, and an answer can't outlive what it was made from.
"""

import sqlite3
import threading
from pathlib import Path
from typing import TYPE_CHECKING, Any

from starlette.types import ASGIApp, Message, Receive, Scope, Send

if TYPE_CHECKING:
    from footsim.api.session import SessionRegistry

# The GET requests answered from the career's database and the game's fixed definitions alone.
# Left out: what else the server knows (health, the saves, a sim's progress, signing in).
CAREER = tuple(f"/api/{name}" for name in (
    "calendar", "career", "club", "clubs", "college", "competitions", "cups", "draft", "europe",
    "finances", "fixtures", "international", "manager", "market", "mls", "players", "program",
    "recruiting", "seasons", "settings", "tactics", "transfers", "world/nations"))
NOT_CAREER = ("/api/career/sim",)  # its own page of the server's memory...
STILL_CAREER = ("/api/career/sim/targets",)  # ...but for this
MOST = 16 * 1024 * 1024  # bytes of answers kept for one career

# A career's version: which opening of the file (another connection counts its own way), and
# SQLite's count of the changes since.
Version = tuple[int, int]


def _under(path: str, roots: tuple[str, ...]) -> bool:
    return any(path == root or path.startswith(f"{root}/") for root in roots)


def from_career(path: str) -> bool:
    return _under(path, CAREER) and (not _under(path, NOT_CAREER) or _under(path, STILL_CAREER))


class Watch:
    """Whether a career's database has changed, and what is kept until it does."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._conn: sqlite3.Connection | None = None
        self._lock = threading.Lock()
        self._closed = False
        self._opened = 0
        self._version: Version = (0, 0)
        self._kept: dict[Any, Any] = {}
        self._size = 0

    def version(self) -> Version:
        """The career's version: another number after every change. What was kept from before a
        change is dropped here."""
        with self._lock:
            return self._look()

    def _look(self) -> Version:
        if self._closed:
            return (0, 0)
        if self._conn is None:
            self._conn = sqlite3.connect(self._path, check_same_thread=False)
            self._opened += 1
        version = (self._opened,
                   int(self._conn.execute("PRAGMA data_version").fetchone()[0]))
        if version != self._version:
            self._version = version
            self._kept.clear()
            self._size = 0
        return version

    def get(self, key: Any) -> tuple[Version, Any]:
        """The version now, and what is kept under ``key`` (None: nothing)."""
        with self._lock:
            version = self._look()
            return version, self._kept.get(key)

    def keep(self, key: Any, value: Any, version: Version, size: int = 0) -> None:
        """Keep ``value``, all of it read since the career was at ``version``: unless it has
        changed since, when some of it may be from before the change and some from after."""
        with self._lock:
            if self._closed or self._look() != version or self._size + size > MOST:
                return
            self._kept[key] = value
            self._size += size

    def rest(self) -> None:
        """Let go of the file; the next look opens it again."""
        with self._lock:
            if self._conn is not None:
                self._conn.close()
            self._conn = None
            self._kept.clear()
            self._size = 0

    def close(self) -> None:
        self.rest()
        with self._lock:
            self._closed = True


class SameAnswers:
    """The middleware: a GET of the career's, asked again before anything changed, is given the
    answer it had."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] != "GET" or not from_career(scope["path"]):
            await self.app(scope, receive, send)
            return
        registry: SessionRegistry = scope["app"].state.registry
        watch = registry.for_account(scope["state"]["account"]).watch
        if watch is None:
            await self.app(scope, receive, send)
            return
        key = (scope["path"], scope["query_string"])
        version, known = watch.get(key)
        if known is not None:
            headers, body = known
            await send({"type": "http.response.start", "status": 200, "headers": list(headers)})
            await send({"type": "http.response.body", "body": body})
            return
        messages: list[Message] = []

        async def listen(message: Message) -> None:
            messages.append(message)
            await send(message)

        await self.app(scope, receive, listen)
        if len(messages) >= 2 and messages[0].get("status") == 200:
            body = b"".join(m.get("body", b"") for m in messages[1:])
            watch.keep(key, (tuple(messages[0]["headers"]), body), version, len(body))
