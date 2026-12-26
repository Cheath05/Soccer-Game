"""FastAPI application: the /api routes plus, when built, the frontend itself.

Presentation layer only: no simulation logic lives here.
"""

import os
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from starlette.staticfiles import PathLike
from starlette.types import Scope

from footsim import __version__
from footsim.api import auth, problems
from footsim.api.changelog import router as changelog_router
from footsim.api.college import router as college_router
from footsim.api.draft import router as draft_router
from footsim.api.europe import router as europe_router
from footsim.api.find_players import router as find_players_router
from footsim.api.hall_of_fame import router as hall_of_fame_router
from footsim.api.international import router as international_router
from footsim.api.live import router as live_router
from footsim.api.manager import router as manager_router
from footsim.api.market_overview import router as market_overview_router
from footsim.api.mls import router as mls_router
from footsim.api.play import router as play_router
from footsim.api.program import router as program_router
from footsim.api.recruiting import router as recruiting_router
from footsim.api.results import router as results_router
from footsim.api.routes import router
from footsim.api.sandbox import router as sandbox_router
from footsim.api.session import CareerSession, NoCareer, SessionRegistry, default_registry
from footsim.api.sim import router as sim_router
from footsim.api.simulation import router as simulation_router
from footsim.api.training import learners_router
from footsim.api.training import router as training_router
from footsim.api.transfers import router as transfers_router
from footsim.api.unchanged import SameAnswers
from footsim.core.build_info import build_info
from footsim.core.paths import REPO_ROOT
from footsim.persistence.database import SchemaMismatch

FRONTEND_DIST = REPO_ROOT / "frontend" / "dist"


class BuiltFiles(StaticFiles):
    """The built pages' files. Each has its contents' hash in its name, so a browser that has one
    never needs to ask for it again."""

    def file_response(self, full_path: PathLike, stat_result: os.stat_result, scope: Scope,
                      status_code: int = 200) -> Response:
        response = super().file_response(full_path, stat_result, scope, status_code)
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return response


def create_app(session: CareerSession | None = None, frontend: Path | None = FRONTEND_DIST,
               registry: SessionRegistry | None = None) -> FastAPI:
    """The app. ``session`` (tests): one career for everyone, without accounts. ``registry``:
    the careers as given. Neither: as configured (``default_registry``, FOOTSIM_AUTH)."""
    build_info()  # read git now, so the build reported is the code this process loaded
    if registry is None:
        registry = SessionRegistry.single(session) if session else default_registry()
    careers = registry

    @asynccontextmanager
    async def _until_saved(_app: FastAPI) -> AsyncIterator[None]:
        yield
        await run_in_threadpool(careers.settle)  # an autosave being made is finished first

    app = FastAPI(title="footsim", version=__version__, lifespan=_until_saved)
    app.state.registry = registry
    app.state.login_throttle = auth.Throttle()
    app.add_middleware(SameAnswers)  # inside _signed_in, which says whose career it is

    @app.middleware("http")
    async def _signed_in(request: Request,
                         call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        """Every /api request but health and signing in is someone's: who, is kept for the
        routes (``auth.session_for``); nobody signed in gets 401."""
        path = request.url.path
        if path.startswith("/api/") and not auth.is_open(path):
            account = await auth.signed_in(request)
            if account is None:
                return JSONResponse(status_code=401, content={"detail": "sign in first"})
            request.state.account = account
        return await call_next(request)

    @app.exception_handler(NoCareer)
    def _no_career(_request: Request, exc: NoCareer) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(SchemaMismatch)
    def _schema(_request: Request, exc: SchemaMismatch) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(Exception)
    def _unexpected(request: Request, exc: Exception) -> JSONResponse:
        """Nobody foresaw this one: it's kept for the player to send on (api/problems.py). It
        still goes to the server's log."""
        problems.note_request(request, exc)
        return JSONResponse(status_code=500, content={"detail": problems.SORRY})

    app.include_router(auth.router)
    app.include_router(router)
    app.include_router(live_router)
    app.include_router(play_router)
    app.include_router(sim_router)
    app.include_router(transfers_router)
    app.include_router(training_router)
    app.include_router(learners_router)
    app.include_router(market_overview_router)
    app.include_router(find_players_router)
    app.include_router(sandbox_router)
    app.include_router(changelog_router)
    app.include_router(europe_router)
    app.include_router(results_router)
    app.include_router(international_router)
    app.include_router(college_router)
    app.include_router(recruiting_router)
    app.include_router(program_router)
    app.include_router(hall_of_fame_router)
    app.include_router(mls_router)
    app.include_router(draft_router)
    app.include_router(simulation_router)
    app.include_router(manager_router)
    app.include_router(problems.router)

    if frontend is not None and (frontend / "index.html").exists():
        app.mount("/assets", BuiltFiles(directory=frontend / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str) -> FileResponse:
            candidate = (frontend / path).resolve()
            if path and candidate.is_file() and frontend.resolve() in candidate.parents:
                return FileResponse(candidate)
            # It names the build's files, so it's always asked for again: never an old build's.
            return FileResponse(frontend / "index.html", headers={"Cache-Control": "no-cache"})

    return app


_app: FastAPI | None = None


def __getattr__(name: str) -> FastAPI:
    """``footsim.api.app:app`` (uvicorn, the justfile, deploy): the configured app, built the
    first time it is asked for. Importing this module builds nothing, so the phone
    (footsim.phone.main) can make its own with ``create_app``."""
    global _app
    if name != "app":
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    if _app is None:
        _app = create_app()
    return _app
