from __future__ import annotations

from sst.rules.base import _bool_and


def ensure_drop_events(model, vars, data):
    if "drop_event" in vars:
        return vars["drop_event"]
    active = vars["active"]
    R_full = data.get("R_full", data["R"])
    row_map = data.get("row_map_full_to_model", list(range(R_full)))
    P = data["P"]
    drop_event = [[None for _ in range(P - 1)] for _ in range(R_full)]
    for r_full in range(R_full):
        r = row_map[r_full]
        for p in range(P - 1):
            ev = _bool_and(
                model,
                [active[r][p], active[r][p + 1].Not()],
                f"drop_event_{r_full}_{p}",
            )
            drop_event[r_full][p] = ev
    vars["drop_event"] = drop_event
    return drop_event


def ensure_drop_event_angles(model, vars, data):
    if "drop_event_angle" in vars:
        return vars["drop_event_angle"]
    drop_event = ensure_drop_events(model, vars, data)
    angle_is = vars["angle_is"]
    R_full = data.get("R_full", data["R"])
    row_map = data.get("row_map_full_to_model", list(range(R_full)))
    P = data["P"]
    drop_event_angle = [
        [[None for _ in range(4)] for _ in range(P - 1)] for _ in range(R_full)
    ]
    for r_full in range(R_full):
        r = row_map[r_full]
        for p in range(P - 1):
            for a in range(4):
                ev = _bool_and(
                    model,
                    [drop_event[r_full][p], angle_is[r][a]],
                    f"drop_event_angle_{r_full}_{p}_{a}",
                )
                drop_event_angle[r_full][p][a] = ev
    vars["drop_event_angle"] = drop_event_angle
    return drop_event_angle


__all__ = ["ensure_drop_events", "ensure_drop_event_angles"]
