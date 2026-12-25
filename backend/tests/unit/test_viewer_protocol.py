"""What a watched match sends its viewer to draw: the players' actions and both sides' kits."""

from typing import Any

import pytest

from footsim.core.rng import derive_rng
from footsim.defs.kits import EVEN_PATTERNS, HEX, PATTERNS
from footsim.match.engine.engine import MatchEngine
from footsim.match.engine.log import EngineEvent
from footsim.match.live.actions import viewer_actions
from footsim.match.live.kits import apart, match_kits
from footsim.match.live.session import LiveSession
from footsim.match.synthetic import synthetic_sheet
from footsim.world.context import World, get_world

KINDS = {"pass", "receive", "touch", "header", "claim", "clear", "duel", "foul", "shot", "save",
         "block", "goal", "offside", "restart", "taken", "injury", "sub", "period"}


@pytest.fixture(scope="module")
def world() -> World:
    return get_world()


@pytest.fixture(scope="module")
def played(world: World) -> MatchEngine:
    home = synthetic_sheet(world.defs, world.picker, 1, 74)
    away = synthetic_sheet(world.defs, world.picker, 2, 74, formation="4-4-2")
    engine = MatchEngine(world.defs, home, away, derive_rng(3, "actions"), record=False)
    engine.run(max_ticks=30000)
    return engine


def test_every_action_names_who_did_it_and_where(played: MatchEngine) -> None:
    actions = viewer_actions(played.log)
    assert {a["k"] for a in actions} <= KINDS
    assert {"pass", "receive", "duel", "shot", "restart", "taken", "header"} <= {
        a["k"] for a in actions}
    for a in actions:
        assert -3 <= a["x"] <= 108 and -3 <= a["y"] <= 71
        assert -1 <= a["p"] <= 21
        if a["k"] in ("pass", "shot", "duel", "save", "header", "taken", "receive"):
            assert a["p"] >= 0
    assert [a["t"] for a in actions] == sorted(a["t"] for a in actions)


def test_a_shot_says_where_it_is_going(played: MatchEngine) -> None:
    shots = [a for a in viewer_actions(played.log) if a["k"] == "shot"]
    assert shots
    for shot in shots:
        y, z = shot["aim"]
        on_target = shot["outcome"] in ("goal", "saved")
        assert 0 <= z <= 5 and (abs(y - 34) <= 3.7 or not on_target)


def test_actions_before_a_time_are_left_out(played: MatchEngine) -> None:
    late = viewer_actions(played.log, since=1500.0)
    assert late and all(a["t"] >= 1500.0 for a in late)
    assert len(late) < len(viewer_actions(played.log))


def test_a_watched_match_sends_each_action_once(world: World) -> None:
    home = synthetic_sheet(world.defs, world.picker, 1, 74)
    away = synthetic_sheet(world.defs, world.picker, 2, 74)
    engine = MatchEngine(world.defs, home, away, derive_rng(4, "actions"), record=False)
    session = LiveSession(engine, world, world.defs.presentation, user_team=0)
    init = session.init_message(("Grimsby Town", "Liverpool"), 0.0)
    assert init["protocol"] == 3 and len(init["kits"]) == 2
    assert 0 < init["venue"]["size"] <= 1
    sent = list(init["actions"])
    assert session.apply({"type": "resume"}, 0.0) is None
    now = 0.0
    while now < 20.0:
        sent += session.update_message(session.pump(now), now).get("actions", [])
        now += 0.05
    assert len(sent) > 50
    assert sent == viewer_actions([e for e in engine.log if e.t <= session.sent_to])


def test_a_substitution_during_a_highlight_still_reaches_the_viewer(world: World) -> None:
    """The engine has run on, and the picture may jump past the change: the line-up still says
    who's on by the time it's shown."""
    home = synthetic_sheet(world.defs, world.picker, 1, 74)
    away = synthetic_sheet(world.defs, world.picker, 2, 74)
    engine = MatchEngine(world.defs, home, away, derive_rng(5, "actions"), record=False)
    session = LiveSession(engine, world, world.defs.presentation, user_team=0)
    session.init_message(("Grimsby Town", "Liverpool"), 0.0)
    session.apply({"type": "mode", "value": "highlights"}, 0.0)
    session.apply({"type": "resume"}, 0.0)
    now = 0.0
    while session.clip is None:
        session.update_message(session.pump(now), now)
        now += 0.05
    off, on = engine.players[8].player_id, engine.bench[0][0].player_id
    assert session.apply({"type": "sub", "out": off, "in": on}, now) is None
    assert [w["in"] for w in session.state(now)["pending_subs"][0]] == [on]
    on_screen: set[int] = set()
    while on not in on_screen:
        message = session.update_message(session.pump(now), now)
        on_screen = {p["player_id"] for p in message.get("lineup", [])}
        now += 0.05
        assert now < 60
    assert off not in on_screen and message["pending_subs"][0] == []


