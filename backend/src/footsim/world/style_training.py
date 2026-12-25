"""Training a player to play a style (data/config/rules/development.yaml, style_training).

The user picks one of his players and a way of playing (match/styles.yaml). On the 1st of each
month points move into the ratings that style asks of his position, and out of ones it doesn't, so
he's a different player and not a better one: every point costs one elsewhere, and his overall
stays about the same. Some of what he gains as he develops goes there too (``focus``). It's quicker
for the young, and with a side that has been taught the style (managing/coaches.py). What he was
born with, his pace above all, hardly moves.

How well he suits a style is in points better than usual at what it asks, for a player as good as he
is: the same measure as the Tactics page's, and what makes him sure of his job in a match
(match/styles.py). He's done at the goal, or when he has gone as far as he can.

It's kept as one JSON value in game_meta (``style_training``), made with the first player, so a save
from before needs no migration. What a player has gained stays there when he stops: no rating of his
rises further by starting again.
"""

from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, field
from datetime import date

import numpy as np
import numpy.typing as npt
from sqlalchemy import Connection, text

from footsim.core.rng import derive_rng
from footsim.defs.positions import PositionGroup
from footsim.defs.styles import StyleDef
from footsim.domain.attributes import ATTR_INDEX, ATTRIBUTES, AttrGroup, attributes_in
from footsim.match.synthetic import usual_rating
from footsim.people.development import _group_weights
from footsim.world.context import World
from footsim.world.managing import coaches
from footsim.world.meta import CareerMeta, bump_players_epoch, read_key, write_key
from footsim.world.squads import display_name
from footsim.world.training import TrainingRefused, trains

KEY = "style_training"
LONGEST = 120  # months: an estimate stops there
FloatArray = npt.NDArray[np.float64]


@dataclass
class Learner:
    style: str | None = None  # what he's learning now
    since: str | None = None
    start: float = 0.0  # how well he suited it then
    owed: float = 0.0  # overall gained that he has yet to lose elsewhere
    # Points gained (or lost: below 0) by it, over his career.
    gained: dict[str, int] = field(default_factory=dict)
    picked: bool = False  # by the user's coaches (world/style_coaching.py), not by him
    declined: bool = False  # he stopped him, or chose what he learned: his coaches leave him be

    def stop(self) -> None:
        self.style = self.since = None
        self.picked = False


@dataclass(frozen=True)
class Man:
    """A player as this training sees him."""

    id: int
    name: str
    age: float
    group: PositionGroup
    attrs: FloatArray
    overall: float


@dataclass(frozen=True)
class Outlook:
    """What learning a style would do for him."""

    fit: float  # how well he suits it now, in points
    goal: float  # where it ends
    months: int | None  # about how long that takes; None if he's there, or not in ten years


def load(conn: Connection) -> dict[int, Learner]:
    raw = read_key(conn, KEY, None) or {}
    return {int(pid): Learner(**value) for pid, value in raw.items()}


def save(conn: Connection, learners: Mapping[int, Learner]) -> None:
    write_key(conn, KEY, {str(pid): asdict(m) for pid, m in sorted(learners.items())})


def places(conn: Connection, world: World) -> int:
    """How many can learn a style at once."""
    rules = world.defs.development.style_training
    return rules.at_once + rules.per_coach * len(coaches.load(conn).hired)


def asks(style: StyleDef, group: PositionGroup) -> dict[str, float]:
    """The ratings ``style`` asks of men in this position, in shares that add up to 1."""
    found: dict[str, float] = {}
    for need in style.needs:
        if group in need.who:
            for name, share in need.ratings.items():
                found[name] = found.get(name, 0.0) + need.share * share
    total = sum(found.values())
    return {name: share / total for name, share in found.items()}


