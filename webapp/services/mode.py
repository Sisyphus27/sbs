"""Preview and apply mode switches for current training slots; preserve history."""
import sqlite3
from sbs_cli.data.schema import is_legal_combo
from sbs_cli.engine.modes import get_mode
from .. import repo
from .rows import lift_from_row
from .training import historical_e1rm_peak, uses_historical_peak


def _derive_start(lift, new_mode: str, settings, est1rm) -> dict:
    if not is_legal_combo(lift["load_model"], new_mode):
        raise ValueError(
            f"illegal mode {new_mode} for load_model {lift['load_model']}"
        )
    lift_dc = lift_from_row(lift)
    state = get_mode(new_mode).derive_on_switch(
        lift_dc, [], settings, est1rm
    )
    state["est1rm"] = est1rm
    return state


def derive_slot_state(conn: sqlite3.Connection, slot_id: int, new_mode: str,
                      settings) -> dict:
    """Preview a v1 slot's new state without writing either side of the pair."""
    slot = repo.get_training_slot(conn, slot_id)
    current_state = repo.get_training_state(conn, slot_id)
    if slot is None or current_state is None:
        raise ValueError("unknown training slot")
    est1rm = current_state["est1rm"]
    if uses_historical_peak(new_mode, slot["load_model"]):
        history_peak = historical_e1rm_peak(conn, slot_id)
        peak_candidates = [history_peak]
        if uses_historical_peak(current_state["mode"], slot["load_model"]):
            peak_candidates.append(est1rm)
        est1rm = max(
            (value for value in peak_candidates if value is not None), default=None
        )
    state = _derive_start(slot, new_mode, settings, est1rm)
    if (
        current_state["mode"] != "linear_t2"
        and new_mode == "linear_t2"
        and slot["load_model"] == "barbell"
    ):
        state["est1rm"] = None
    return state


def apply_slot_switch(conn: sqlite3.Connection, slot_id: int, state: dict) -> None:
    """Write a v1 mode switch; the route owns the single transaction."""
    repo.switch_training_mode(
        conn,
        slot_id,
        mode=state["mode"],
        tm=state["tm"],
        weight=state["weight"],
        target=state["target"],
        streak=state["streak"],
        est1rm=state["est1rm"],
    )
