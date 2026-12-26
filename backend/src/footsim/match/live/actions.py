"""What players do in a watched match, for the viewer to draw (docs/plans/match-overhaul.md,
protocol 3).

The frames say where everyone is; these say who kicked, headed, tackled or dived, and when.
They're the engine's own log (match/engine/log.py) in a small form, so drawing them can never
change a match. Each is ``{t, k, p, x, y, ...}``: the match time, the kind, the player's engine
index (-1: nobody) and the place in pitch metres. Kinds and what else they carry:

  pass      to (-1: a clearance), kind (pass|through|cross|throw|clearance), lofted, restart (the
            restart it took, or None), headed (it's the header just before that sent it: one header,
            and no kick)
  receive   won (None from a teammate's pass, else intercepted|recovered)
  touch     a heavy first touch: the ball gets away from him, or out of a keeper's hands
  header    o (the man he beat to it, or None), won (attack|defence)
  claim     a keeper takes a cross
  clear     headed
  duel      o (the carrier), outcome (won|beaten|foul), slide, smother (a keeper, at his feet)
  foul      o (the man fouled), card (none|yellow|second_yellow|red), penalty
  shot      header, penalty, free_kick, outcome (goal|saved|off|blocked), aim ([y, z] where it
            crosses the goal line's plane), xg, and shootout for a penalty of one
  save      how (catch|tip|parry), z
  pen       scored, winner (-1: nobody yet): what a penalty in a shootout came to
  block     how: a shot or a cross (cleared|corner|throw|loose), or a pass (pass)
  goal      team, own_goal, penalty, assist (engine index or None)
  offside
  restart   kind, variant, team, shootout (whether it's a penalty of one): play has stopped, and
            this is how it will start again
  lunge     slide: he goes in and there's nobody there
  skill     a skill move
  call      he calls for the ball
  taken     kind, variant: he has just restarted play
  injury
  sub       a player has come on in this index
  period    period: it has just ended
"""

from collections.abc import Iterable
from typing import Any

from footsim.match.engine.log import EngineEvent

Action = dict[str, Any]


def viewer_actions(events: Iterable[EngineEvent], since: float = -1.0) -> list[Action]:
    """``events`` as the viewer draws them, leaving out those before match time ``since`` and
    the ones with nothing to see."""
    out: list[Action] = []
    for event in events:
        if event.t < since:
            continue
        found = _action(event)
        if found is None:
            continue
        kind, player, extra = found
        out.append({"t": event.t, "k": kind, "p": -1 if player is None else player,
                    "x": round(event.x, 1), "y": round(event.y, 1), **extra})
    return out


def _action(event: EngineEvent) -> tuple[str, int | None, Action] | None:
    d, who = event.data, event.player
    match event.kind:
        case "pass":
            return "pass", who, {"to": d["receiver"], "kind": d["kind"], "lofted": d["lofted"],
                                 "restart": d.get("restart"), "headed": bool(d.get("headed"))}
        case "pass_result":
            result = d["result"]
            return "receive", d.get("by"), {"won": None if result == "complete" else result}
        case "heavy_touch":
            return "touch", who, {}
        case "aerial" if d["won"] == "keeper":
            return "claim", who, {}
        case "aerial":
            return "header", who, {"o": d.get("rival"), "won": d["won"]}
        case "clearance":
            return "clear", who, {"headed": bool(d.get("headed"))}
        case "duel":
            return "duel", who, {"o": d["carrier"], "outcome": d["outcome"],
                                 "slide": bool(d["sliding"]),
                                 "smother": d["kind"] == "smother"}
        case "foul":
            return "foul", who, {"o": d["victim"], "card": d["card"], "penalty": d["penalty"]}
        case "shot":
            return "shot", who, {k: d[k] for k in ("header", "penalty", "free_kick", "outcome",
                                                   "aim", "xg")}
        case "pen_kick":
            return "shot", who, {"header": False, "penalty": True, "free_kick": False,
                                 "shootout": True, **{k: d[k] for k in ("outcome", "aim", "xg")}}
        case "pen_save":
            return "save", who, {"how": d["how"], "z": d["z"]}
        case "pen_over":
            return "pen", who, {"scored": d["outcome"] == "goal", "winner": d["winner"]}
        case "save":
            return "save", who, {"how": d["how"], "z": d["z"]}
        case "block" | "cross_block":
            return "block", who, {"how": d["how"]}
        case "pass_block":
            return "block", who, {"how": "pass"}
        case "goal":
            return "goal", who, {"team": event.team, "own_goal": d["own_goal"],
                                 "penalty": d["penalty"], "assist": d["assist"]}
        case "lunge":
            return "lunge", who, {"slide": d["sliding"]}
        case "offside" | "injury" | "sub" | "skill" | "call":
            return event.kind, who, {}
        case "restart":
            return "restart", None, {"kind": d["kind"], "variant": d["variant"],
                                     "team": event.team, "shootout": bool(d.get("shootout"))}
        case "restart_taken":
            return "taken", who, {"kind": d["kind"], "variant": d["variant"]}
        case "period":
            return "period", None, {"period": d["period"]}
    return None  # carries, instructions and the rest: nothing to draw
