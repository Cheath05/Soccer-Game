"""Training for the user's players. Positions: which one a player is learning, how far he's got, and
his familiarity in every one (world/training.py). Styles: the way of playing he's learning, how well
he suits each, and what it asks of him (world/style_training.py)."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import Connection, text

from footsim.api.routes import Session, _not_simulating
from footsim.domain.attributes import ATTR_INDEX
from footsim.match.synthetic import usual_rating
from footsim.world import style_coaching
from footsim.world import style_training as styles
from footsim.world.context import get_world
from footsim.world.managing import coaches
from footsim.world.meta import CareerMeta, read_meta
from footsim.world.training import TrainingRefused, set_training, training_of, trains

router = APIRouter(prefix="/api/players")
learners_router = APIRouter(prefix="/api")


class FamiliarityOut(BaseModel):
    position: str
    familiarity: int  # 0-20; natural (his full rating there) from the configured threshold


class TrainingOut(BaseModel):
    position: str | None  # the position he's learning, if any
    progress: float  # toward his next point of familiarity there (0-1)
    natural: int  # the familiarity at which a player is natural in a position
    rate_per_month: float  # points a month for a player of his age
    positions: list[FamiliarityOut]


class TrainingIn(BaseModel):
    position: str | None


def _training(player_id: int, session: Session) -> TrainingOut:
    from footsim.world.training import _rate

    world = get_world()
    with session.read() as conn:
        meta = read_meta(conn)
        born = conn.execute(text("SELECT birth_date FROM person WHERE id = :p"),
                            {"p": player_id}).scalar()
        if born is None:
            raise HTTPException(404, "no such player")
        rows = conn.execute(text("SELECT position, familiarity FROM player_position WHERE "
                                 "player_id = :p ORDER BY familiarity DESC, position"),
                            {"p": player_id}).all()
        current = training_of(conn, player_id)
    from datetime import date

    age = (meta.current_date - date.fromisoformat(born)).days / 365.25
    return TrainingOut(
        position=current[0] if current else None, progress=current[1] if current else 0.0,
        natural=world.defs.development.position_training.natural,
        rate_per_month=round(_rate(world, age), 2),
        positions=[FamiliarityOut(position=r.position, familiarity=r.familiarity) for r in rows])


@router.get("/{player_id}/training")
def get_training(player_id: int, session: Session) -> TrainingOut:
    return _training(player_id, session)


@router.put("/{player_id}/training")
def put_training(player_id: int, body: TrainingIn, session: Session) -> TrainingOut:
    """Have one of the user's players learn a position (null: stop)."""
    _not_simulating(session)
    with session.write() as conn:
        meta = read_meta(conn)
        try:
            set_training(conn, get_world(), meta, player_id, body.position, meta.current_date)
        except TrainingRefused as exc:
            raise HTTPException(409, str(exc)) from exc
    session.autosave()
    return _training(player_id, session)


# --- styles --------------------------------------------------------------------------------


class AskedOut(BaseModel):
    rating: str
    share: float  # of what the style asks of his position (they add up to 1)
    value: int  # his
    usual: int  # a player's of his position, as good as he is
    gained: int  # points he has gained by training, over his career


class StyleOptionOut(BaseModel):
    key: str
    name: str
    about: str
    points: float  # better (or worse) than usual at what it asks: how well he suits it
    goal: float  # how well training can make him
    months: int | None  # about how long it would take; None: he's there, or it's over ten years
    asks: list[AskedOut]


class StyleTrainingOut(BaseModel):
    style: str | None  # the one he's learning
    start: float  # how well he suited it when he started
    waiting: bool  # for a place: the user has let a coach go since
    learning: int  # the user's players learning one
    places: int  # and how many can at once
    full: bool  # no place for another: the user chose all who have one himself
    options: list[StyleOptionOut]  # the styles that ask something of his position


class StyleTrainingIn(BaseModel):
    style: str | None


class LearnerOut(BaseModel):
    id: int
    name: str
    style_name: str
    start: float
    points: float
    goal: float
    months: int | None
    waiting: bool
    picked: bool  # by his coaches, not by him


class StyleChoiceOut(BaseModel):
    key: str
    name: str


class LearnersOut(BaseModel):
    places: int
    players: list[LearnerOut]
    auto: str | None  # what his coaches pick players for: a style, "played", or None (he picks)
    can_auto: bool  # he has a club
    played: StyleChoiceOut | None  # the style his side plays; None if it asks nothing special
    styles: list[StyleChoiceOut]  # those they can be trained in


class StyleCoachingIn(BaseModel):
    auto: str | None


