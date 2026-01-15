from __future__ import annotations

from sst.model.helpers import _bool_and, _bool_eq


def build_variables(model, data, P, T):
    R = data["R"]
    row_weights = data["row_weights"]
    angle = [model.NewIntVar(0, 3, f"angle_{r}") for r in range(R)]
    active = [
        [model.NewBoolVar(f"active_{r}_{p}") for p in range(P)] for r in range(R)
    ]

    angle_is = []
    for r in range(R):
        row = []
        for a in range(4):
            row.append(_bool_eq(model, angle[r], a, f"angle_is_{r}_{a}"))
        angle_is.append(row)

    cell_is = []
    for r in range(R):
        row = []
        for p in range(P):
            row.append(
                [
                    _bool_and(
                        model,
                        [active[r][p], angle_is[r][a]],
                        f"cell_{r}_{p}_{a}",
                    )
                    for a in range(4)
                ]
            )
        cell_is.append(row)

    count_theta = []
    for p in range(P):
        counts = []
        for a in range(4):
            count = model.NewIntVar(0, T[p], f"count_{p}_{a}")
            model.Add(
                count
                == sum(row_weights[r] * cell_is[r][p][a] for r in range(R))
            )
            counts.append(count)
        count_theta.append(counts)

    drop = []
    for r in range(R):
        row = []
        for p in range(P):
            d = model.NewBoolVar(f"drop_{r}_{p}")
            model.Add(d + active[r][p] == 1)
            row.append(d)
        drop.append(row)

    return {
        "angle": angle,
        "active": active,
        "angle_is": angle_is,
        "cell_is": cell_is,
        "count_theta": count_theta,
        "drop": drop,
    }


__all__ = ["build_variables"]
