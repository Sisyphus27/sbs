import sqlite3

from webapp import repo
from webapp.services import rows as row_conv


def test_lift_from_row_tolerates_missing_incr_column():
    """The retained schedule migration accepts rows without an increment column."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE lifts (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            name       TEXT NOT NULL,
            load_model TEXT NOT NULL,
            mode       TEXT NOT NULL,
            day        INTEGER NOT NULL,
            sort_order INTEGER NOT NULL DEFAULT 0,
            sets       INTEGER NOT NULL DEFAULT 3,
            max        REAL,
            intensity  REAL,
            reps       INTEGER,
            repout     INTEGER,
            start      REAL,
            lift_kind  TEXT
        )
        """
    )
    conn.execute(
        "INSERT INTO lifts (name, load_model, mode, day, max, intensity, reps, repout, sets, start, lift_kind) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        ("Rows", "barbell", "linear_t2", 1, None, None, None, None, 3, 85.0, "main"),
    )
    row = conn.execute("SELECT * FROM lifts WHERE name = 'Rows'").fetchone()
    conn.close()
    lift = row_conv.lift_from_row(row)
    assert lift.name == "Rows"
    assert lift.incr is None


def test_lift_from_row_maps_bodyweight_pct(legacy_conn):
    lid = repo.create_lift(legacy_conn, name="Chin-ups", load_model="bodyweight", mode="linear_t2",
                           day=2, sort_order=1, sets=3, max=None, intensity=None,
                           reps=None, repout=None, start=0.0, bodyweight_pct=1.0)
    lift = row_conv.lift_from_row(repo.get_lift(legacy_conn, lid))
    assert lift.bodyweight_pct == 1.0


def test_profile_from_rows_maps_bodyweight(legacy_conn):
    repo.update_settings(legacy_conn, bodyweight=75.0)
    profile = row_conv.profile_from_rows(repo.get_settings(legacy_conn), [], [])
    assert profile.bodyweight == 75.0