def men(conn: Connection, world: World, ids: Sequence[int], day: date) -> dict[int, Man]:
    if not ids:
        return {}
    marks = ", ".join(str(int(pid)) for pid in ids)
    columns = ", ".join(f"a.{name}" for name in ATTRIBUTES)
    found = {}
    for r in conn.execute(text(
            f"SELECT p.id, p.first_name, p.last_name, p.known_as, p.birth_date, {columns}, "
            f"(SELECT position FROM player_position pp WHERE pp.player_id = p.id "
            f" ORDER BY familiarity DESC LIMIT 1) AS position "
            f"FROM person p JOIN player_attr a ON a.player_id = p.id WHERE p.id IN ({marks})")):
        attrs = np.array([getattr(r, name) for name in ATTRIBUTES], dtype=float)
        group = world.defs.positions[r.position or "CM"].group
        found[int(r.id)] = Man(
            int(r.id), display_name(r.first_name, r.last_name, r.known_as),
            (day - date.fromisoformat(r.birth_date)).days / 365.25, group, attrs,
            float(world.model.group_overalls(attrs[None, :])[group][0]))
    return found


def suits(man: Man, asked: Mapping[str, float]) -> float:
    """Points better than usual at what's asked, for a player of his position as good as he is."""
    return sum(share * (float(man.attrs[ATTR_INDEX[name]])
                        - usual_rating(man.group, name, man.overall))
               for name, share in asked.items())


def _worth(world: World, group: PositionGroup, asked: Mapping[str, float]
           ) -> tuple[FloatArray, npt.NDArray[np.bool_]]:
    """What a point of each rating is worth to his overall, and which ones he can lose by learning:
    not what's asked, nor what he was born with, nor (for an outfield player) a goalkeeper's."""
    keep = {*asked, *world.defs.development.style_training.natural}
    if group is not PositionGroup.GK:
        keep |= set(attributes_in(AttrGroup.GOALKEEPING))
    return (_group_weights(world.model, group),
            np.array([name not in keep for name in ATTRIBUTES]))


def _spare(world: World, man: Man, can_lose: npt.NDArray[np.bool_], gained: Mapping[str, int]
           ) -> npt.NDArray[np.int64]:
    """Points each rating can still lose."""
    most = world.defs.development.style_training.loses_most
    return np.array([max(0, min(most + gained.get(name, 0), int(man.attrs[k]) - 1))
                     if can_lose[k] else 0 for k, name in enumerate(ATTRIBUTES)])


def _room(world: World, man: Man, asked: Mapping[str, float], gained: Mapping[str, int]
          ) -> dict[str, int]:
    """Points each rating asked for can still gain."""
    rules = world.defs.development.style_training
    return {name: max(0, min(
        (rules.natural_most if name in rules.natural else rules.most) - gained.get(name, 0),
        rules.best - int(man.attrs[ATTR_INDEX[name]]))) for name in asked}


def pace(world: World, age: float, known: float) -> float:
    """Points a month that are worked on, by his age and how well his side knows the style."""
    rules = world.defs.development.style_training
    factor = next((f for limit, f in rules.age_factor if age <= limit), rules.age_factor[-1][1])
    return rules.points_per_month * factor * (1 + rules.coached * known)


def outlook(world: World, man: Man, style: StyleDef, mine: Learner, known: float) -> Outlook:
    """Where learning ``style`` would take him, and about how long it would be."""
    rules = world.defs.development.style_training
    asked = asks(style, man.group)
    fit = suits(man, asked)
    room = {name: float(n) for name, n in _room(world, man, asked, mine.gained).items()}
    # He goes no further than what he has left to lose for it.
    worth, can_lose = _worth(world, man.group, asked)
    left = float(worth @ _spare(world, man, can_lose, mine.gained)) - mine.owed
    cost = sum(float(worth[ATTR_INDEX[name]]) * n for name, n in room.items())
    afford = 1.0 if cost <= left else max(0.0, left) / cost
    goal = min(max(fit, rules.goal),
               fit + afford * sum(asked[name] * n for name, n in room.items()))
    now, months = fit, 0
    while now < goal - 0.05 and months < LONGEST:
        months += 1
        open_ = [name for name in asked if room[name] > 0]
        total = sum(asked[name] for name in open_)
        speed = pace(world, man.age + months / 12, known)
        for name in open_:
            rate = rules.natural_rate if name in rules.natural else 1.0
            step = min(room[name], speed * asked[name] / total * rate)
            room[name] -= step
            now += asked[name] * step
    return Outlook(fit, goal, None if months == 0 or months == LONGEST else months)


