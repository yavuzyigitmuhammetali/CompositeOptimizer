from __future__ import annotations

from sst.model.types import CountsSemantics


def add_core_constraints(
    model,
    vars,
    data,
    P,
    T,
    locks,
    normalize_angle_value,
    angle_to_str,
    enforce_if,
    assumption_fn=None,
) -> None:
    angle = vars["angle"]
    active = vars["active"]
    count_theta = vars["count_theta"]
    targets = data["targets"]
    counts_semantics = data.get("counts_semantics", CountsSemantics.EXACT)
    enforce_target_counts = bool(data.get("enforce_target_counts", True))
    R = data["R"]
    row_weights = data["row_weights"]
    row_map = data["row_map_full_to_model"]
    for p in range(P):
        model.Add(sum(row_weights[r] * active[r][p] for r in range(R)) == T[p])
    for r in range(R):
        for p in range(P - 1):
            model.Add(active[r][p] >= active[r][p + 1])
    for (r, p), value in locks.items():
        if r < 0 or r >= data["R_full"] or p < 0 or p >= P:
            raise ValueError("Lock index out of bounds")
        r_model = row_map[r]
        idx = normalize_angle_value(value)
        assumption = None
        if idx is None:
            label = f"lock[{r},{p}]=DROP"
        else:
            label = f"lock[{r},{p}]={angle_to_str(idx)}"
        if assumption_fn is not None:
            assumption = assumption_fn(label)
        if idx is None:
            enforce_if(model.Add(active[r_model][p] == 0), assumption)
        else:
            enforce_if(model.Add(active[r_model][p] == 1), assumption)
            enforce_if(model.Add(angle[r_model] == idx), assumption)
    if enforce_target_counts:
        for p in range(P):
            for a in range(4):
                target = targets[p][a]
                if counts_semantics == CountsSemantics.SPARSE and target <= 0:
                    continue
                assumption = None
                if assumption_fn is not None:
                    label = f"target[{p},{angle_to_str(a)}]={target}"
                    assumption = assumption_fn(label)
                enforce_if(model.Add(count_theta[p][a] == target), assumption)


__all__ = ["add_core_constraints"]
