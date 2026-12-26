"""The careers open on this server: one ``CareerSession`` per account (one open save each),
held by the ``SessionRegistry``. Without accounts (FOOTSIM_AUTH unset) there is one player,
the owner, playing from the saves folder itself, as before accounts existed."""

import logging
import os
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import Connection, Engine

from footsim.accounts.store import Account, AccountStore, saves_root
from footsim.api.problem_log import note_error
from footsim.api.unchanged import Watch
from footsim.core.paths import data_dir, saves_dir
from footsim.defs.loader import load_server
from footsim.defs.server import ServerDef
from footsim.persistence.database import check_schema, open_database
from footsim.persistence.migrations import migrate
from footsim.persistence.saves import SaveManager
from footsim.world.career import CAREER_STEPS, initialize_career
from footsim.world.college.recruiting import forget_overalls
from footsim.world.context import get_world
from footsim.world.fast_sim import forget_sheets
from footsim.world.finance import set_sandbox_budget
from footsim.world.market import forget_players
from footsim.world.meta import read_meta
from footsim.world.money import set_currency
from footsim.world.sandbox import give_manager, set_any_coach

log = logging.getLogger(__name__)


class NoCareer(Exception):
    pass


# Starting a career: setting up the world (``CAREER_STEPS``), then saving it.
START_STEPS = (*CAREER_STEPS, "Saving the career")


@dataclass(frozen=True)
class StartProgress:
    """How far a new career has got: ``step`` (a ``START_STEPS`` label) is stage ``done`` + 1
    of ``total``."""
    step: str
    done: int
    total: int = len(START_STEPS)

    @classmethod
    def at(cls, index: int) -> "StartProgress":
        return cls(step=START_STEPS[index], done=index)