def set_style(conn: Connection, world: World, meta: CareerMeta, player_id: int,
              style: str | None, day: date) -> None:
    """Have one of the user's players learn ``style`` (None: stop)."""
    if not trains(conn, meta, player_id):
        raise TrainingRefused("Only your own players train with you.")
    learners = load(conn)
    mine = learners.get(player_id, Learner())
    if style is None:
        mine.stop()
        mine.declined = True
    else:
        if style not in world.defs.styles:
            raise TrainingRefused(f"Unknown style {style}.")
        man, wanted = men(conn, world, [player_id], day)[player_id], world.defs.styles[style]
        if not asks(wanted, man.group):
            raise TrainingRefused(f"{wanted.name} asks nothing special of his position.")
        view = outlook(world, man, wanted, mine, 0.0)
        if view.goal - view.fit < 0.05:
            raise TrainingRefused("He suits it as well as training can make him.")
        others = [pid for pid, m in learners.items()
                  if m.style is not None and pid != player_id and trains(conn, meta, pid)]
        room = places(conn, world)
        theirs = sorted((pid for pid in others if learners[pid].picked),
                        key=lambda pid: (learners[pid].since or "", pid))
        if len(others) - len(theirs) >= room:
            raise TrainingRefused(f"{len(others) - len(theirs)} players are learning a style "
                                  "already, and that's all you have room for. Hire a coach, or "
                                  "stop one of them.")
        for pid in theirs[len(theirs) - max(0, len(others) + 1 - room):]:
            learners[pid].stop()  # the last ones his coaches chose make way
        mine.style, mine.since, mine.start = style, day.isoformat(), view.fit
        mine.picked = mine.declined = False
    learners[player_id] = mine
    save(conn, learners)


def stop_gone(conn: Connection, meta: CareerMeta) -> None:
    """The user has changed clubs: whoever no longer trains with him stops. His national squad
    goes on."""
    learners = load(conn)
    for pid, mine in learners.items():
        if mine.style is not None and not trains(conn, meta, pid):
            mine.stop()
    if learners:
        save(conn, learners)


def working(conn: Connection, world: World, meta: CareerMeta, learners: Mapping[int, Learner]
            ) -> list[int]:
    """Who gets the coaches' time: those who train with the user, as many as he has room for, his
    own choices before his coaches', and the first to start first. The others wait (he has let a
    coach go since)."""
    found = [pid for pid, m in learners.items() if m.style is not None and trains(conn, meta, pid)]
    return sorted(found, key=lambda pid: (
        learners[pid].picked, learners[pid].since or "", pid))[:places(conn, world)]


def focus(conn: Connection, world: World, meta: CareerMeta, day: date, ids: list[int],
          groups: list[PositionGroup], coached: FloatArray | None) -> FloatArray | None:
    """What development.py is to favour, with those learning a style in it (players, attributes):
    some of what they gain in particular ratings goes to what it asks, whatever their coaches train,
    but not to what a man is born with. Nobody who starts today has begun."""
    learners = load(conn)
    learning = {pid: learners[pid].style for pid in working(conn, world, meta, learners)
                if learners[pid].since != day.isoformat()}
    if not learning:
        return coached
    found = np.zeros((len(ids), len(ATTRIBUTES))) if coached is None else coached.copy()
    rules = world.defs.development.style_training
    for i, (pid, group) in enumerate(zip(ids, groups, strict=True)):
        style = learning.get(pid)
        if style is not None:
            asked = {name: part for name, part in asks(world.defs.styles[style], group).items()
                     if name not in rules.natural}
            found[i] = 0.0
            for name, part in asked.items():
                found[i, ATTR_INDEX[name]] = rules.focus * part / sum(asked.values())
    return found


