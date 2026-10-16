"""Bodyweight behavior guards for the engine and current mode-switch path."""
from webapp import repo
from webapp.services.training import save_draft_set, finalize_week
from sbs_cli.engine.onerm import estimate_1rm


def test_guard_advance_progression_none_keeps_added_zero():
    from sbs_cli.program import advance_lift
    from sbs_cli.data.schema import Lift, LiftState, Profile
    lift = Lift(name="Crunch", load_model="pure_bodyweight", mode="none", day=4,
                start=0.0, bodyweight_pct=1.0)
    state = LiftState(name="Crunch", mode="none", weight=0.0)
    advance_lift(Profile(bodyweight=75.0, incr=2.5, t3_target=15, schedule=[]),
                 lift, state, 20, 1)
    assert state.weight == 0.0
    assert state.est1rm == estimate_1rm(75.0, 20)


def test_guard_advance_t2_bodyweight_no_reset_mirrors_reps():
    from sbs_cli.program import advance_lift
    from sbs_cli.data.schema import Lift, LiftState, Profile
    # Chin-ups 自重 t2: 连 miss 也不 reset/级联。weight 恒为 start，target 镜像上次实做（夹 4~10）。
    lift = Lift(name="Chin-ups", load_model="bodyweight", mode="linear_t2", day=2,
                start=0.0, bodyweight_pct=1.0, incr=2.5)
    state = LiftState(name="Chin-ups", mode="linear_t2", weight=0.0, target=8, streak=0)
    p = Profile(bodyweight=75.0, incr=2.5, t2_fail=3, t2_reset_pct=0.75, schedule=[])
    for _ in range(3):
        advance_lift(p, lift, state, 3, 1)   # miss each time
    assert state.weight == 0.0   # 自重不 reset 降重
    assert state.target == 4     # clamp(3, 4, 10)


def test_guard_mode_switch_uses_recorded_bodyweight(db_conn, make_lift):
    """A mode switch uses the session's bodyweight even after today's value changes."""
    from webapp.services.mode import derive_slot_state
    conn = db_conn
    lid = make_lift(name="Chin-ups", load_model="bodyweight", mode="linear_t3",
                    day=2, start=0.0, bodyweight_pct=1.0)
    save_draft_set(conn, expected_week=1, slot_id=lid, set_number=3,
                   actual_added_weight=0.0, reps=5, drives_progression=True,
                   bodyweight_kg=75.0)
    finalize_week(conn, expected_week=1)
    repo.update_settings(conn, bodyweight=90.0)
    derived = derive_slot_state(conn, lid, "linear_t2", repo.get_settings(conn))
    assert derived["est1rm"] == estimate_1rm(75.0, 5)
    assert derived["weight"] == 0.0
