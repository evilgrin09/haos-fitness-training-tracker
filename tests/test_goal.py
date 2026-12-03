"""Goal of the day ("Tagesziel") for time exercises."""

from datetime import UTC, date, datetime, timedelta
from pathlib import Path
import sqlite3

import pytest

from custom_components.gym_tracker import logic
from custom_components.gym_tracker.db import MIGRATIONS, GymDatabase, GymError

from .helpers import USER, UserDB, make_v021_database, table_counts

START = datetime(2026, 11, 2, 17, 0, tzinfo=UTC)


@pytest.fixture
def db(tmp_path: Path) -> UserDB:
    """Database with the default plan of one user."""
    database = GymDatabase(tmp_path / "gym.db")
    database.create_user_plan(USER, START, template=True)
    yield UserDB(database)
    database.close()


def _ex(db: UserDB, name: str) -> dict:
    return next(e for e in db.get_plans()[0]["exercises"] if e["name"] == name)


def _item(db: UserDB, session_id: int, name: str) -> dict:
    return next(i for i in db.session_detail(session_id)["items"] if i["exercise"]["name"] == name)


def _plank(db: UserDB, day: int, per_set: list[int], target: int | None, rpe: int = 7, finish: bool = True) -> int:
    when = START + timedelta(days=day)
    session_id = db.start_session(None, when, when.date())
    db.save_entry(
        session_id, _ex(db, "Plank")["id"], when, seconds_per_set=per_set, rpe=rpe, target_seconds=target
    )
    if finish:
        db.finish_session(session_id, when + timedelta(minutes=30))
    return session_id


# ------------------------------------------------------------------ prefill


def test_goal_prefilled_with_plan_target_time(db: UserDB) -> None:
    session_id = db.start_session(None, START, START.date())
    assert _item(db, session_id, "Plank")["defaults"]["target_seconds"] == 30
    # Only time exercises have a goal of the day.
    assert "target_seconds" not in _item(db, session_id, "Beinpresse")["defaults"]


def test_goal_prefilled_with_accepted_time_suggestion(db: UserDB) -> None:
    _plank(db, 0, [30, 30, 30], 30)
    _plank(db, 3, [35, 35, 35], 35, rpe=6)
    session_id = db.start_session(None, START + timedelta(days=5), date(2026, 11, 7))
    plank = _ex(db, "Plank")["id"]
    item = _item(db, session_id, "Plank")
    assert item["recommendation"]["data"]["suggested_seconds"] == 40
    assert item["defaults"]["target_seconds"] == 30  # not before it is accepted
    db.decide_recommendation(session_id, plank, "accepted", START)
    assert _item(db, session_id, "Plank")["defaults"]["target_seconds"] == 40


# ------------------------------------------------------------------- saving


def test_goal_and_longer_time_are_stored(db: UserDB) -> None:
    session_id = _plank(db, 0, [52, 47, 45], 45)
    entry = _item(db, session_id, "Plank")["entry"]
    assert entry["target_seconds"] == 45
    # The time actually held is stored, also above the goal.
    assert [s["seconds"] for s in entry["sets"]] == [52, 47, 45]
    point = db.exercise_stats(_ex(db, "Plank")["id"], None)["points"][0]
    assert (point["target_seconds"], point["max_seconds"]) == (45, 52)


def test_goal_with_manual_entry_and_editing(db: UserDB) -> None:
    session_id = db.start_session(None, START, START.date())
    plank = _ex(db, "Plank")["id"]
    db.save_entry(session_id, plank, START, sets=3, seconds=40, rpe=7, target_seconds=40)
    assert _item(db, session_id, "Plank")["entry"]["target_seconds"] == 40
    db.save_entry(session_id, plank, START, sets=3, seconds=40, rpe=7, target_seconds=35)
    assert _item(db, session_id, "Plank")["entry"]["target_seconds"] == 35
    db.save_entry(session_id, plank, START, sets=3, seconds=40, rpe=7)
    assert _item(db, session_id, "Plank")["entry"]["target_seconds"] is None


@pytest.mark.parametrize("target", [4, 601, 0])
def test_goal_validation(db: UserDB, target: int) -> None:
    session_id = db.start_session(None, START, START.date())
    with pytest.raises(GymError):
        db.save_entry(session_id, _ex(db, "Plank")["id"], START, sets=3, seconds=30, rpe=7, target_seconds=target)


def test_goal_only_for_time_exercises_and_not_when_skipped(db: UserDB) -> None:
    session_id = db.start_session(None, START, START.date())
    press = _ex(db, "Beinpresse")["id"]
    db.save_entry(session_id, press, START, sets=3, reps=12, weight=63, rpe=7, target_seconds=45)
    assert _item(db, session_id, "Beinpresse")["entry"]["target_seconds"] is None
    db.save_entry(session_id, _ex(db, "Plank")["id"], START, skipped=True, target_seconds=45)
    assert _item(db, session_id, "Plank")["entry"]["target_seconds"] is None


def test_goal_in_csv(db: UserDB) -> None:
    _plank(db, 0, [52, 47], 45)
    rows = [line.split(";") for line in db.export_csv().strip().split("\r\n")]
    assert rows[0][-1] == "Ziel (Sek.)"
    assert [(row[9], row[-1]) for row in rows[1:]] == [("52", "45"), ("47", "45")]


# ---------------------------------------------------------- into the plan