class CareerSession:
    def __init__(self, saves_root: Path, base_world: Path, keep_backups: int = 5) -> None:
        self.saves = SaveManager(saves_root, keep_backups=keep_backups)
        self.base_world = base_world
        self.slot: int | None = None
        self._engine: Engine | None = None
        # Writes (advance, play, tactics) are serialised; SQLite has one writer anyway.
        self.lock = threading.RLock()
        # Matches being watched, by fixture id. They belong to the career that was loaded
        # when they started: loading or starting a career discards them, and ``generation``
        # lets a match that finishes afterwards see it no longer belongs to this career.
        self.live_matches: dict[int, Any] = {}
        self.trial: Any = None  # a match being played as one man (api/play.py): not the career's
        self.generation = 0
        self.sim: Any = None  # the latest sim-to-date job (api/sim.py), running or finished
        # Worker processes for heavy simulation (api/workers.py); 0 runs it in the server.
        self.sim_workers = 0
        # The career being started, while it is (``new_career``): the start page shows it.
        self.starting: StartProgress | None = None
        # The autosave after an action is made behind its answer (``autosave``).
        self._saver: threading.Thread | None = None  # making one now
        self._due = False  # another is wanted after it
        self._failed: Exception | None = None  # the last one's error, for the next action
        self._saver_state = threading.Lock()  # guards the three above, for moments only
        self._writing = threading.Lock()  # one save file at a time (they share slot.json)
        self.watch: Watch | None = None  # what was worked out from the career as it now stands

    @property
    def busy(self) -> bool:
        """A match is being watched or a sim-to-date is running."""
        return bool(self.live_matches) or bool(self.sim is not None and self.sim.running)

    @property
    def active(self) -> bool:
        return self._engine is not None

    @property
    def engine(self) -> Engine:
        if self._engine is None:
            raise NoCareer("no career loaded")
        return self._engine

    def _open(self, slot: int, working: Path) -> None:
        self.close()
        engine = open_database(working)
        try:
            migrate(engine)  # the working copy only; the save file changes on the next save
            check_schema(engine)
        except Exception:
            engine.dispose()
            raise
        self._engine = engine
        self.slot = slot
        self.watch = Watch(working)

    def new_career(self, slot: int, club_id: int | None, manager_name: str,
                   budget_eur: int | None = None, board_enabled: bool = True,
                   currency: str = "USD", fast_leagues: list[str] | None = None,
                   college_program: str | None = None, college_mode: str = "classic",
                   nation_code: str | None = None, own_money_eur: int | None = None) -> None:
        """Start a career, at ``club_id``, as the coach of the NCAA program named
        ``college_program``, or as only the manager of the national team ``nation_code``. The
        sandbox: ``budget_eur`` is the club's budget to start with for fees and wages (the
        owner puts in the cash), and ``own_money_eur`` the manager's own savings to start with, for
        his coaches, who then come whatever his reputation. ``board_enabled`` False plays without a
        board."""
        with self.lock:
            self.starting = StartProgress.at(0)
            try:
                self.close()
                working = self.saves.new_career(slot, self.base_world, overwrite=True)
                self._open(slot, working)
                with self.engine.begin() as conn:
                    initialize_career(conn, get_world(), club_id, manager_name,
                                      board_enabled=board_enabled, fast_leagues=fast_leagues,
                                      college_program=college_program,
                                      college_mode=college_mode, nation_code=nation_code,
                                      progress=self._started)
                    set_currency(conn, get_world(), currency)
                    if budget_eur is not None and club_id is not None:
                        set_sandbox_budget(conn, read_meta(conn), club_id, budget_eur * 100)
                    if own_money_eur is not None:
                        give_manager(conn, get_world(), read_meta(conn), own_money_eur)
                        set_any_coach(conn, True)
                self._started(len(CAREER_STEPS))
                self.saves.save(slot)
            finally:
                self.starting = None

    def _started(self, index: int) -> None:
        self.starting = StartProgress.at(index)

    def load(self, slot: int, autosave: bool = False) -> None:
        with self.lock:
            self.close()
            working = self.saves.load(slot, autosave=autosave)
            self._open(slot, working)

    def delete(self, slot: int) -> None:
        """Delete the career in ``slot``; if it's the one being played, it's closed first."""
        with self.lock:
            if self.slot == slot:
                self.close()
            self.saves.delete(slot)

    def save(self) -> None:
        with self.lock:
            if self.slot is None:
                raise NoCareer("no career loaded")
            with self._writing:
                self.saves.save(self.slot)

    def autosave(self) -> None:
        """Save the career as it is now, or as it is a moment later, without waiting for it.

        Copying, checking and hashing a whole career takes most of a second, and what the player
        did is already committed to the working copy: his answer needn't wait for that. The copy
        is one read of the database, so what he does meanwhile neither waits nor gets half in.
        Actions that come while one is being made share the next. ``settle`` waits for it: every
        way out of the career (another one loaded or started, a deletion) does, and so does the
        server when it stops. An autosave that fails is logged, and raised by the next action."""
        with self.lock:
            if self.slot is None:
                return
            with self._saver_state:
                failed, self._failed = self._failed, None
                self._due = True
                if self._saver is None:
                    saver = threading.Thread(target=self._keep_saving, args=(self.slot,),
                                             name="autosave")
                    saver.start()  # it waits for this lock first
                    self._saver = saver
        if failed is not None:
            raise failed

    def _keep_saving(self, slot: int) -> None:
        """The autosave thread, until none is wanted. It never takes ``lock``, so whoever holds
        that can wait for it; the career can't change under it, as ``close`` waits first."""
        while True:
            with self._saver_state:
                if not self._due:
                    self._saver = None
                    return
                self._due = False
            failed: Exception | None = None
            try:
                with self._writing:
                    self.saves.autosave(slot)
            except Exception as exc:
                log.exception("the autosave of slot %d failed", slot)
                failed = exc
                note_error(self, "saving the career", exc)
            with self._saver_state:
                self._failed = failed

    def settle(self) -> None:
        """Wait until the last autosave asked for is on disk."""
        saver = self._saver
        if saver is not None:
            saver.join()

    def autosave_now(self) -> None:
        """An autosave that's on disk when this returns (sim to date's, between its steps)."""
        with self.lock:
            if self.slot is not None:
                with self._writing:
                    self.saves.autosave(self.slot)

    def close(self) -> None:
        self.settle()
        if self.watch is not None:
            self.watch.close()
            self.watch = None
        if self._engine is not None:
            self._engine.dispose()
        self._engine = None
        self._failed = None
        self.slot = None
        self.live_matches.clear()
        self.trial = None
        self.sim = None
        self.generation += 1

    @contextmanager
    def read(self) -> Iterator[Connection]:
        with self.engine.connect() as conn:
            yield conn

    @contextmanager
    def write(self) -> Iterator[Connection]:
        with self.lock:
            engine = self.engine
            try:
                with engine.begin() as conn:
                    yield conn
            except BaseException:
                forget_players(engine)  # it may hold what the rolled-back write saw
                forget_sheets(engine)
                forget_overalls(engine)
                raise