def train_styles(conn: Connection, world: World, meta: CareerMeta, day: date) -> list[str]:
    """A month of it. Returns news, in one message: what changed for each, and who has finished."""
    learners = load(conn)
    learning = [pid for pid, m in learners.items() if m.style is not None]
    if not learning:
        return []
    rng = derive_rng(meta.seed, "style-training", day.isoformat())
    staff = coaches.load(conn)
    known = staff.known if staff.team == coaches.side_of(meta) else {}
    at_work = working(conn, world, meta, learners)
    found, news, updates = men(conn, world, learning, day), [], []
    for pid in sorted(learning):
        mine, man = learners[pid], found.get(pid)
        assert mine.style is not None
        style = world.defs.styles[mine.style]
        if man is None or not trains(conn, meta, pid):  # sold, retired, out of the national squad
            mine.stop()
            if man is not None:
                news.append(f"{man.name} no longer trains with you, so he has stopped learning "
                            f"{style.name}")
            continue
        if pid not in at_work:
            news.append(f"{man.name} is waiting to learn {style.name}: you have more players "
                        "learning a style than room for them")
            continue
        if mine.since == day.isoformat():  # he starts today: no month's work yet
            continue
        moved = _month(world, man, style, mine, known.get(style.key, 0.0), rng)
        if moved:
            updates.append({"pid": pid, **{name: int(man.attrs[k])
                                           for k, name in enumerate(ATTRIBUTES)}})
        view = outlook(world, man, style, mine, 0.0)
        if view.goal - view.fit < 0.05:
            news.append(f"{man.name} has learned to play {style.name}"
                        if view.fit >= world.defs.development.style_training.goal - 0.05 else
                        f"{man.name} has gone as far as he can in learning {style.name}")
            mine.declined = not mine.picked  # his coaches don't undo what he chose
            mine.stop()
        elif moved:
            news.append(f"{man.name} is learning {style.name} ({_told(moved)})")
    if updates:
        assignments = ", ".join(f"{name} = :{name}" for name in ATTRIBUTES)
        conn.execute(text(f"UPDATE player_attr SET {assignments} WHERE player_id = :pid"), updates)
        bump_players_epoch(conn)
    save(conn, learners)
    return [f"Style training. {'; '.join(news)}."] if news else []


def _month(world: World, man: Man, style: StyleDef, mine: Learner, known: float,
           rng: np.random.Generator) -> dict[str, int]:
    """Move his ratings (``man.attrs``, in place) a month on. Returns what moved."""
    rules = world.defs.development.style_training
    asked = asks(style, man.group)
    worth, can_lose = _worth(world, man.group, asked)
    usual = float(worth[worth > 0].mean())
    moved: dict[str, int] = {}

    def move(k: int, by: int) -> None:
        name = ATTRIBUTES[k]
        man.attrs[k] += by
        mine.owed += by * float(worth[k])
        mine.gained[name] = mine.gained.get(name, 0) + by
        moved[name] = moved.get(name, 0) + by

    for _ in range(int(rng.poisson(pace(world, man.age, known)))):
        room = _room(world, man, asked, mine.gained)
        left = [name for name in asked if room[name] > 0]
        spare = _spare(world, man, can_lose, mine.gained)
        if not left or suits(man, asked) >= rules.goal or worth @ spare <= mine.owed:
            break
        shares = np.array([asked[name] for name in left])
        name = left[int(rng.choice(len(left), p=shares / shares.sum()))]
        if name in rules.natural and rng.random() >= rules.natural_rate:
            continue
        move(ATTR_INDEX[name], 1)
        # A point elsewhere for it, one worth about as much to his overall; and more while that
        # would still rise.
        first = True
        while spare.any() and (first or mine.owed > usual):
            near = np.where(spare > 0, np.exp(-2 * np.abs(worth - mine.owed) / usual), 0.0)
            near = near if near.sum() > 1e-12 else (spare > 0) * (worth + 1e-6)
            k = int(rng.choice(len(ATTRIBUTES), p=near / near.sum()))
            move(k, -1)
            spare[k] -= 1
            first = False
    return {name: n for name, n in moved.items() if n}


def _told(moved: Mapping[str, int]) -> str:
    """What moved, ups first: "stamina +2, crossing -1"."""
    return ", ".join(f"{name.replace('_', ' ')} {n:+d}"
                     for name, n in sorted(moved.items(), key=lambda m: (-m[1], m[0])))