@pytest.mark.parametrize(
    ("per_set", "target", "expected"),
    [
        ([45, 46, 50], 45, 45),  # above the plan's 30 s and held in every set
        ([45, 44, 50], 45, None),  # one set below the goal
        ([30, 30, 30], 30, None),  # goal equals the plan
        ([40, 40, 40], 25, None),  # goal below the plan
        ([40, 40, 40], None, None),  # no goal
    ],
)
def test_plan_target_proposal(db: UserDB, per_set: list[int], target: int | None, expected: int | None) -> None:
    session_id = db.start_session(None, START, START.date())
    db.save_entry(session_id, _ex(db, "Plank")["id"], START, seconds_per_set=per_set, rpe=7, target_seconds=target)
    assert _item(db, session_id, "Plank")["plan_target_proposal"] == expected


def test_proposal_logic_edge_cases() -> None:
    exercise = {"duration_s": 30}
    assert logic.plan_target_proposal({"duration_s": None}, {"target_seconds": 45, "sets": []}) is None
    assert logic.plan_target_proposal(exercise, None) is None
    assert logic.plan_target_proposal(exercise, {"skipped": True, "target_seconds": 45, "sets": []}) is None
    assert logic.plan_target_proposal(exercise, {"target_seconds": 45, "sets": []}) is None


def test_yes_takes_the_goal_into_the_plan(db: UserDB) -> None:
    session_id = db.start_session(None, START, START.date())
    plank = _ex(db, "Plank")["id"]
    db.save_entry(session_id, plank, START, seconds_per_set=[45, 48, 46], rpe=8, target_seconds=45)
    # Allowed although the plan is locked during the session.
    assert db.adopt_target(session_id, plank) == 45
    assert _ex(db, "Plank")["duration_s"] == 45
    db.finish_session(session_id, START + timedelta(minutes=30))
    # From the next session on.
    nxt = db.start_session(None, START + timedelta(days=2), date(2026, 11, 4))
    assert _item(db, nxt, "Plank")["defaults"]["target_seconds"] == 45
    assert _item(db, nxt, "Plank")["exercise"]["duration_s"] == 45


def test_no_keeps_the_plan(db: UserDB) -> None:
    session_id = _plank(db, 0, [45, 48, 46], 45)
    assert _item(db, session_id, "Plank")["plan_target_proposal"] == 45
    assert _ex(db, "Plank")["duration_s"] == 30


def test_adopting_is_refused_without_reason(db: UserDB) -> None:
    session_id = db.start_session(None, START, START.date())
    plank = _ex(db, "Plank")["id"]
    with pytest.raises(GymError, check=lambda err: err.code == "invalid_values"):
        db.adopt_target(session_id, plank)  # nothing recorded
    db.save_entry(session_id, plank, START, seconds_per_set=[45, 40], rpe=8, target_seconds=45)
    with pytest.raises(GymError, check=lambda err: err.code == "invalid_values"):
        db.adopt_target(session_id, plank)  # one set below the goal
    db.save_entry(session_id, plank, START, seconds_per_set=[45, 45], rpe=8, target_seconds=45)
    db.finish_session(session_id, START + timedelta(minutes=30))
    with pytest.raises(GymError, check=lambda err: err.code == "not_running"):
        db.adopt_target(session_id, plank)
    assert _ex(db, "Plank")["duration_s"] == 30


# ------------------------------------------------- suggestions unchanged


def test_suggestions_check_the_plan_target_not_the_goal(db: UserDB) -> None:
    # Goal 60 s missed, but the plan's 30 s were held in every set: +5 s is suggested.
    _plank(db, 0, [30, 30, 30], 60)
    _plank(db, 3, [35, 33, 34], 60, rpe=6)
    session_id = db.start_session(None, START + timedelta(days=5), date(2026, 11, 7))
    rec = _item(db, session_id, "Plank")["recommendation"]
    assert (rec["rule"], rec["data"]["suggested_seconds"]) == ("time", 38)
    db.cancel_session(session_id, START)
    # Goal 20 s reached, the plan's 30 s not: no time suggestion.
    _plank(db, 6, [25, 25, 25], 20, rpe=6)
    session_id = db.start_session(None, START + timedelta(days=8), date(2026, 11, 10))
    assert _item(db, session_id, "Plank")["recommendation"] is None


# ---------------------------------------------------------------- migration


def test_migration_from_031_keeps_entries_without_goal(tmp_path: Path) -> None:
    path = tmp_path / "gym_tracker.db"
    make_v021_database(path)
    conn = sqlite3.connect(path)
    for script in MIGRATIONS[2:5]:  # bring it to the schema of 0.3.1
        conn.executescript(script)
    conn.execute("UPDATE plans SET user_id = ?", (USER,))
    conn.execute("UPDATE sessions SET user_id = ?", (USER,))
    conn.execute("PRAGMA user_version = 5")
    conn.commit()
    conn.close()
    before = table_counts(path)

    database = GymDatabase(path)
    assert database.backup_path == Path(f"{path}.bak-0.3.1")
    assert table_counts(Path(f"{path}.bak-0.3.1")) == before
    assert database._conn.execute("PRAGMA user_version").fetchone()[0] == len(MIGRATIONS) == 6
    assert database._conn.execute("SELECT COUNT(*) FROM entries WHERE target_seconds IS NOT NULL").fetchone()[0] == 0
    database.close()
    assert table_counts(path) == before
    db = UserDB(GymDatabase(path))
    plank = next(i for i in db.session_detail(1)["items"] if i["exercise"]["name"] == "Plank")
    assert plank["entry"]["target_seconds"] is None
    assert plank["entry"]["seconds"] == 30
    db.close()