def default_session() -> CareerSession:
    return CareerSession(saves_dir(), default_base_world())


def default_base_world() -> Path:
    return data_dir() / "worlds" / "base-2026-27.sqlite"


LOCAL = Account(0, "local", is_owner=True, disabled=False)  # everyone, when accounts are off


class SessionRegistry:
    """Each account's open career. Without accounts (``accounts`` None) every request is the
    owner's. The world's definitions (``get_world``) are shared by everyone; careers aren't."""

    def __init__(self, saves: Path, base_world: Path, server: ServerDef,
                 accounts: AccountStore | None = None) -> None:
        self.saves_root = saves
        self.base_world = base_world
        self.server = server
        self.accounts = accounts
        self._sessions: dict[int, CareerSession] = {}
        self._used: dict[int, float] = {}
        self._lock = threading.Lock()

    @classmethod
    def single(cls, session: CareerSession, server: ServerDef | None = None) -> "SessionRegistry":
        """One career for everyone: the server without accounts, built around ``session``."""
        registry = cls(session.saves.root, session.base_world, server or load_server())
        registry._sessions[LOCAL.id] = session
        return registry

    def for_account(self, account: Account) -> CareerSession:
        now = time.monotonic()
        with self._lock:
            session = self._sessions.get(account.id)
            if session is None:
                keep = (self.server.owner_keep_backups if account.is_owner
                        else self.server.friend_keep_backups)
                session = CareerSession(saves_root(account, self.saves_root), self.base_world,
                                        keep_backups=keep)
                session.sim_workers = self.server.sim_workers
                self._sessions[account.id] = session
            self._used[account.id] = now
            self._rest_idle(now)
        return session

    def _rest_idle(self, now: float) -> None:
        """Let go of the database connections of careers nobody has used for a while. The
        career stays open: its next request simply opens a new connection."""
        idle = self.server.idle_close_minutes * 60
        for key, used in list(self._used.items()):
            session = self._sessions[key]
            if now - used > idle and not session.busy and session.active:
                session.engine.dispose()
                if session.watch is not None:
                    session.watch.rest()
                del self._used[key]

    def sessions(self) -> list[CareerSession]:
        with self._lock:
            return list(self._sessions.values())

    def settle(self) -> None:
        """Wait for the autosaves being made: the server is stopping."""
        for session in self.sessions():
            session.settle()

    @property
    def in_use(self) -> bool:
        return any(session.busy for session in self.sessions())


def auth_enabled() -> bool:
    return os.environ.get("FOOTSIM_AUTH", "").strip().lower() in ("1", "true", "yes", "on")


def default_registry() -> SessionRegistry:
    """The server as configured: with accounts when FOOTSIM_AUTH is set, else one player."""
    root, server = saves_dir(), load_server()
    if not auth_enabled():
        session = CareerSession(root, default_base_world(),
                                keep_backups=server.owner_keep_backups)
        session.sim_workers = server.sim_workers
        return SessionRegistry.single(session, server)
    return SessionRegistry(root, default_base_world(), server, AccountStore.in_saves(root))
