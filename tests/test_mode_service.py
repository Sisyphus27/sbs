import pytest

from webapp import repo
from webapp.services import mode
from webapp.services.training import save_draft_set, finalize_week


@pytest.fixture()
def recorded_sbs(db_conn, make_lift):
    slot_id = make_lift(name="Squat", mode="sbs", sets=5, max=135.0,
                        intensity=0.7, reps=5, repout=10, start=None,
                        lift_kind="main")
    save_draft_set(db_conn, expected_week=1, slot_id=slot_id, set_number=5,
                   actual_added_weight=95.0, reps=10, drives_progression=True)
    finalize_week(db_conn, expected_week=1)
    return slot_id


def test_preview_mode_switch_preserves_source(db_conn, recorded_sbs):
    state = dict(repo.get_training_state(db_conn, recorded_sbs))
    history = [tuple(row) for row in repo.list_training_facts(db_conn)]
    preview = mode.derive_slot_state(
        db_conn, recorded_sbs, "linear_t2", repo.get_settings(db_conn))
    assert preview["mode"] == "linear_t2" and preview["target"] == 8
    assert preview["streak"] == 0 and preview["weight"] == 95.0
    assert preview["est1rm"] is None
    assert dict(repo.get_training_state(db_conn, recorded_sbs)) == state
    assert [tuple(row) for row in repo.list_training_facts(db_conn)] == history


def test_preview_sbs_uses_est1rm_for_tm(db_conn, recorded_sbs):
    peak = repo.get_training_state(db_conn, recorded_sbs)["est1rm"]
    preview = mode.derive_slot_state(
        db_conn, recorded_sbs, "sbs", repo.get_settings(db_conn))
    assert preview["tm"] == peak


def test_apply_mode_switch_keeps_history_and_writes_state(db_conn, recorded_sbs):
    history = [tuple(row) for row in repo.list_training_facts(db_conn)]
    preview = mode.derive_slot_state(
        db_conn, recorded_sbs, "linear_t3", repo.get_settings(db_conn))
    with db_conn:
        mode.apply_slot_switch(db_conn, recorded_sbs, preview)
    state = repo.get_training_state(db_conn, recorded_sbs)
    assert state["mode"] == "linear_t3" and state["weight"] == preview["weight"]
    assert repo.get_training_slot(db_conn, recorded_sbs)["mode"] == "linear_t3"
    assert [tuple(row) for row in repo.list_training_facts(db_conn)] == history


def test_derive_slot_state_rejects_illegal_combo(db_conn, recorded_sbs):
    with pytest.raises(ValueError, match="illegal mode"):
        mode.derive_slot_state(
            db_conn, recorded_sbs, "none", repo.get_settings(db_conn))


@pytest.mark.parametrize(("new_mode", "expected_weight"), [
    ("linear_t2", 85.0), ("linear_t3", 70.0),
])
def test_mode_switch_uses_per_lift_increment(db_conn, make_lift, new_mode, expected_weight):
    slot_id = make_lift(name="Rows", start=100.0, incr=5.0)
    save_draft_set(db_conn, expected_week=1, slot_id=slot_id, set_number=3,
                   actual_added_weight=100.0, reps=5, drives_progression=True)
    finalize_week(db_conn, expected_week=1)
    preview = mode.derive_slot_state(db_conn, slot_id, new_mode, repo.get_settings(db_conn))
    assert preview["weight"] == expected_weight


def test_apply_switch_preserves_increment(db_conn, make_lift):
    slot_id = make_lift(name="Rows", mode="linear_t2", start=50.0, incr=5.0)
    save_draft_set(db_conn, expected_week=1, slot_id=slot_id, set_number=3,
                   actual_added_weight=50.0, reps=8, drives_progression=True)
    finalize_week(db_conn, expected_week=1)
    preview = mode.derive_slot_state(
        db_conn, slot_id, "linear_t3", repo.get_settings(db_conn))
    with db_conn:
        mode.apply_slot_switch(db_conn, slot_id, preview)
    assert repo.get_training_slot(db_conn, slot_id)["incr"] == 5.0
