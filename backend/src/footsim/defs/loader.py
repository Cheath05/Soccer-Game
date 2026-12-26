"""Loads and cross-validates every game-definition file under data/config.

Each file is validated on its own by its Pydantic model; this module then checks references
*between* files (formation slots -> positions/roles, league movements -> other leagues, etc.)
so a broken mod fails loudly at startup instead of mid-season.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ValidationError

from footsim.core.paths import config_dir
from footsim.defs.attack import AttackDef
from footsim.defs.calendar import SeasonCalendarDef
from footsim.defs.choosing import ChoosingDef
from footsim.defs.coaches import CoachesDef
from footsim.defs.college import CollegeDef, ProgramsFile
from footsim.defs.competitions import LeagueDef
from footsim.defs.cups import CupDef
from footsim.defs.development import DevelopmentDef
from footsim.defs.europe import (
    AccessListFile,
    AssociationCoefficientsFile,
    ContinentalDef,
    EuropeCalendarDef,
    EuropeSettingsDef,
    SeasonBeforeFile,
    check_europe,
)
from footsim.defs.finance import FinanceDef, WageLevelsFile
from footsim.defs.formations import FormationDef
from footsim.defs.international import InternationalDef, TeamsFile
from footsim.defs.kits import KitsDef
from footsim.defs.lifecycle import LifecycleDef
from footsim.defs.manager_career import ManagerCareerDef
from footsim.defs.market import MarketDef
from footsim.defs.match import (
    ClockDef,
    DefendingDef,
    DuelsDef,
    FastResultsParams,
    HomeAdvantageDef,
    InstructionDef,
    MovementDef,
    PassingDef,
    PresentationDef,
    QuickEngineParams,
    RestartsDef,
    ShapeDef,
    ShootingDef,
    TacticsDef,
    WorthDef,
)
from footsim.defs.mls import MlsRulesDef
from footsim.defs.nations import NationDef, NationsFile
from footsim.defs.overall import OverallDef
from footsim.defs.own_man import OwnManDef
from footsim.defs.positions import AdjacencyDef, PositionDef, PositionGroup, PositionsFile
from footsim.defs.reading import read_yaml
from footsim.defs.reputation import ReputationDriftDef
from footsim.defs.rescheduling import ReschedulingDef
from footsim.defs.roles import RoleDef
from footsim.defs.server import ServerDef
from footsim.defs.skills import SkillsDef
from footsim.defs.styles import StyleDef
from footsim.defs.valuation import ValuationDef
from footsim.defs.world_build import WorldBuildRules
from footsim.domain.personality import PERSONALITY_TRAITS
from footsim.ratings.face import GOALKEEPER_FACE, OUTFIELD_FACE


class DefinitionError(Exception):
    pass


@dataclass(frozen=True)
class GameDefinitions:
    positions: dict[str, PositionDef]
    group_weights: dict[PositionGroup, dict[str, float]]
    adjacency: list[AdjacencyDef]
    roles: dict[str, RoleDef]
    formations: dict[str, FormationDef]
    leagues: dict[str, LeagueDef]
    cups: dict[str, CupDef]
    calendars: dict[str, SeasonCalendarDef]
    nations: dict[str, NationDef]
    world_build: WorldBuildRules
    wage_levels: WageLevelsFile
    finance: FinanceDef
    valuation: ValuationDef
    market: MarketDef
    quick_engine: QuickEngineParams
    fast_results: FastResultsParams  # leagues not fully simulated (match/fast.py)
    instructions: dict[str, InstructionDef]
    styles: dict[str, StyleDef]
    presentation: PresentationDef
    clock: ClockDef
    restarts: RestartsDef
    duels: DuelsDef
    own_man: OwnManDef
    passing: PassingDef
    defending: DefendingDef
    shooting: ShootingDef
    worth: WorthDef
    choosing: ChoosingDef
    shape: ShapeDef
    attack: AttackDef
    movement: MovementDef
    skills: SkillsDef  # what each thing a player does is made of
    tactics: TacticsDef
    home_advantage: HomeAdvantageDef
    kits: KitsDef  # the clubs' colours, for the match viewer
    development: DevelopmentDef
    lifecycle: LifecycleDef
    reputation_drift: ReputationDriftDef
    rescheduling: ReschedulingDef  # rearranged league matches (world/cups.py)
    overall: OverallDef
    continental: dict[str, ContinentalDef]  # the European competitions, by key (UCL...)
    europe_access: AccessListFile  # UEFA's access list by ranking position
    europe: EuropeSettingsDef
    europe_calendars: dict[str, EuropeCalendarDef]
    association_coefficients: AssociationCoefficientsFile  # countries' real seasons, seeds
    season_before: SeasonBeforeFile  # how the season before the career really finished
    college: CollegeDef  # US college soccer: the NCAA season and its programs (W9a)
    mls: MlsRulesDef  # MLS's roster rules (world/mls.py)
    coaches: CoachesDef  # the coaches he can hire (world/managing/coaches.py)
    manager: ManagerCareerDef  # the user's own career: pay, skills, jobs (world/managing)
    international: InternationalDef  # national teams (W8, world/international)

    def roles_for(self, group: PositionGroup) -> list[RoleDef]:
        return [r for r in self.roles.values() if r.group is group]


def _validate[M: BaseModel](model: type[M], raw: Any, path: Path) -> M:
    try:
        return model.model_validate(raw)
    except ValidationError as exc:
        raise DefinitionError(f"{path}: {exc}") from exc


def _parse[M: BaseModel](model: type[M], path: Path) -> M:
    return _validate(model, read_yaml(path), path)


def _load_dir[M: BaseModel](model: type[M], directory: Path, key_attr: str = "key") -> dict[str, M]:
    """Load every YAML file in ``directory``. A file holds one definition or a list of them."""
    items: dict[str, M] = {}
    for path in sorted(directory.rglob("*.yaml")):
        raw = read_yaml(path)
        for entry in raw if isinstance(raw, list) else [raw]:
            item = _validate(model, entry, path)
            key = getattr(item, key_attr)
            if key in items:
                raise DefinitionError(f"{path}: duplicate {model.__name__} key {key!r}")
            items[key] = item
    return items


def _load_styles(path: Path) -> dict[str, StyleDef]:
    styles = [_validate(StyleDef, entry, path) for entry in read_yaml(path)]
    if len({s.key for s in styles}) < len(styles):
        raise DefinitionError(f"{path}: two styles with one key")
    return {s.key: s for s in styles}


def load_server(root: Path | None = None) -> ServerDef:
    """The server's own settings (data/config/server.yaml), apart from the game's definitions:
    the accounts command and the API read them without loading the whole game."""
    return _parse(ServerDef, (root or config_dir()) / "server.yaml")


def load_international(root: Path) -> InternationalDef:
    base = root / "international"
    teams = _parse(TeamsFile, base / "teams.yaml").teams
    return _validate(InternationalDef, {
        "teams": {t.code: t for t in teams},
        "names": read_yaml(base / "names.yaml"),
        "rules": read_yaml(base / "rules.yaml"),
        "qualifiers": read_yaml(base / "qualifiers.yaml"),
        "club_world_cup": read_yaml(base / "club_world_cup.yaml"),
        "world_cup": read_yaml(base / "world_cup.yaml"),
    }, base)


def load_college(root: Path) -> CollegeDef:
    """The NCAA's rules and its programs, from two files (data/config/college/)."""
    rules_path = root / "college" / "rules.yaml"
    programs_path = root / "college" / "ncaa_d1.yaml"
    programs = _parse(ProgramsFile, programs_path)
    lower_path = root / "college" / "lower.yaml"
    lower = None
    if lower_path.exists():  # Divisions II and III (W9e): each division's programs file
        lower = read_yaml(lower_path)
        for division in lower["divisions"].values():
            division["conferences"] = _parse(
                ProgramsFile, root / "college" / division["programs"]).conferences
    return _validate(CollegeDef, {"rules": read_yaml(rules_path),
                                  "conferences": programs.conferences,
                                  "recruiting": read_yaml(root / "college" / "recruiting.yaml"),
                                  "program": read_yaml(root / "college" / "program.yaml"),
                                  "lower": lower},
                     rules_path)


