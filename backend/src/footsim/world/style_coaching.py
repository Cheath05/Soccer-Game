"""The user's coaches choose who learns to play a style (the user's request of 25 Dec).

A setting: a style, or whatever his side plays (his instructions, or the style nearest to them).
With it on, the free places in style training (world/style_training.py) go to the club's players it
does most for: those who'd come to suit the style much better, soon, his best players first. That's
at once when he turns it on, and on the 1st of each month as others finish. If he goes over to
another style, the players they picked change with him, that month.

Whoever the user picks himself is his affair: his coaches never stop or change him, and with no
place free he takes one of theirs (style_training.set_style). Nor do they pick again somebody he
has stopped, or who has finished what he chose for him, until he changes the setting. They pick
nobody whose contract ends before he'd be done. It covers his club, not his national squad. It's
kept as a game_meta value (``style_coaching``), so older saves need no migration.
"""

import json
from datetime import date

from sqlalchemy import Connection, text

from footsim.defs.positions import PositionGroup
from footsim.defs.styles import StyleDef
from footsim.match.styles import nearest
from footsim.world import style_training as st
from footsim.world.context import World
from footsim.world.managing import coaches
from footsim.world.meta import CareerMeta, read_key, write_key
from footsim.world.training import TrainingRefused, trains

KEY = "style_coaching"
PLAYED = "played"  # the style his side plays


def setting(conn: Connection) -> str | None:
    """A style's key, PLAYED, or None: the user picks who trains."""
    value = read_key(conn, KEY, None)
    return str(value) if value is not None else None


def played(conn: Connection, world: World, meta: CareerMeta) -> StyleDef | None:
    """The style the user's side plays, or is near enough to for it to count in a match; None if
    there's none, or it's as near to one that asks nothing."""
    row = conn.execute(text("SELECT instructions FROM tactic WHERE club_id = :c"),
                       {"c": meta.user_club_id}).first()
    styles, close = nearest(world.defs, json.loads(row.instructions) if row is not None else {})
    return styles[0] if close and all(style.needs for style in styles) else None


def wanted(conn: Connection, world: World, meta: CareerMeta) -> StyleDef | None:
    """The style his coaches are to teach now, if any."""
    choice = setting(conn)
    if choice is None or meta.user_club_id is None:
        return None
    return played(conn, world, meta) if choice == PLAYED else world.defs.styles.get(choice)


def choose(conn: Connection, world: World, meta: CareerMeta, choice: str | None, day: date
           ) -> None:
    """Change the setting. On, his coaches fill the free places at once; off, whoever is learning
    carries on."""
    if choice not in (None, PLAYED) and not (
            choice in world.defs.styles and world.defs.styles[choice].needs):
        raise TrainingRefused(f"Nobody can be trained in {choice}.")
    write_key(conn, KEY, choice)
    learners = st.load(conn)
    for mine in learners.values():
        mine.declined = False
    st.save(conn, learners)
    pick(conn, world, meta, day)


def pick(conn: Connection, world: World, meta: CareerMeta, day: date) -> list[str]:
    """His coaches fill the free places, if he has asked them to. Returns news."""
    if setting(conn) is None or meta.user_club_id is None:
        return []
    style = wanted(conn, world, meta)
    learners = st.load(conn)
    for mine in learners.values():
        if mine.picked and (style is None or mine.style != style.key):  # he plays another way now
            mine.stop()
    if style is None:
        st.save(conn, learners)
        return []
    learning = [pid for pid, m in learners.items()
                if m.style is not None and trains(conn, meta, pid)]
    free = st.places(conn, world) - len(learning)
    chosen = _best(conn, world, meta, style, learners, day)[:max(free, 0)]
    for man, fit in chosen:
        mine = learners.setdefault(man.id, st.Learner())
        mine.style, mine.since, mine.start, mine.picked = style.key, day.isoformat(), fit, True
    st.save(conn, learners)
    if not chosen:
        return []
    names = [man.name for man, _ in chosen]
    listed = f"{', '.join(names[:-1])} and {names[-1]}" if len(names) > 1 else names[0]
    return [f"Style training. Your coaches have started {listed} on {style.name}."]


def _best(conn: Connection, world: World, meta: CareerMeta, style: StyleDef,
          learners: dict[int, st.Learner], day: date) -> list[tuple[st.Man, float]]:
    """The players it would do most for, best first, each with how well he suits it now."""
    rules = world.defs.development.style_training.picks
    ends = {int(r.person_id): date.fromisoformat(r.end_date) for r in conn.execute(text(
        "SELECT person_id, end_date FROM contract WHERE club_id = :c AND is_active = 1 "
        "AND kind != 'loan' AND person_id NOT IN (SELECT person_id FROM contract "
        "WHERE is_active = 1 AND kind = 'loan')"), {"c": meta.user_club_id})}  # not out on loan
    squad = sorted((m for m in st.men(conn, world, sorted(ends), day).values()
                    if m.group is not PositionGroup.GK), key=lambda m: (-m.overall, m.id))
    staff = coaches.load(conn)
    known = staff.known.get(style.key, 0.0) if staff.team == coaches.side_of(meta) else 0.0
    found = []
    for rank, man in enumerate(squad):
        mine = learners.get(man.id, st.Learner())
        if mine.style is not None or mine.declined or not st.asks(style, man.group):
            continue
        view = st.outlook(world, man, style, mine, known)
        if view.months is None or view.goal - view.fit < rules.least:
            continue
        if (ends[man.id] - day).days < view.months * 30.4:  # gone before he's done
            continue
        worth = (view.goal - view.fit) / (view.months + rules.patience)
        found.append((worth * (1.0 if rank < rules.regulars else rules.others), man, view.fit))
    return [(man, fit) for _, man, fit in sorted(found, key=lambda f: (-f[0], f[1].id))]
