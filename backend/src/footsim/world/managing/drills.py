"""How well the manager's side knows each way of playing (world/managing/coaches.py keeps it). On
its own here because every team sheet asks."""

from typing import Any

from sqlalchemy import Connection

from footsim.world.meta import read_key

KEY = "coaches"  # game_meta


def drills_of(conn: Connection, club_id: int) -> dict[str, float]:
    """How well ``club_id`` knows each style (0-1): the manager's own side only."""
    raw: dict[str, Any] | None = read_key(conn, KEY, None)
    if raw is None or raw.get("team") != club_id:
        return {}
    return {str(style): float(known) for style, known in raw["known"].items()}