def test_whatever_a_man_does_with_a_header_he_does_with_his_head(played: MatchEngine) -> None:
    """It goes clear, to a team-mate or at goal in the same moment, and none of those is drawn
    as a kick after the header."""
    headers = [k for k, e in enumerate(played.log) if e.kind == "aerial"
               and e.data["won"] != "keeper"]
    assert headers
    seen = 0
    for k in headers:
        header, after = played.log[k], played.log[k + 1:k + 6]
        for action in viewer_actions([e for e in after if e.t == header.t]):
            if action["p"] == header.player and action["k"] in ("clear", "pass", "shot"):
                assert action["header" if action["k"] == "shot" else "headed"]
                seen += 1
    assert seen


def test_a_pass_says_whether_it_was_headed() -> None:
    sent = {"kind": "pass", "lofted": False, "receiver": 7, "restart": None}
    log = [EngineEvent(9.0, "aerial", 0, 5, 40.0, 30.0, {"won": "defence", "rival": None}),
           EngineEvent(9.0, "pass", 0, 5, 40.0, 30.0, {**sent, "headed": True}),
           EngineEvent(10.0, "pass", 0, 7, 50.0, 30.0, sent)]
    assert [(a["k"], a.get("headed")) for a in viewer_actions(log)] == [
        ("header", None), ("pass", True), ("pass", False)]


def _shades(kit: dict[str, Any]) -> tuple[str, ...]:
    return (kit["shirt"], kit["second"]) if kit["pattern"] in EVEN_PATTERNS else (kit["shirt"],)


def test_every_listed_kit_can_be_drawn(world: World) -> None:
    rules = world.defs.kits
    for club in rules.clubs:
        for kit in match_kits(rules, club, "Somebody Else"):
            assert kit["pattern"] in PATTERNS
            for color in (*(kit[k] for k in ("shirt", "second", "shorts", "socks", "number")),
                          *kit["keeper"].values()):
                assert HEX.match(color)
            assert apart((kit["number"],), _shades(kit)) > 30, club  # the number can be read


def test_the_visitors_change_when_the_shirts_would_clash(world: World) -> None:
    rules = world.defs.kits
    clubs = [*rules.clubs, "An Unlisted Club", "Another Unlisted Club"]
    for n, home in enumerate(clubs):
        for step in (1, 7, 40, 173, 331):
            away = clubs[(n + step) % len(clubs)]
            a, b = match_kits(rules, home, away)
            assert apart(_shades(a), _shades(b)) >= rules.clash, (home, away)
            for part in ("shorts", "socks"):
                assert apart((a[part],), (b[part],)) >= rules.below, (home, away, part)
            for keeper in (a["keeper"]["shirt"], b["keeper"]["shirt"]):
                assert apart((keeper,), (*_shades(a), *_shades(b))) > 20, (home, away)


def test_the_home_side_never_changes(world: World) -> None:
    rules = world.defs.kits
    assert match_kits(rules, "Grimsby Town", "Newcastle")[0] == match_kits(
        rules, "Grimsby Town", "Liverpool")[0] | {
            "keeper": match_kits(rules, "Grimsby Town", "Newcastle")[0]["keeper"]}


def test_a_club_not_listed_always_wears_the_same(world: World) -> None:
    rules = world.defs.kits
    again = match_kits(rules, "Nowhere Rovers", "Liverpool")
    assert match_kits(rules, "Nowhere Rovers", "Liverpool") == again
    assert match_kits(rules, "Elsewhere Athletic", "Liverpool")[0] != again[0]


def test_colours_that_look_alike_count_as_a_clash(world: World) -> None:
    """25 Dec: matches were played in blue against navy, and white against yellow."""
    rules = world.defs.kits
    for a, b in (("blue", "navy"), ("black", "royal"), ("claret", "navy"), ("white", "yellow"),
                 ("green", "teal"), ("claret", "black")):
        assert apart((rules.colors[a],), (rules.colors[b],)) < rules.clash, (a, b)
    for a, b in (("red", "white"), ("red", "blue"), ("sky", "claret"), ("black", "amber")):
        assert apart((rules.colors[a],), (rules.colors[b],)) >= rules.clash, (a, b)