def load_definitions(root: Path | None = None) -> GameDefinitions:
    root = root or config_dir()
    positions_file = _parse(PositionsFile, root / "positions.yaml")
    defs = GameDefinitions(
        positions={p.code: p for p in positions_file.positions},
        group_weights={g.group: dict(g.weights) for g in positions_file.groups},
        adjacency=list(positions_file.adjacency),
        roles=_load_dir(RoleDef, root / "roles"),
        formations=_load_dir(FormationDef, root / "formations"),
        leagues=_load_dir(LeagueDef, root / "competitions"),
        cups=_load_dir(CupDef, root / "cups"),
        calendars=_load_dir(SeasonCalendarDef, root / "calendars"),
        nations={n.code: n for n in _parse(NationsFile, root / "nations.yaml").nations},
        world_build=_parse(WorldBuildRules, root / "world_build.yaml"),
        wage_levels=_parse(WageLevelsFile, root / "finance" / "wage_levels.yaml"),
        finance=_parse(FinanceDef, root / "finance" / "finance.yaml"),
        valuation=_parse(ValuationDef, root / "transfers" / "valuation.yaml"),
        market=_parse(MarketDef, root / "transfers" / "market.yaml"),
        quick_engine=_parse(QuickEngineParams, root / "match" / "quick_engine.yaml"),
        fast_results=_parse(FastResultsParams, root / "match" / "fast_results.yaml"),
        instructions=_load_dir(InstructionDef, root / "match" / "instructions"),
        styles=_load_styles(root / "match" / "styles.yaml"),
        presentation=_parse(PresentationDef, root / "match" / "presentation.yaml"),
        clock=_parse(ClockDef, root / "match" / "clock.yaml"),
        restarts=_parse(RestartsDef, root / "match" / "restarts.yaml"),
        duels=_parse(DuelsDef, root / "match" / "duels.yaml"),
        own_man=_parse(OwnManDef, root / "match" / "own_man.yaml"),
        passing=_parse(PassingDef, root / "match" / "passing.yaml"),
        defending=_parse(DefendingDef, root / "match" / "defending.yaml"),
        shooting=_parse(ShootingDef, root / "match" / "shooting.yaml"),
        worth=_parse(WorthDef, root / "match" / "worth.yaml"),
        choosing=_parse(ChoosingDef, root / "match" / "choosing.yaml"),
        shape=_parse(ShapeDef, root / "match" / "shape.yaml"),
        attack=_parse(AttackDef, root / "match" / "attack.yaml"),
        movement=_parse(MovementDef, root / "match" / "movement.yaml"),
        skills=_parse(SkillsDef, root / "match" / "skills.yaml"),
        tactics=_parse(TacticsDef, root / "match" / "tactics.yaml"),
        home_advantage=_parse(HomeAdvantageDef, root / "match" / "home_advantage.yaml"),
        kits=_parse(KitsDef, root / "match" / "kits.yaml"),
        development=_parse(DevelopmentDef, root / "rules" / "development.yaml"),
        lifecycle=_parse(LifecycleDef, root / "rules" / "lifecycle.yaml"),
        reputation_drift=_parse(ReputationDriftDef, root / "rules" / "reputation.yaml"),
        rescheduling=_parse(ReschedulingDef, root / "rules" / "rescheduling.yaml"),
        overall=_parse(OverallDef, root / "overall.yaml"),
        continental=_load_dir(ContinentalDef, root / "europe" / "competitions"),
        europe_access=_parse(AccessListFile, root / "europe" / "access_list.yaml"),
        europe=_parse(EuropeSettingsDef, root / "europe" / "settings.yaml"),
        europe_calendars=_load_dir(EuropeCalendarDef, root / "europe" / "calendars"),
        association_coefficients=_parse(AssociationCoefficientsFile,
                                        root / "europe" / "association_coefficients.yaml"),
        season_before=_parse(SeasonBeforeFile, root / "europe" / "season_before.yaml"),
        college=load_college(root),
        international=load_international(root),
        mls=_parse(MlsRulesDef, root / "rules" / "mls.yaml"),
        coaches=_parse(CoachesDef, root / "rules" / "coaches.yaml"),
        manager=_parse(ManagerCareerDef, root / "rules" / "manager.yaml"),
    )
    _cross_validate(defs)
    return defs