def _known(conn: Connection, meta: CareerMeta) -> dict[str, float]:
    staff = coaches.load(conn)
    return staff.known if staff.team == coaches.side_of(meta) else {}


def _style_training(player_id: int, session: Session) -> StyleTrainingOut:
    world = get_world()
    with session.read() as conn:
        meta = read_meta(conn)
        found = styles.men(conn, world, [player_id], meta.current_date)
        if player_id not in found:
            raise HTTPException(404, "no such player")
        learners = styles.load(conn)
        known = _known(conn, meta)
        learning = sum(m.style is not None and trains(conn, meta, pid)
                       for pid, m in learners.items())
        places = styles.places(conn, world)
        own = sum(m.style is not None and not m.picked and trains(conn, meta, pid)
                  for pid, m in learners.items())
        waiting = (player_id in learners and learners[player_id].style is not None
                   and player_id not in styles.working(conn, world, meta, learners))
    man, mine = found[player_id], learners.get(player_id, styles.Learner())
    options = []
    for style in world.defs.styles.values():
        asked = styles.asks(style, man.group)
        if not asked:
            continue
        view = styles.outlook(world, man, style, mine, known.get(style.key, 0.0))
        options.append(StyleOptionOut(
            key=style.key, name=style.name, about=style.about, points=round(view.fit, 1),
            goal=round(view.goal, 1), months=view.months,
            asks=[AskedOut(rating=name, share=round(share, 3),
                           value=int(man.attrs[ATTR_INDEX[name]]),
                           usual=round(usual_rating(man.group, name, man.overall)),
                           gained=mine.gained.get(name, 0))
                  for name, share in sorted(asked.items(), key=lambda a: -a[1])]))
    return StyleTrainingOut(style=mine.style, start=round(mine.start, 1), waiting=waiting,
                            learning=learning, full=own >= places,
                            places=places, options=options)


@router.get("/{player_id}/style-training")
def get_style_training(player_id: int, session: Session) -> StyleTrainingOut:
    return _style_training(player_id, session)


@router.put("/{player_id}/style-training")
def put_style_training(player_id: int, body: StyleTrainingIn, session: Session
                       ) -> StyleTrainingOut:
    """Have one of the user's players learn a way of playing (null: stop)."""
    _not_simulating(session)
    with session.write() as conn:
        meta = read_meta(conn)
        try:
            styles.set_style(conn, get_world(), meta, player_id, body.style, meta.current_date)
        except TrainingRefused as exc:
            raise HTTPException(409, str(exc)) from exc
    session.autosave()
    return _style_training(player_id, session)


@learners_router.get("/style-training")
def get_learners(session: Session) -> LearnersOut:
    """Everybody of the user's who is learning a way of playing."""
    world = get_world()
    with session.read() as conn:
        meta = read_meta(conn)
        learners = {pid: m for pid, m in styles.load(conn).items()
                    if m.style is not None and trains(conn, meta, pid)}
        found = styles.men(conn, world, list(learners), meta.current_date)
        known, places = _known(conn, meta), styles.places(conn, world)
        at_work = styles.working(conn, world, meta, learners)
        auto = style_coaching.setting(conn)
        plays = (style_coaching.played(conn, world, meta) if meta.user_club_id is not None
                 else None)
    players = []
    for pid, man in found.items():
        mine = learners[pid]
        assert mine.style is not None
        style = world.defs.styles[mine.style]
        view = styles.outlook(world, man, style, mine, known.get(style.key, 0.0))
        players.append(LearnerOut(id=pid, name=man.name, style_name=style.name,
                                  start=round(mine.start, 1), points=round(view.fit, 1),
                                  goal=round(view.goal, 1), months=view.months,
                                  waiting=pid not in at_work, picked=mine.picked))
    return LearnersOut(
        places=places, players=sorted(players, key=lambda p: p.name), auto=auto,
        can_auto=meta.user_club_id is not None,
        played=StyleChoiceOut(key=plays.key, name=plays.name) if plays is not None else None,
        styles=[StyleChoiceOut(key=s.key, name=s.name) for s in world.defs.styles.values()
                if s.needs])


@learners_router.put("/style-training")
def put_style_coaching(body: StyleCoachingIn, session: Session) -> LearnersOut:
    """Leave it to his coaches who learns a style: a style, "played" (the one his side plays), or
    null (he picks them himself). They fill the free places at once, and again each month."""
    _not_simulating(session)
    with session.write() as conn:
        meta = read_meta(conn)
        try:
            style_coaching.choose(conn, get_world(), meta, body.auto, meta.current_date)
        except TrainingRefused as exc:
            raise HTTPException(409, str(exc)) from exc
    session.autosave()
    return get_learners(session)