def _cross_validate(defs: GameDefinitions) -> None:
    errors: list[str] = []

    for group in PositionGroup:
        if not defs.roles_for(group):
            errors.append(f"position group {group} has no roles")

    for f in defs.formations.values():
        for slot in f.slots:
            pos = defs.positions.get(slot.position)
            role = defs.roles.get(slot.default_role)
            if pos is None:
                errors.append(f"formation {f.key} slot {slot.id}: unknown position {slot.position}")
            elif role is None:
                errors.append(f"formation {f.key} slot {slot.id}: unknown role {slot.default_role}")
            elif role.group is not pos.group:
                errors.append(
                    f"formation {f.key} slot {slot.id}: role {role.key} ({role.group}) "
                    f"does not fit position {pos.code} ({pos.group})"
                )

    for group, weights in defs.overall.face_weights.items():
        face = GOALKEEPER_FACE if group is PositionGroup.GK else OUTFIELD_FACE
        for stat in set(weights) - set(face):
            errors.append(f"overall.yaml {group}: unknown headline rating {stat}")

    errors += check_europe(
        defs.continental, defs.europe_access, defs.europe_calendars, defs.europe,
        defs.finance.europe_prizes, set(defs.nations),
        {cup.key: cup.nation for cup in defs.cups.values()})

    names = [n.name for n in defs.nations.values()]
    if len(names) != len(set(names)):
        errors.append("duplicate nation names in nations.yaml")

    physique = defs.world_build.physique
    for code in set(defs.positions) - set(physique.height_by_position):
        errors.append(f"world_build physique has no height for position {code}")
    personality = defs.world_build.personality
    for trait in (set(personality.overrides) | set(personality.overall_effect_per_point)) - set(
        PERSONALITY_TRAITS
    ):
        errors.append(f"world_build personality rule for unknown trait {trait}")

    for key in ("mentality", "pressing", "line", "width", "tempo", "passing"):
        known = defs.instructions.get(key)
        levels = getattr(defs.tactics, key)
        if known is None:
            errors.append(f"tactics.yaml: no instruction {key!r} in match/instructions")
        elif set(levels) != set(known.options):
            errors.append(f"tactics.yaml {key}: levels {sorted(levels)} != {sorted(known.options)}")

    for style in defs.styles.values():
        for key, known in defs.instructions.items():
            if style.instructions.get(key) not in known.options:
                errors.append(f"styles.yaml {style.key}: {key} must be one of {known.options}")
        if set(style.instructions) - set(defs.instructions):
            errors.append(f"styles.yaml {style.key}: an instruction there isn't")

    quick = defs.quick_engine
    for name in ("attack_weights", "defence_weights", "midfield_weights", "scorer_weights",
                 "assist_weights"):
        missing = set(PositionGroup) - set(getattr(quick, name))
        if missing:
            errors.append(f"quick_engine {name} lacks {sorted(missing)}")
    for key, levels in quick.instructions.items():
        known = defs.instructions.get(key)
        if known is None:
            errors.append(f"quick_engine reacts to unknown instruction {key}")
        elif set(levels) - set(known.options):
            errors.append(f"quick_engine: unknown {key} levels {set(levels) - set(known.options)}")

    for league in defs.leagues.values():
        if league.key not in defs.finance.league_income:
            errors.append(f"league {league.key}: no league_income in finance/finance.yaml")
        if league.nation not in defs.nations:
            errors.append(f"league {league.key}: unknown nation code {league.nation}")
        if league.calendar not in defs.calendars:
            errors.append(f"league {league.key}: unknown calendar {league.calendar}")
        else:
            league_dates = defs.calendars[league.calendar].competitions
            for key in ([league.calendar_key(p.key) for p in league.phases]
                        or [league.key]):
                if key not in league_dates:
                    errors.append(f"league {league.key}: no dates for {key} in calendar "
                                  f"{league.calendar}")
        targets = [m.to for m in league.movements] + [
            p.winner_to for p in league.playoffs if p.winner_to
        ]
        for target in targets:
            if target not in defs.leagues:
                errors.append(f"league {league.key}: movement to unknown league {target}")
    for key in sorted(set(defs.finance.league_income) - set(defs.leagues)):
        errors.append(f"finance/finance.yaml: league_income for unknown league {key}")
    for key in sorted(set(defs.finance.cup_prizes) - set(defs.cups)):
        errors.append(f"finance/finance.yaml: cup_prizes for unknown cup {key}")
    for cup in defs.cups.values():
        prizes = defs.finance.cup_prizes.get(cup.key)
        if prizes is None:
            errors.append(f"cup {cup.key}: no cup_prizes in finance/finance.yaml")
        elif len(prizes) != len(cup.rounds):
            errors.append(f"cup {cup.key}: cup_prizes has {len(prizes)} amounts for "
                          f"{len(cup.rounds)} rounds")
    if defs.market.default_window_nation not in {c.nation for c in defs.calendars.values()}:
        errors.append("transfers/market.yaml: no calendar for default_window_nation "
                      f"{defs.market.default_window_nation}")

    unknown_positions = set(defs.lifecycle.youth.positions) - set(defs.positions)
    if unknown_positions:
        errors.append(f"lifecycle.yaml youth: unknown positions {sorted(unknown_positions)}")
    college = defs.college.rules
    if set(college.roster.shape) - set(defs.positions):
        errors.append("college/rules.yaml roster shape: unknown positions "
                      f"{sorted(set(college.roster.shape) - set(defs.positions))}")
    if college.formation not in defs.formations:
        errors.append(f"college/rules.yaml: unknown formation {college.formation}")
    if college.nation not in defs.nations:
        errors.append(f"college/rules.yaml: unknown nation {college.nation}")
    if college.key in defs.leagues or college.key in defs.cups:
        errors.append(f"college/rules.yaml: key {college.key} is a league's or a cup's")
    hs = defs.college.recruiting
    if set(hs.positions) - set(defs.positions):
        errors.append("college/recruiting.yaml positions: unknown "
                      f"{sorted(set(hs.positions) - set(defs.positions))}")
    if len(college.roster.shape) < college.roster.size[1]:
        errors.append("college/rules.yaml: the roster shape is shorter than a roster")

    sizes = {key: league.clubs for key, league in defs.leagues.items()}
    for cup in defs.cups.values():
        unknown = ({e.league for e in cup.entrants}
                   | {b for rnd in cup.rounds for b in rnd.blocks}) - set(defs.leagues)
        if unknown:
            errors.append(f"cup {cup.key}: unknown leagues {sorted(unknown)}")
            continue
        for entry in cup.entrants:
            if entry.nation is not None and entry.nation not in defs.nations:
                errors.append(f"cup {cup.key}: unknown nation {entry.nation}")
            if entry.ranks is not None and entry.ranks[1] > sizes[entry.league]:
                errors.append(f"cup {cup.key}: ranks {entry.ranks} of {entry.league}, which "
                              f"has {sizes[entry.league]} clubs")
        for rnd, (clubs, through) in zip(cup.rounds, cup.sizes(sizes), strict=True):
            if clubs < 2 or not clubs / 2 <= through < clubs:
                errors.append(f"cup {cup.key} {rnd.name}: {clubs} clubs can't send {through} "
                              "through")
        if cup.sizes(sizes)[-1] != (2, 1):
            errors.append(f"cup {cup.key}: the last round must be a final between two clubs")
    for calendar in defs.calendars.values():
        for key, rounds in calendar.cups.items():
            dated = defs.cups.get(key)
            if dated is None:
                errors.append(f"calendar {calendar.key}: dates for unknown cup {key}")
            elif [len(legs) for legs in rounds] != [r.legs for r in dated.rounds]:
                errors.append(f"calendar {calendar.key}: {key} needs a date per leg of each "
                              "round")

    # Promotion and relegation must keep every league the same size.
    for upper in defs.leagues.values():
        for lower in defs.leagues.values():
            down = upper.relegations_to(lower.key)
            up = lower.promotions_to(upper.key)
            if down != up:
                errors.append(
                    f"{upper.key} relegates {down} to {lower.key} but {lower.key} "
                    f"promotes {up} to {upper.key}"
                )

    if "USD" not in defs.finance.currencies:
        errors.append("rules/mls.yaml: MLS's figures are dollars, but finance.yaml has no USD rate")

    if errors:
        raise DefinitionError("invalid game definitions:\n  " + "\n  ".join(errors))
